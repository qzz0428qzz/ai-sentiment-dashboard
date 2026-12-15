"""
半导体财经舆情多源采集器
数据源：
  1) 证券时报网 stcn.com —— 快讯(kx) + 要闻(xw)，JSON/HTML 列表接口 + 正文页
  2) 半导纵横 icviews.cn —— 产业动态(type=7) + 产业政策(type=4)，Java 后端 JSON 接口
说明：
  - semiinsights.com（半导体行业观察）在本次采集时该域名已解析到非半导体站点(博彩/体育直播SEO页)，
    无法作为数据源，故未纳入本脚本，详见 docs/news_data_report.md。
  - 采集结果落盘到 data/ 目录，统一字段，供后续去重、情感分析、日期对齐使用。
"""
import csv
import html
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE, "data")
os.makedirs(DATA_DIR, exist_ok=True)

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# 半导体产业链关键词：用于从综合财经流中筛出目标板块新闻
KEYWORDS = [
    "半导体", "芯片", "集成电路", "晶圆", "光刻", "刻蚀", "封装", "封测", "存储", "闪存",
    "DRAM", "NAND", "HBM", "制程", "代工", "EDA", "光刻胶", "硅片", "碳化硅", "SiC",
    "氮化镓", "第三代半导体", "先进封装", "Chiplet", "算力", "GPU", "CPU", "FPGA",
    "台积电", "中芯国际", "华虹", "长江存储", "长鑫", "寒武纪", "海光", "龙芯", "华为海思",
    "北方华创", "中微公司", "拓荆", "盛美", "华海清科", "沪硅产业", "安集科技", "江丰电子",
    "韦尔股份", "兆易创新", "澜起科技", "紫光", "闻泰", "三安光电", "士兰微", "华润微",
    "通富微电", "长电科技", "太极实业", "圣邦股份", "卓胜微", "汇顶科技", "中微半导",
    "英伟达", "NVIDIA", "AMD", "英特尔", "三星电子", "SK海力士", "美光", "ASML", "应用材料",
    "泛林", "科磊", "东京电子", "高通", "博通", "联发科", "安世", "铠侠", "格芯", "联电",
    "出口管制", "实体清单", "芯片法案", "晶圆厂", "流片", "良率", "产能利用率", "稼动率",
]

# 主题打标规则：命中即累加权重，取最高分作为主主题
THEME_RULES = {
    "政策监管": ["政策", "规划", "指导意见", "意见", "通知", "办法", "条例", "试点", "补贴",
                 "税收", "大基金", "监管", "证监会", "交易所", "备案", "审议", "立法", "标准"],
    "国际博弈": ["出口管制", "制裁", "实体清单", "禁令", "关税", "法案", "CHIPS", "限制",
                 "豁免", "荷兰", "日本", "美国商务部", "反倾销", "管制", "审查"],
    "市场供需": ["涨价", "涨价函", "缺货", "短缺", "供不应求", "扩产", "产能", "库存", "报价",
                 "交付周期", "减产", "满产", "稼动率", "供需", "订单", "长约", "合约价"],
    "技术进展": ["制程", "工艺", "突破", "量产", "流片", "良率", "封装", "光刻", "刻蚀", "薄膜",
                 "材料", "架构", "发布", "研发", "技术", "样品", "验证", "导入"],
    "企业动态": ["上市", "融资", "并购", "财报", "业绩", "签约", "合作", "订单", "中标", "回购",
                 "减持", "增持", "股权", "增资", "扩产", "投产", "收购"],
    "资本市场": ["涨停", "跌停", "股价", "板块", "券商", "研报", "目标价", "估值", "指数", "ETF",
                 "北向", "主力", "资金", "异动", "涨幅", "市值"],
    "机构观点": ["分析师", "研报", "预计", "认为", "表示", "首席", "机构", "展望", "判断"],
}


def http_get(url, referer=None, cookie=None, timeout=25, xhr=False):
    headers = {"User-Agent": UA}
    if xhr:
        headers["X-Requested-With"] = "XMLHttpRequest"
    if referer:
        headers["Referer"] = referer
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def http_post_json(url, payload, referer=None, timeout=25):
    data = json.dumps(payload).encode()
    headers = {"User-Agent": UA, "Content-Type": "application/json"}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def clean_text(s):
    if not s:
        return ""
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def hit_keyword(text):
    t = text or ""
    for k in KEYWORDS:
        if k.lower() in t.lower():
            return True
    return False


def tag_themes(text):
    """返回 (主主题, 全部命中主题, 主题分)"""
    t = text or ""
    scores = {}
    for theme, kws in THEME_RULES.items():
        s = sum(t.count(k) for k in kws)
        if s:
            scores[theme] = s
    if not scores:
        return "其他", "", 0
    primary = max(scores, key=scores.get)
    hits = ",".join(sorted(scores, key=scores.get, reverse=True))
    return primary, hits, scores[primary]


# ---------------------------------------------------------------- 证券时报网
STCN_LIST = "https://www.stcn.com/article/list.html?type={t}&page_time={p}"
STCN_REF = "https://www.stcn.com/article/list/{t}.html"


def crawl_stcn_kx(cutoff, max_pages=45):
    rows = []
    for page in range(1, max_pages + 1):
        url = STCN_LIST.format(t="kx", p=page)
        try:
            raw = http_get(url, referer=STCN_REF.format(t="kx"), xhr=True)
            obj = json.loads(raw)
        except Exception as e:
            print(f"  [stcn-kx] 第{page}页失败: {e}")
            break
        items = obj.get("data") or []
        if not items:
            break
        oldest = None
        for it in items:
            ts = it.get("time", 0) / 1000
            dt = datetime.fromtimestamp(ts)
            oldest = dt
            title = clean_text(it.get("title"))
            content = clean_text(it.get("content"))
            text = title + " " + content
            if dt < cutoff:
                continue
            if not hit_keyword(text):
                continue
            tags = []
            for grp in (it.get("tags") or []):
                for x in (grp if isinstance(grp, list) else [grp]):
                    if isinstance(x, dict) and x.get("name"):
                        tags.append(x["name"])
            rows.append({
                "source": "stcn",
                "channel": "快讯",
                "news_id": str(it.get("id")),
                "url": "https://www.stcn.com" + it.get("url", ""),
                "title": title,
                "summary": content[:120],
                "content": content,
                "publish_time": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "date": dt.strftime("%Y-%m-%d"),
                "source_name": it.get("source", ""),
                "tags": "|".join(dict.fromkeys(tags)),
            })
        print(f"  [stcn-kx] p{page} 共{len(items)}条, 最早{oldest:%m-%d %H:%M}, 累计命中{len(rows)}")
        if oldest and oldest < cutoff:
            break
        time.sleep(0.35)
    return rows


def parse_stcn_detail(html_text):
    title = re.search(r'<div class="detail-title">\s*(.*?)\s*</div>', html_text, re.S)
    time_m = re.search(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2})', html_text)
    body = re.search(r'<div class="detail-content">(.*?)</div>\s*<div class="detail-content-editor"',
                     html_text, re.S)
    source = re.search(r"<span>来源：([^<]*)</span>", html_text)
    return {
        "title": clean_text(title.group(1)) if title else "",
        "publish_time": time_m.group(1) + ":00" if time_m else "",
        "content": clean_text(body.group(1)) if body else "",
        "source_name": source.group(1).strip() if source else "",
    }


def crawl_stcn_xw(cutoff, max_pages=40):
    """要闻：列表接口返回 HTML 片段，先按关键词筛，再回源取正文与日期"""
    cand, seen = [], set()
    for page in range(1, max_pages + 1):
        try:
            raw = http_get(STCN_LIST.format(t="xw", p=page), referer=STCN_REF.format(t="xw"), xhr=True)
            obj = json.loads(raw)
        except Exception as e:
            print(f"  [stcn-xw] 第{page}页失败: {e}")
            break
        fragment = obj.get("data") or ""
        if not fragment:
            break
        blocks = re.findall(r"<li[^>]*>(.*?)</li>", fragment, re.S)
        page_hit = 0
        for b in blocks:
            m = re.search(r'href="(/article/detail/\d+\.html)"[^>]*>\s*(.*?)\s*</a>', b, re.S)
            if not m:
                continue
            url, title = m.group(1), clean_text(m.group(2))
            summary = re.search(r'class="text ellipsis-2"[^>]*>\s*<a[^>]*>(.*?)</a>', b, re.S)
            tags = re.findall(r'<div class="tags">(.*?)</div>', b, re.S)
            tag_txt = clean_text(tags[0]) if tags else ""
            text = title + " " + (clean_text(summary.group(1)) if summary else "") + " " + tag_txt
            if url in seen or not hit_keyword(text):
                continue
            seen.add(url)
            cand.append({"url": "https://www.stcn.com" + url, "title": title,
                         "summary": clean_text(summary.group(1)) if summary else "",
                         "tags": tag_txt})
            page_hit += 1
        print(f"  [stcn-xw] p{page} 解析{len(blocks)}条, 新增候选{page_hit}")
        if not blocks:
            break
        time.sleep(0.35)

    rows = []
    for c in cand:
        try:
            d = parse_stcn_detail(http_get(c["url"], referer="https://www.stcn.com/article/list/xw.html"))
        except Exception as e:
            print(f"  [stcn-xw] 正文失败 {c['url']}: {e}")
            continue
        if not d["publish_time"]:
            continue
        dt = datetime.strptime(d["publish_time"], "%Y-%m-%d %H:%M:%S")
        if dt < cutoff:
            continue
        title = d["title"] or c["title"]
        content = d["content"] or c["summary"]
        if not hit_keyword(title + content + c["tags"]):
            continue
        rows.append({
            "source": "stcn", "channel": "要闻",
            "news_id": re.search(r"(\d+)", c["url"]).group(1),
            "url": c["url"], "title": title,
            "summary": content[:120], "content": content,
            "publish_time": d["publish_time"], "date": d["publish_time"][:10],
            "source_name": d["source_name"], "tags": c["tags"],
        })
        time.sleep(0.4)
    print(f"  [stcn-xw] 正文采集完成 {len(rows)} 条")
    return rows


# ---------------------------------------------------------------- 半导纵横
IC_API = "https://www.icviews.cn/back/icviews/wx/doc/searchByMultiParams"
IC_DETAIL = {
    7: "https://www.icviews.cn/back/wx/api/dynamic/detail/{}",
    4: "https://www.icviews.cn/back/wx/api/policy/detail/{}",
}
IC_TYPE_NAME = {7: "产业动态", 4: "产业政策"}


def crawl_icviews(cutoff, max_pages=60):
    rows = []
    for typ in (7, 4):
        for page in range(1, max_pages + 1):
            try:
                obj = http_post_json(IC_API, {"current": page, "pageSize": 50, "type": typ, "isNews": 1},
                                     referer="https://www.icviews.cn/news/industDynamic")
            except Exception as e:
                print(f"  [icviews-{typ}] 第{page}页失败: {e}")
                break
            lst = ((obj.get("data") or {}).get("list") or [])
            if not lst:
                break
            oldest = None
            for it in lst:
                dt = datetime.fromtimestamp(it["publishDate"] / 1000)
                oldest = dt
                if dt < cutoff:
                    continue
                content, summary = "", it.get("summary") or ""
                try:
                    d = http_get(IC_DETAIL[typ].format(it["id"]), referer="https://www.icviews.cn/")
                    d = json.loads(d)
                    content = clean_text((d.get("data") or {}).get("content") or "")
                    summary = summary or content[:120]
                except Exception as e:
                    print(f"  [icviews] 正文失败 {it['id']}: {e}")
                title = clean_text(it["title"])
                rows.append({
                    "source": "icviews", "channel": IC_TYPE_NAME[typ],
                    "news_id": str(it["id"]),
                    "url": f"https://www.icviews.cn/news/{it['id']}/{typ}",
                    "title": title, "summary": clean_text(summary), "content": content,
                    "publish_time": dt.strftime("%Y-%m-%d %H:%M:%S"), "date": dt.strftime("%Y-%m-%d"),
                    "source_name": it.get("source") or "半导纵横",
                    "tags": "|".join(it.get("tags") or []),
                })
                time.sleep(0.25)
            print(f"  [icviews-{IC_TYPE_NAME[typ]}] p{page} {len(lst)}条, 最早{oldest:%m-%d %H:%M}, 累计{len(rows)}")
            if oldest and oldest < cutoff:
                break
            time.sleep(0.3)
    return rows


# ---------------------------------------------------------------- 去重 & 落盘
def norm_title(t):
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fa5]", "", t or "").lower()


def deduplicate(rows):
    """同一事件跨源重复检测：标题归一化 + 2日内相似度>=0.75 归为同一事件簇"""
    from difflib import SequenceMatcher
    rows.sort(key=lambda r: r["publish_time"])
    clusters = []  # [{primary_idx, members:[idx]}]
    assigned = {}
    for i, r in enumerate(rows):
        nt = norm_title(r["title"])
        if len(nt) < 6:
            assigned[i] = len(clusters)
            clusters.append([i])
            continue
        found = None
        for ci, members in enumerate(clusters):
            p = rows[members[0]]
            if abs((datetime.strptime(r["date"], "%Y-%m-%d") -
                    datetime.strptime(p["date"], "%Y-%m-%d")).days) > 2:
                continue
            ratio = SequenceMatcher(None, nt, norm_title(p["title"])).ratio()
            if ratio >= 0.75:
                found = ci
                break
        if found is None:
            assigned[i] = len(clusters)
            clusters.append([i])
        else:
            clusters[found].append(i)
            assigned[i] = found
    for ci, members in enumerate(clusters):
        prime = max(members, key=lambda k: len(rows[k]["content"]))
        for k in members:
            rows[k]["dup_group"] = f"E{ci + 1:04d}"
            rows[k]["dup_count"] = len(members)
            rows[k]["is_dup"] = 0 if k == prime else 1
            rows[k]["sources"] = "|".join(sorted({rows[m]["source"] for m in members})) if len(members) > 1 else rows[k]["source"]
    return rows


def save_csv(rows, filename, fields=None):
    if not rows:
        print(f"  {filename}: 无数据")
        return
    fields = fields or list(rows[0].keys())
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"  写入 {path} ({len(rows)} 行)")


def load_csv(filename):
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main(days=7, reuse_icviews=False):
    cutoff = datetime.now() - timedelta(days=days)
    cutoff = cutoff.replace(hour=0, minute=0, second=0, microsecond=0)
    print(f"=== 采集窗口: {cutoff:%Y-%m-%d} 至今 ===")

    print("[1/4] 证券时报网 - 快讯")
    stcn_kx = crawl_stcn_kx(cutoff)
    print("[2/4] 证券时报网 - 要闻")
    stcn_xw = crawl_stcn_xw(cutoff)
    if reuse_icviews:
        print("[3/4] 半导纵横 - 复用本地 news_icviews.csv")
        ic = load_csv("news_icviews.csv")
    else:
        print("[3/4] 半导纵横 - 产业动态/政策")
        ic = crawl_icviews(cutoff)

    stcn = stcn_kx + stcn_xw
    save_csv(stcn, "news_stcn.csv")
    save_csv(ic, "news_icviews.csv")

    allrows = stcn + ic
    for r in allrows:
        primary, hits, score = tag_themes(r["title"] + " " + r["summary"] + " " + r["content"][:500])
        r["theme"] = primary
        r["theme_hits"] = hits
        r["theme_score"] = score
        r["content_len"] = len(r["content"])
    allrows = deduplicate(allrows)
    fields = ["dup_group", "is_dup", "dup_count", "sources", "source", "source_name", "channel",
              "date", "publish_time", "title", "summary", "content", "content_len", "theme",
              "theme_hits", "theme_score", "tags", "url", "news_id"]
    save_csv(allrows, "news_merged_dedup.csv", fields)
    print(f"\n总计 {len(allrows)} 条，事件簇 {len({r['dup_group'] for r in allrows})} 个")


if __name__ == "__main__":
    import sys
    main(days=7, reuse_icviews="--reuse-icviews" in sys.argv)
