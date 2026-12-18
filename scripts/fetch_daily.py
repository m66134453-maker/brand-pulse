import datetime
import hashlib
import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

# ==================== 配置区 ====================
DATA_DIR = "data"
MANIFEST_PATH = os.path.join(DATA_DIR, "manifest.json")
RETENTION_DAYS = 365
MAX_ITEMS_PER_ORG = 4
TZ_CN = datetime.timezone(datetime.timedelta(hours=8))

INSTITUTIONS = [
    # 公募基金 (8)
    {"name": "易方达基金", "group": "公募基金", "lang": "zh", "queries": ["易方达基金"]},
    {"name": "华夏基金", "group": "公募基金", "lang": "zh", "queries": ["华夏基金"]},
    {"name": "广发基金", "group": "公募基金", "lang": "zh", "queries": ["广发基金"]},
    {"name": "博时基金", "group": "公募基金", "lang": "zh", "queries": ["博时基金"]},
    {"name": "嘉实基金", "group": "公募基金", "lang": "zh", "queries": ["嘉实基金"]},
    {"name": "富国基金", "group": "公募基金", "lang": "zh", "queries": ["富国基金"]},
    {"name": "景顺长城基金", "group": "公募基金", "lang": "zh", "queries": ["景顺长城基金"]},
    {"name": "汇添富基金", "group": "公募基金", "lang": "zh", "queries": ["汇添富基金"]},
    # 国内私募 (10)
    {"name": "高瓴资本", "group": "国内私募", "lang": "zh", "queries": ["高瓴资本", "高瓴"]},
    {"name": "高毅资产", "group": "国内私募", "lang": "zh", "queries": ["高毅资产"]},
    {"name": "九坤投资", "group": "国内私募", "lang": "zh", "queries": ["九坤投资"]},
    {"name": "景林资产", "group": "国内私募", "lang": "zh", "queries": ["景林资产"]},
    {"name": "仁桥资产", "group": "国内私募", "lang": "zh", "queries": ["仁桥资产"]},
    {"name": "重阳投资", "group": "国内私募", "lang": "zh", "queries": ["重阳投资"]},
    {"name": "中欧瑞博", "group": "国内私募", "lang": "zh", "queries": ["中欧瑞博"]},
    {"name": "灵均投资", "group": "国内私募", "lang": "zh", "queries": ["灵均投资"]},
    {"name": "衍复投资", "group": "国内私募", "lang": "zh", "queries": ["衍复投资"]},
    {"name": "喜马拉雅资本", "group": "国内私募", "lang": "zh", "queries": ["喜马拉雅资本", "李录"]},
    # 海外机构 (6)
    {"name": "桥水基金", "group": "海外机构", "lang": "both", "queries": ["桥水基金", '"Bridgewater Associates"']},
    {"name": "贝莱德", "group": "海外机构", "lang": "both", "queries": ["贝莱德", '"BlackRock"']},
    {"name": "Baillie Gifford", "group": "海外机构", "lang": "en", "queries": ['"Baillie Gifford"']},
    {"name": "Duquesne Family Office", "group": "海外机构", "lang": "en", "queries": ['"Duquesne Family Office"', '"Stanley Druckenmiller"']},
    {"name": "Wellington Management", "group": "海外机构", "lang": "en", "queries": ['"Wellington Management"']},
    {"name": "Capital Group", "group": "海外机构", "lang": "en", "queries": ['"Capital Group"']},
]

NOISE_KEYWORDS = [
    # 国内例行公告噪音
    "基金净值", "暂停申购", "恢复申购", "暂停大额申购", "分红公告",
    "收益分配", "流动性服务商", "溢价风险提示", "招募说明书更新",
    "基金份额发售", "清算报告", "基金经理变更公告",
    # 海外纯监管持仓披露
    "form 8.3", "form 8.5", "reg -", "rns", "tr-1:", "director/pdmr",
    # 非财经/同名社会案件噪音（过滤桥水等同名地名/人名）
    "police", "shooting", "suspect", "rifle", "shell casings", "affidavit",
    "homicide", "murder", "arrested", "fatal", "crash", "firefighters",
    "obituary", "high school", "football", "basketball", "weather forecast",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


# ==================== 工具函数 ====================
def clean_text(text: str) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_mostly_english(text: str) -> bool:
    if not text:
        return False
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_chars = len(re.findall(r"[A-Za-z]", text))
    return en_chars > 15 and zh_chars < 4


def is_noise(title: str, summary: str) -> bool:
    combined = f"{title} {summary}".lower()
    return any(kw in combined for kw in NOISE_KEYWORDS)


def classify_action(title: str, summary: str) -> str:
    text = f"{title} {summary}".lower()
    if any(k in text for k in ["播客", "视频", "直播", "podcast", "video", "interview", "webinar", "专访", "对话"]):
        return "音视频"
    if any(k in text for k in ["峰会", "论坛", "年会", "路演", "发布会", "策略会", "summit", "conference", "forum", "event"]):
        return "线下/线上活动"
    if any(k in text for k in ["观点", "展望", "深度", "专栏", "致投资者", "白皮书", "研报", "outlook", "insight", "commentary", "letter", "report"]):
        return "观点长文/专栏"
    return "核心财经媒体报道"


# ==================== 双引擎英译中 ====================
def _translate_google(text: str) -> str:
    url = (
        "https://translate.googleapis.com/translate_a/single"
        "?client=gtx&sl=auto&tl=zh-CN&dt=t&q=" + urllib.parse.quote(text)
    )
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        translated = "".join(part[0] for part in data[0] if part and part[0])
        return translated.strip()


def _translate_mymemory(text: str) -> str:
    url = (
        "https://api.mymemory.translated.net/get"
        "?langpair=en|zh-CN&q=" + urllib.parse.quote(text[:450])
    )
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        translated = data.get("responseData", {}).get("translatedText", "")
        if translated and "MYMEMORY WARNING" not in translated.upper():
            return html.unescape(translated).strip()
    return ""


def translate_en_to_zh(text: str) -> str:
    text = clean_text(text)
    if not text or not is_mostly_english(text):
        return ""
    for engine in (_translate_google, _translate_mymemory):
        try:
            res = engine(text)
            if res and re.search(r"[\u4e00-\u9fff]", res):
                return res
        except Exception:
            continue
    return ""


# ==================== 新闻抓取 ====================
def fetch_google_news_rss(query: str, is_zh: bool) -> list:
    encoded_q = urllib.parse.quote(f"{query} when:2d")
    if is_zh:
        url = f"https://news.google.com/rss/search?q={encoded_q}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
    else:
        url = f"https://news.google.com/rss/search?q={encoded_q}&hl=en-US&gl=US&ceid=US:en"

    req = urllib.request.Request(url, headers=HEADERS)
    items = []
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall("./channel/item")[:8]:
            title = clean_text(item.findtext("title", ""))
            link = clean_text(item.findtext("link", ""))
            pub_raw = item.findtext("pubDate", "")
            desc = clean_text(item.findtext("description", ""))
            source_el = item.find("source")
            source = clean_text(source_el.text) if source_el is not None and source_el.text else "公开媒体"

            try:
                dt = parsedate_to_datetime(pub_raw).astimezone(TZ_CN)
                pub_str = dt.strftime("%Y-%m-%d %H:%M")
            except Exception:
                pub_str = datetime.datetime.now(TZ_CN).strftime("%Y-%m-%d %H:%M")

            items.append({
                "title": title,
                "link": link,
                "published_at": pub_str,
                "raw_summary": desc,
                "source": source,
            })
    except Exception as e:
        print(f"[WARN] Fetch failed for {query}: {e}")
    return items


def build_daily_records(today_str: str) -> list:
    records = []
    seen_keys = set()

    for inst in INSTITUTIONS:
        org_items = []
        for q in inst["queries"]:
            is_zh_query = bool(re.search(r"[\u4e00-\u9fff]", q))
            fetched = fetch_google_news_rss(q, is_zh=is_zh_query)
            for raw in fetched:
                title = raw["title"]
                if not title or is_noise(title, raw["raw_summary"]):
                    continue

                dedup_key = hashlib.md5(f"{inst['name']}::{title.lower()}".encode("utf-8")).hexdigest()
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)

                display_title = title
                summary = raw["raw_summary"]

                # 英文自动双引擎翻译
                if is_mostly_english(title):
                    zh_title = translate_en_to_zh(title)
                    if zh_title:
                        display_title = f"{title}｜{zh_title}"
                        summary = f"【中文摘要】{zh_title}（来源：{raw['source']}，涉及 {inst['name']} 最新动态）。"
                    else:
                        summary = f"围绕「{title}」，{inst['name']} 通过 {raw['source']} 释放最新品牌与投研动向。"
                    time.sleep(0.25)  # 轻微节流，降低免费接口 429 概率
                else:
                    if not summary or summary == title or len(summary) < 12:
                        summary = f"围绕「{title}」，{inst['name']} 通过 {raw['source']} 释放最新品牌与投研动向。"

                action_type = classify_action(display_title, summary)
                org_items.append({
                    "id": dedup_key[:12],
                    "date": today_str,
                    "published_at": raw["published_at"],
                    "institution": inst["name"],
                    "group": inst["group"],
                    "action_type": action_type,
                    "source": raw["source"],
                    "title": display_title,
                    "summary": summary,
                    "url": raw["link"],
                    "signal": f"媒体聚焦 · {inst['name']}",
                    "tags": [inst["name"], action_type],
                })
                if len(org_items) >= MAX_ITEMS_PER_ORG:
                    break
            if len(org_items) >= MAX_ITEMS_PER_ORG:
                break
        records.extend(org_items)

    records.sort(key=lambda x: x["published_at"], reverse=True)
    return records


# ==================== 归档与 Manifest 维护 ====================
def save_and_prune(today_str: str, records: list):
    os.makedirs(DATA_DIR, exist_ok=True)
    daily_file = os.path.join(DATA_DIR, f"{today_str}.json")
    payload = {
        "date": today_str,
        "updated_at": datetime.datetime.now(TZ_CN).strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(records),
        "items": records,
    }
    with open(daily_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    # 扫描并清理超过 365 天的历史文件
    cutoff = datetime.datetime.now(TZ_CN).date() - datetime.timedelta(days=RETENTION_DAYS)
    dates = []
    for fname in os.listdir(DATA_DIR):
        m = re.match(r"^(\d{4}-\d{2}-\d{2})\.json$", fname)
        if not m:
            continue
        d_str = m.group(1)
        try:
            d_obj = datetime.date.fromisoformat(d_str)
            if d_obj < cutoff:
                os.remove(os.path.join(DATA_DIR, fname))
            else:
                dates.append(d_str)
        except ValueError:
            continue

    dates.sort(reverse=True)
    manifest = {
        "latest": dates[0] if dates else today_str,
        "dates": dates,
        "updated_at": payload["updated_at"],
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"[OK] Saved {len(records)} items to {daily_file}. Total archived days: {len(dates)}")


if __name__ == "__main__":
    today = datetime.datetime.now(TZ_CN).strftime("%Y-%m-%d")
    items = build_daily_records(today)
    save_and_prune(today, items)
