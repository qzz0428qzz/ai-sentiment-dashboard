"""
权威源长期归档采集：证券时报电子版(2016-2025) + 半导纵横 IC Views(2022-11 起)
- 证券时报电子版：https://epaper.stcn.com/col/YYYYMM/DD/node_A001.html 一天一页，含整期全部文章标题与链接
- IC Views：文章 ID 自增且按时间递增，/back/wx/api/dynamic/detail/{id} 可取正文，ID 200 ≈ 2022-11-26
说明：IC Views 站点 2022 年底才上线，2016-2022 无数据；证券时报电子版可回溯到 2016 年。
"""
import csv
import html as htmllib
import json
import os
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE, "data")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

START, END = date(2016, 1, 1), date(2025, 12, 31)

SEMI_KW = [
    "半导体", "芯片", "集成电路", "晶圆", "光刻", "刻蚀", "封测", "封装", "存储", "闪存",
    "DRAM", "NAND", "HBM", "制程", "代工", "EDA", "光刻胶", "硅片", "碳化硅", "氮化镓",
    "台积电", "中芯国际", "华虹", "长江存储", "长鑫", "寒武纪", "海光", "龙芯", "海思",
    "北方华创", "中微公司", "拓荆", "盛美", "华海清科", "沪硅", "兆易创新", "韦尔股份",
    "闻泰", "三安光电", "士兰微", "华润微", "通富微电", "长电科技", "圣邦", "卓胜微",
    "英伟达", "NVIDIA", "英特尔", "三星电子", "SK海力士", "美光", "ASML", "应用材料",
    "高通", "联发科", "晶圆厂", "流片", "先进封装", "Chiplet",
]

THEME_RULES = {
    "政策监管": ["政策", "规划", "指导意见", "意见", "通知", "办法", "条例", "试点", "补贴", "税收",
                 "大基金", "监管", "证监会", "交易所", "备案", "审议", "立法", "标准", "扶持"],
    "国际博弈": ["出口管制", "制裁", "实体清单", "禁令", "关税", "法案", "CHIPS", "限制", "豁免",
                 "荷兰", "美国商务部", "反倾销", "审查", "封锁"],
    "市场供需": ["涨价", "涨价函", "缺货", "短缺", "供不应求", "扩产", "产能", "库存", "报价",
                 "交付", "减产", "满产", "稼动率", "供需", "订单", "合约价", "价格"],
    "技术进展": ["制程", "工艺", "突破", "量产", "流片", "良率", "封装", "光刻", "刻蚀", "薄膜",
                 "材料", "架构", "研发", "技术", "样品", "验证", "导入", "新品"],
    "企业动态": ["上市", "融资", "并购", "财报", "业绩", "签约", "合作", "中标", "回购", "减持",
                 "增持", "股权", "增资", "投产", "收购", "推出", "公告"],
    "资本市场": ["涨停", "跌停", "股价", "板块", "券商", "研报", "目标价", "估值", "指数", "ETF",
                 "北向", "主力", "资金", "异动", "涨幅", "市值", "定增"],
    "机构观点": ["分析师", "研报", "预计", "认为", "表示", "首席", "机构", "展望", "判断"],
}


def fetch(url, referer=None, retries=3, timeout=25):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Referer": referer} if referer else {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(0.5 + i)


def clean(s):
    if not s:
        return ""
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = htmllib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def hit(text):
    return any(k.lower() in text.lower() for k in SEMI_KW)


def theme_of(text):
    sc = {t: sum(text.count(k) for k in kws) for t, kws in THEME_RULES.items()}
    sc = {k: v for k, v in sc.items() if v}
    if not sc:
        return "其他", "", 0
    p = max(sc, key=sc.get)
    return p, ",".join(sorted(sc, key=sc.get, reverse=True)), sc[p]


# ------------------------------------------------------------ 证券时报电子版
def daterange(a, b):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def epaper_day(d):
    ds = d.strftime("%Y%m/%d")
    url = f"https://epaper.stcn.com/col/{ds}/node_A001.html"
    try:
        h = fetch(url)
    except Exception:
        return []
    items, seen = [], set()
    for m in re.finditer(r'href="(?:\.\./\.\./\.\./)?con/(\d{6})/(\d{2})/(content_\d+\.html)"[^>]*>([^<]{2,120})', h):
        ym, dd, page, title = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        if page in seen:
            continue
        seen.add(page)
        items.append({"date": f"{ym[:4]}-{ym[4:]}-{dd}", "title": htmllib.unescape(title),
                      "url": f"https://epaper.stcn.com/con/{ym}/{dd}/{page}", "page": page})
    return items


def epaper_body(url):
    h = fetch(url)
    body = re.search(r'<div class="tc_con">(.*?)</div>', h, re.S)
    time_m = re.search(r'发布时间[:：]\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})', h) or \
        re.search(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2})', h)
    return clean(body.group(1)) if body else "", (time_m.group(1) if time_m else "")


def crawl_stcn_epaper(workers=8):
    days = list(daterange(START, END))
    print(f"[stcn-epaper] {len(days)} 天，先抓目录页")
    hits = []
    lock = threading.Lock()

    def job(d):
        return d, epaper_day(d)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(job, d) for d in days]
        done = 0
        for f in as_completed(futs):
            d, items = f.result()
            keep = [x for x in items if hit(x["title"])]
            with lock:
                hits.extend(keep)
                done += 1
                if done % 500 == 0:
                    print(f"  [epaper] {done}/{len(days)} 天, 候选 {len(hits)}")

    print(f"[stcn-epaper] 候选 {len(hits)} 条，开始抓正文")
    rows, lock = [], threading.Lock()

    def body_job(it):
        try:
            content, pub = epaper_body(it["url"])
        except Exception:
            return None
        if not hit(it["title"] + " " + content):
            return None
        notice = 1 if (re.search(r"本公司(及|董事会)", content[:120]) or
                       re.search(r"(股份有限公司|有限公司)$", it["title"]) and "公告" in content[:200]) else 0
        return {"source": "stcn", "channel": "电子版", "is_notice": notice, "news_id": it["page"].replace("content_", "").replace(".html", ""),
                "url": it["url"], "title": it["title"], "summary": content[:120], "content": content,
                "publish_time": pub or (it["date"] + " 00:00:00"), "date": it["date"],
                "source_name": "证券时报"}

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for r in ex.map(body_job, hits):
            if r:
                rows.append(r)
    print(f"[stcn-epaper] 完成 {len(rows)} 条")
    return rows


# ------------------------------------------------------------ IC Views
def ic_detail(i):
    url = f"https://www.icviews.cn/back/wx/api/dynamic/detail/{i}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        return None


def crawl_icviews(max_id=29000, workers=10):
    rows, lock = [], threading.Lock()
    t0 = time.time()

    def job(i):
        d = ic_detail(i)
        if not d:
            return None
        x = d.get("data") or {}
        pub = x.get("publishTime") or ""
        if not pub or not x.get("title"):
            return None
        day = pub[:10]
        if not ("2016-01-01" <= day <= "2025-12-31"):
            return None
        content = clean(x.get("content") or "")
        return {"source": "icviews", "channel": "产业动态", "is_notice": 0, "news_id": str(i),
                "url": f"https://www.icviews.cn/news/{i}/7", "title": clean(x["title"]),
                "summary": content[:120], "content": content,
                "publish_time": pub + (":00" if len(pub) == 16 else ""), "date": day,
                "source_name": x.get("publishUnit") or "半导纵横"}

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(job, i) for i in range(1, max_id + 1)]
        for f in as_completed(futs):
            r = f.result()
            done += 1
            if r:
                with lock:
                    rows.append(r)
            if done % 2000 == 0:
                print(f"  [icviews] {done}/{max_id} id, 命中 {len(rows)}, {time.time() - t0:.0f}s")
    print(f"[icviews] 完成 {len(rows)} 条 / {done} 个 ID / {time.time() - t0:.0f}s")
    return rows


def norm(t):
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fa5]", "", t or "").lower()


def dedup(rows):
    out, seen = [], {}
    for r in sorted(rows, key=lambda x: x["publish_time"]):
        k = norm(r["title"])
        if k and k in seen:
            seen[k]["dup_count"] = int(seen[k].get("dup_count", 1)) + 1
            if r["source"] not in seen[k]["sources"].split("|"):
                seen[k]["sources"] += "|" + r["source"]
            continue
        r["dup_count"] = 1
        r["sources"] = r["source"]
        seen[k] = r
        out.append(r)
    return out


def save(rows, name):
    if not rows:
        print(f"  {name} 无数据")
        return
    path = os.path.join(DATA_DIR, name)
    fields = ["source", "source_name", "channel", "news_id", "date", "publish_time", "title",
              "summary", "content", "content_len", "theme", "theme_hits", "is_notice", "url",
              "dup_count", "sources"]
    for r in rows:
        r["content_len"] = len(r.get("content") or r.get("summary") or "")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"  写入 {path} ({len(rows)} 行)")


def main():
    print("=== 采集 2016-2025：证券时报电子版 + IC Views ===")
    t0 = time.time()
    stcn = crawl_stcn_epaper()
    ic = crawl_icviews()
    for r in stcn + ic:
        r["theme"], r["theme_hits"], _ = theme_of(r["title"] + " " + r.get("content", "")[:800])
    save(dedup(stcn), "news_stcn_epaper.csv")
    save(dedup(ic), "news_icviews_hist.csv")
    merged = dedup(stcn + ic)
    save(merged, "news_hist_merged.csv")
    core = [r for r in merged if not int(r.get("is_notice") or 0)]
    save(core, "news_hist_core.csv")
    print(f"总计 {len(merged)} 条 / 用时 {time.time() - t0:.0f}s")
    print("年份：", {y: sum(1 for r in merged if r["date"][:4] == str(y)) for y in range(2016, 2026)})
    print("来源：", {s: sum(1 for r in merged if r["source"] == s) for s in ("stcn", "icviews")})


if __name__ == "__main__":
    main()
