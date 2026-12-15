"""
半导体财经舆情长期归档采集器（2020-2025）
主数据源：电子发烧友网 elecfans.com（列表页自带标题/摘要/日期/标签，可回溯到 2006 年）
  - 新品快讯  /xinpian/ic/            Article_242_{p}.html   957 页
  - 厂商新闻  /news/changshang/       Article_090_{p}.html  2016 页
  - 行业资讯  /news/hangye/           Article_090_{p}.html 20698 页（关键词过滤后入库）

补充源（近期，用于交叉验证）：
  - 半导纵横 icviews.cn：只保留 2024 年以后，最多 100 页
  - 证券时报 stcn.com：列表接口只能回溯 4~5 天
  - eeworld.com.cn：全站 EEWORLD WAF 拦截（浏览器 UA 也只返回 JS 挑战页），本脚本不采集

用法：
  python3 crawler/news_archive_crawler.py --probe        # 小样本验证
  python3 crawler/news_archive_crawler.py                # 全量采集
"""
import argparse
import csv
import html as htmllib
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE, "data")
os.makedirs(DATA_DIR, exist_ok=True)

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

DATE_FROM, DATE_TO = "2020-01-01", "2025-12-31"

SEMI_KW = [
    "半导体", "芯片", "集成电路", "晶圆", "光刻", "刻蚀", "封装", "封测", "存储", "闪存",
    "DRAM", "NAND", "HBM", "制程", "代工", "EDA", "光刻胶", "硅片", "碳化硅", "SiC",
    "氮化镓", "GaN", "第三代半导体", "先进封装", "Chiplet", "FPGA", "MCU", "IGBT",
    "台积电", "中芯国际", "华虹", "长江存储", "长鑫", "寒武纪", "海光", "龙芯", "海思",
    "北方华创", "中微公司", "拓荆", "盛美", "华海清科", "沪硅", "安集", "江丰",
    "韦尔", "兆易创新", "澜起", "紫光", "闻泰", "三安", "士兰微", "华润微",
    "通富微电", "长电科技", "圣邦", "卓胜微", "汇顶", "晶晨", "瑞芯微", "全志",
    "英伟达", "NVIDIA", "AMD", "英特尔", "三星电子", "SK海力士", "美光", "ASML",
    "应用材料", "泛林", "科磊", "东京电子", "高通", "博通", "联发科", "铠侠", "格芯", "联电",
    "晶圆厂", "流片", "良率", "产能利用率", "芯片设计", "半导体设备", "半导体材料",
]

THEME_RULES = {
    "政策监管": ["政策", "规划", "指导意见", "意见", "通知", "办法", "条例", "试点", "补贴",
                 "税收", "大基金", "监管", "证监会", "交易所", "备案", "审议", "立法", "标准"],
    "国际博弈": ["出口管制", "制裁", "实体清单", "禁令", "关税", "法案", "CHIPS", "限制",
                 "豁免", "荷兰", "日本", "美国商务部", "反倾销", "管制", "审查"],
    "市场供需": ["涨价", "涨价函", "缺货", "短缺", "供不应求", "扩产", "产能", "库存", "报价",
                 "交付周期", "减产", "满产", "稼动率", "供需", "订单", "长约", "合约价"],
    "技术进展": ["制程", "工艺", "突破", "量产", "流片", "良率", "封装", "光刻", "刻蚀", "薄膜",
                 "材料", "架构", "发布", "研发", "技术", "样品", "验证", "导入", "新品"],
    "企业动态": ["上市", "融资", "并购", "财报", "业绩", "签约", "合作", "订单", "中标", "回购",
                 "减持", "增持", "股权", "增资", "投产", "收购", "推出"],
    "资本市场": ["涨停", "跌停", "股价", "板块", "券商", "研报", "目标价", "估值", "指数", "ETF",
                 "北向", "主力", "资金", "异动", "涨幅", "市值"],
    "机构观点": ["分析师", "研报", "预计", "认为", "表示", "首席", "机构", "展望", "判断"],
}


def fetch(url, referer=None, retries=3, timeout=25):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml",
                **({"Referer": referer} if referer else {}),
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(1 + i)


def fetch_json(url, referer=None, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "X-Requested-With": "XMLHttpRequest",
                                               **({"Referer": referer} if referer else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def clean(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", htmllib.unescape(s)).strip()


def tag_themes(text):
    scores = {t: sum(text.count(k) for k in kws) for t, kws in THEME_RULES.items()}
    scores = {t: v for t, v in scores.items() if v}
    if not scores:
        return "其他", "", 0
    primary = max(scores, key=scores.get)
    return primary, ",".join(sorted(scores, key=scores.get, reverse=True)), scores[primary]


def hit_semi(text):
    return int(any(k.lower() in text.lower() for k in SEMI_KW))


# ------------------------------------------------------------------ elecfans
EF_SOURCES = [
    # name, list_url_template, max_pages, need_keyword_filter
    ("新品快讯", "https://www.elecfans.com/xinpian/ic/Article_242_{}.html", 340, False),
    ("厂商新闻", "https://www.elecfans.com/news/changshang/Article_090_{}.html", 2016, False),
    ("行业资讯", "https://www.elecfans.com/news/hangye/Article_090_{}.html", 9900, True),
]


def parse_elecfans_page(text, channel):
    rows = []
    for c in text.split('<h3 class="a-title">')[1:]:
        m = re.search(r'<a href="([^"]+)"\s+title="([^"]*)"', c)
        d = re.search(r'更新：<span class="a-time">(\d{4}-\d{2}-\d{2})</span>', c)
        if not (m and d):
            continue
        date = d.group(1)
        if not (DATE_FROM <= date <= DATE_TO):
            continue
        summary = re.search(r'<p class="a-summary">(.*?)</p>', c, re.S)
        tags = re.findall(r'href="/tags/[^"]+"[^>]*>([^<]+)</a>', c)
        title = htmllib.unescape(m.group(2)).strip()
        url = m.group(1)
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = "https://www.elecfans.com" + url
        rows.append({
            "source": "elecfans", "channel": channel,
            "news_id": re.search(r"/d/(\d+)", url).group(1) if "/d/" in url else url,
            "url": url, "title": title,
            "summary": clean(summary.group(1)) if summary else "",
            "publish_time": date + " 00:00:00", "date": date,
            "tags": "|".join(dict.fromkeys(t.strip() for t in tags if t.strip())),
            "source_name": "电子发烧友",
        })
    return rows


def crawl_elecfans(pages_limit=None, probe=False, workers=6):
    rows, lock = [], threading.Lock()
    stats = []

    def task(channel, tpl, page):
        url = tpl.format(page)
        time.sleep(random.uniform(0.02, 0.08))
        try:
            return channel, page, parse_elecfans_page(fetch(url, referer=url.rsplit("/", 1)[0] + "/"), channel)
        except Exception as e:
            return channel, page, []

    jobs = []
    for channel, tpl, maxp, need_filter in EF_SOURCES:
        pages = [maxp // 4, maxp // 2, maxp * 3 // 4] if probe else list(range(1, min(maxp, pages_limit or maxp) + 1))
        jobs += [(channel, tpl, p, need_filter) for p in pages]

    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(task, c, t, p): (c, p, nf) for c, t, p, nf in jobs}
        for fut in as_completed(futs):
            ch, page, items = fut.result()
            need_filter = futs[fut][2]
            with lock:
                done += 1
                if need_filter:
                    items = [r for r in items if hit_semi(r["title"] + " " + r["summary"] + " " + r["tags"])]
                rows.extend(items)
                stats.append((ch, page, len(items)))
                if done % 100 == 0:
                    print(f"  [elecfans] {done}/{len(jobs)} 页, 累计 {len(rows)} 条, "
                          f"{time.time() - t0:.0f}s")
    rows = [dict(r, **{"_kw": hit_semi(r["title"] + " " + r["summary"] + " " + r["tags"])}) for r in rows]
    print(f"  [elecfans] 完成 {len(rows)} 条 / {len(jobs)} 页 / {time.time() - t0:.0f}s")
    return rows


# ------------------------------------------------------------------ icviews
IC_API = "https://www.icviews.cn/back/icviews/wx/doc/searchByMultiParams"


def crawl_icviews(max_pages=100):
    rows = []
    for page in range(1, max_pages + 1):
        try:
            req = urllib.request.Request(IC_API, data=json.dumps(
                {"current": page, "pageSize": 50, "type": 7, "isNews": 1}).encode(),
                headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
            with urllib.request.urlopen(req, timeout=25) as r:
                obj = json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as e:
            print(f"  [icviews] p{page} 失败 {e}")
            break
        lst = (obj.get("data") or {}).get("list") or []
        if not lst:
            break
        stop = True
        for it in lst:
            dt = datetime.fromtimestamp(it["publishDate"] / 1000)
            if dt.strftime("%Y-%m-%d") < DATE_FROM:
                continue
            stop = False
            rows.append({
                "source": "icviews", "channel": "产业动态",
                "news_id": str(it["id"]), "url": f"https://www.icviews.cn/news/{it['id']}/7",
                "title": clean(it["title"]), "summary": clean(it.get("summary") or ""),
                "publish_time": dt.strftime("%Y-%m-%d %H:%M:%S"), "date": dt.strftime("%Y-%m-%d"),
                "tags": "|".join(it.get("tags") or []), "source_name": it.get("source") or "半导纵横",
                "_kw": 1,
            })
        if stop:
            break
        if page % 20 == 0:
            print(f"  [icviews] p{page} 累计 {len(rows)}")
        time.sleep(0.25)
    print(f"  [icviews] 完成 {len(rows)} 条")
    return rows


# ------------------------------------------------------------------ stcn 近期
def crawl_stcn_recent(days=7):
    cutoff = datetime.now().strftime("%Y-%m-%d")
    rows = []
    for page in range(1, 40):
        try:
            obj = fetch_json(
                f"https://www.stcn.com/article/list.html?type=kx&page_time={page}",
                referer="https://www.stcn.com/article/list/kx.html")
        except Exception:
            break
        items = obj.get("data") or []
        if not items:
            break
        for it in items:
            dt = datetime.fromtimestamp(it["time"] / 1000)
            text = clean(it.get("title")) + " " + clean(it.get("content"))
            if not hit_semi(text):
                continue
            tags = []
            for grp in (it.get("tags") or []):
                for x in (grp if isinstance(grp, list) else [grp]):
                    if isinstance(x, dict) and x.get("name"):
                        tags.append(x["name"])
            rows.append({
                "source": "stcn", "channel": "快讯", "news_id": str(it.get("id")),
                "url": "https://www.stcn.com" + it.get("url", ""),
                "title": clean(it.get("title")), "summary": clean(it.get("content"))[:120],
                "publish_time": dt.strftime("%Y-%m-%d %H:%M:%S"), "date": dt.strftime("%Y-%m-%d"),
                "tags": "|".join(dict.fromkeys(tags)), "source_name": it.get("source", ""),
                "_kw": 1, "_content": clean(it.get("content")),
            })
        time.sleep(0.3)
    print(f"  [stcn] 完成 {len(rows)} 条")
    return rows


# ------------------------------------------------------------------ 去重/落盘
def norm_title(t):
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fa5]", "", t or "").lower()


def dedup_simple(rows):
    """按归一化标题去重（长期归档量级下用精确去重，跨源近似合并放到后续步骤）"""
    seen = {}
    out = []
    for r in rows:
        key = norm_title(r["title"])
        if key and key in seen:
            seen[key]["dup_count"] = int(seen[key].get("dup_count", 1)) + 1
            seen[key].setdefault("sources", seen[key]["source"])
            if r["source"] not in seen[key]["sources"].split("|"):
                seen[key]["sources"] = seen[key]["sources"] + "|" + r["source"]
            continue
        r["dup_count"] = 1
        r["sources"] = r["source"]
        seen[key] = r
        out.append(r)
    return out


def save(rows, filename, fields=None):
    if not rows:
        print(f"  {filename} 无数据")
        return
    fields = fields or [k for k in rows[0].keys() if not k.startswith("_")]
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"  写入 {path} ({len(rows)} 行)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--skip-supplement", action="store_true")
    args = ap.parse_args()

    print("=== 采集 2020-01-01 ~ 2025-12-31 半导体舆情 ===")
    rows = crawl_elecfans(probe=args.probe, workers=args.workers)
    if not args.skip_supplement:
        rows += crawl_icviews(max_pages=8 if args.probe else 100)
        rows += crawl_stcn_recent()

    for r in rows:
        text = " ".join([r["title"], r["summary"], r.get("_content", ""), r["tags"]])
        r["theme"], r["theme_hits"], r["theme_score"] = tag_themes(text)
        r["content_len"] = len(r["summary"])
        r["is_semi"] = r.get("_kw", hit_semi(text))

    raw = [r for r in rows if r["date"] <= DATE_TO and r["date"] >= "2020"]
    raw = dedup_simple(raw)
    fields = ["source", "source_name", "channel", "news_id", "date", "publish_time", "title",
              "summary", "content_len", "theme", "theme_hits", "is_semi", "tags", "url",
              "dup_count", "sources"]
    save(raw, "news_archive_raw.csv", fields)
    core = [r for r in raw if r["is_semi"] == 1]
    save(core, "news_archive_semi.csv", fields)
    print(f"\n总计 {len(raw)} 条（半导体相关 {len(core)} 条）")
    print("年份分布：", {y: sum(1 for r in raw if r['date'][:4] == str(y)) for y in range(2020, 2026)})


if __name__ == "__main__":
    main()
