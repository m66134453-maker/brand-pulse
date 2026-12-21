#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
资管品牌雷达 · Brand Pulse 每日自动采集脚本
仅使用 Python 标准库，零外部依赖。
"""

import datetime
import email.utils
import hashlib
import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

CN_TZ = datetime.timezone(datetime.timedelta(hours=8))
NOW_CN = datetime.datetime.now(CN_TZ)
TODAY_STR = NOW_CN.strftime("%Y-%m-%d")

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
MAX_KEEP_DAYS = 365
MAX_ITEMS_PER_ORG = 3

INSTITUTIONS = [
    # ================= 公募基金（8 家） =================
    {
        "id": "efund",
        "name": "易方达基金",
        "region": "cn",
        "queries": [
            '易方达基金 观点 OR 专访 OR 路演 OR 策略 OR 视频',
            '易方达 基金经理 发声 OR 调研 OR 播客'
        ],
        "keywords": ["易方达", "张坤", "萧楠", "陈皓", "张清华"]
    },
    {
        "id": "chinaamc",
        "name": "华夏基金",
        "region": "cn",
        "queries": [
            '华夏基金 观点 OR 专访 OR 策略会 OR ETF OR 播客',
            '华夏基金 路演 OR 直播 OR 投研'
        ],
        "keywords": ["华夏基金", "华夏投研", "荣膺", "徐猛"]
    },
    {
        "id": "gffund",
        "name": "广发基金",
        "region": "cn",
        "queries": [
            '广发基金 观点 OR 策略会 OR 专访 OR 直播',
            '广发基金 基金经理 调研 OR 发声 OR 活动'
        ],
        "keywords": ["广发基金", "刘格菘", "傅友兴", "林英睿"]
    },
    {
        "id": "bosera",
        "name": "博时基金",
        "region": "cn",
        "queries": [
            '博时基金 观点 OR 策略会 OR 专访 OR 直播 OR 视频',
            '博时基金 投研 OR 峰会 OR 播客 OR 发声'
        ],
        "keywords": ["博时基金", "博时投研", "曾鹏", "肖瑞瑾"]
    },
    {
        "id": "jsfund",
        "name": "嘉实基金",
        "region": "cn",
        "queries": [
            '嘉实基金 观点 OR 策略会 OR 专访 OR 播客 OR 视频',
            '嘉实基金 基金经理 路演 OR 发声 OR 投研'
        ],
        "keywords": ["嘉实基金", "归凯", "姚志鹏", "谭丽"]
    },
    {
        "id": "fullgoal",
        "name": "富国基金",
        "region": "cn",
        "queries": [
            '富国基金 观点 OR 策略会 OR 专访 OR 直播 OR 路演',
            '富国基金 基金经理 发声 OR 调研 OR 播客'
        ],
        "keywords": ["富国基金", "朱少醒", "范妍", "王园园"]
    },
    {
        "id": "igwf",
        "name": "景顺长城基金",
        "region": "cn",
        "queries": [
            '景顺长城 观点 OR 策略会 OR 专访 OR 视频 OR 播客',
            '景顺长城 基金经理 路演 OR 发声 OR 调研'
        ],
        "keywords": ["景顺长城", "刘彦春", "杨锐文", "鲍无可"]
    },
    {
        "id": "htffund",
        "name": "汇添富基金",
        "region": "cn",
        "queries": [
            '汇添富基金 观点 OR 策略会 OR 专访 OR 直播 OR 路演',
            '汇添富 基金经理 发声 OR 投研 OR 活动'
        ],
        "keywords": ["汇添富", "胡昕炜", "劳杰男", "杨瑨"]
    },

    # ================= 国内私募（9 家） =================
    {
        "id": "hillhouse",
        "name": "高瓴资本",
        "region": "cn",
        "queries": [
            '高瓴资本 OR 高瓴创投 观点 OR 专访 OR 峰会 OR 产业',
            '"Hillhouse" OR "Hillhouse Investment" interview OR insights OR summit'
        ],
        "keywords": ["高瓴", "张磊", "Hillhouse"]
    },
    {
        "id": "gaoyi",
        "name": "高毅资产",
        "region": "cn",
        "queries": [
            '高毅资产 观点 OR 专访 OR 演讲 OR 路演',
            '高毅 邓晓峰 OR 冯柳 OR 邱国鹭 发声'
        ],
        "keywords": ["高毅", "邓晓峰", "冯柳", "邱国鹭", "卓利伟"]
    },
    {
        "id": "ubiquant",
        "name": "九坤投资",
        "region": "cn",
        "queries": [
            '九坤投资 量化 OR 观点 OR 峰会 OR 播客 OR 专访',
            '九坤 王琛 OR 姚齐聪 演讲 OR 发声'
        ],
        "keywords": ["九坤", "王琛", "姚齐聪", "Ubiquant"]
    },
    {
        "id": "greenwoods",
        "name": "景林资产",
        "region": "cn",
        "queries": [
            '景林资产 观点 OR 专访 OR 演讲 OR 致投资者信 OR 路演',
            '"Greenwoods Asset Management" interview OR letter OR outlook'
        ],
        "keywords": ["景林", "蒋锦志", "高云程", "蒋彤", "Greenwoods"]
    },
    {
        "id": "renqiao",
        "name": "仁桥资产",
        "region": "cn",
        "queries": [
            '仁桥资产 OR 夏俊杰 观点 OR 月报 OR 专访 OR 演讲',
            '仁桥资产 逆向投资 OR 路演 OR 发声'
        ],
        "keywords": ["仁桥资产", "夏俊杰", "仁桥"]
    },
    {
        "id": "chongyang",
        "name": "重阳投资",
        "region": "cn",
        "queries": [
            '重阳投资 观点 OR 问答 OR 专访 OR 演讲 OR 策略',
            '重阳投资 裘国根 OR 王庆 OR 寇志伟 发声'
        ],
        "keywords": ["重阳投资", "裘国根", "王庆", "寇志伟"]
    },
    {
        "id": "rabofund",
        "name": "中欧瑞博",
        "region": "cn",
        "queries": [
            '中欧瑞博 OR 吴伟志 观点 OR 专访 OR 演讲 OR 路演',
            '中欧瑞博 直播 OR 视频 OR 策略'
        ],
        "keywords": ["中欧瑞博", "吴伟志"]
    },
    {
        "id": "lingjun",
        "name": "灵均投资",
        "region": "cn",
        "queries": [
            '灵均投资 量化 OR 观点 OR 专访 OR 峰会 OR 路演',
            '灵均投资 品牌 OR 公益 OR 活动 OR 发声'
        ],
        "keywords": ["灵均投资", "灵均", "蔡枚杰", "马志宇"]
    },
    {
        "id": "yanfu",
        "name": "衍复投资",
        "region": "cn",
        "queries": [
            '衍复投资 量化 OR 观点 OR 专访 OR 峰会 OR 演讲',
            '衍复投资 高亢 OR 招聘 OR 活动 OR 发声'
        ],
        "keywords": ["衍复投资", "衍复", "高亢"]
    },

    # ================= 海外机构（7 家） =================
    {
        "id": "himalaya",
        "name": "喜马拉雅资本",
        "region": "overseas",
        "queries": [
            '"Himalaya Capital" OR "Li Lu" interview OR speech OR lecture OR podcast OR letter',
            '喜马拉雅资本 OR 李录 演讲 OR 专访 OR 价值投资'
        ],
        "keywords": ["Himalaya Capital", "Li Lu", "喜马拉雅资本", "李录"]
    },
    {
        "id": "bridgewater",
        "name": "桥水基金",
        "region": "overseas",
        "queries": [
            '"Bridgewater Associates" insights OR podcast OR video OR conference OR outlook OR fund',
            '"Ray Dalio" OR "Nir Bar Dea" OR "Karen Karniol-Tambour" interview OR speech OR CNBC OR Bloomberg'
        ],
        "keywords": ["Bridgewater Associates", "Ray Dalio", "Karniol-Tambour", "Bar Dea", "桥水"]
    },
    {
        "id": "blackrock",
        "name": "贝莱德",
        "region": "overseas",
        "queries": [
            '"BlackRock Investment Institute" OR "BlackRock" outlook OR podcast OR video OR campaign OR webinar',
            '"Larry Fink" OR "BlackRock" interview OR summit OR "thought leadership" OR CNBC OR Bloomberg'
        ],
        "keywords": ["BlackRock", "Larry Fink", "贝莱德"]
    },
    {
        "id": "bailliegifford",
        "name": "Baillie Gifford",
        "region": "overseas",
        "queries": [
            '"Baillie Gifford" insights OR podcast OR video OR outlook OR webinar OR "Actual Investors"',
            '"Baillie Gifford" interview OR conference OR sponsorship OR campaign OR "thought leadership"'
        ],
        "keywords": ["Baillie Gifford"]
    },
    {
        "id": "duquesne",
        "name": "Duquesne Family Office",
        "region": "overseas",
        "queries": [
            '"Duquesne Family Office" OR "Stanley Druckenmiller" interview OR conference OR speech OR podcast',
            '"Stanley Druckenmiller" CNBC OR Bloomberg OR summit OR outlook OR fireside'
        ],
        "keywords": ["Duquesne", "Druckenmiller"]
    },
    {
        "id": "wellington",
        "name": "Wellington Management",
        "region": "overseas",
        "queries": [
            '"Wellington Management" insights OR outlook OR podcast OR video OR webinar OR report',
            '"Wellington Management" interview OR conference OR summit OR "thought leadership" OR campaign'
        ],
        "keywords": ["Wellington Management", "Wellington"]
    },
    {
        "id": "capitalgroup",
        "name": "Capital Group",
        "region": "overseas",
        "queries": [
            '"Capital Group" outlook OR insights OR podcast OR video OR webinar OR "thought leadership"',
            '"Capital Group" interview OR campaign OR conference OR brand OR Bloomberg OR CNBC'
        ],
        "keywords": ["Capital Group"]
    }
]

NOISE_WORDS = [
    "基金份额净值", "暂停大额申购", "恢复大额申购", "分红公告",
    "招募说明书更新", "基金产品资料概要", "开放日常申购", "清算报告",
    "declares monthly distribution", "declares quarterly dividend", "net asset value",
    "form 8.3", "form 8.5", "form 13f", "schedule 13g", "schedule 13d", "reg -", "tr-1:",
    "police", "shooting", "suspect", "rifle", "shell casings", "affidavit",
    "homicide", "murder", "arrested", "fatal", "obituary", "firefighters"
]

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def is_mostly_english(text: str) -> bool:
    """判断文本是否为英文主导（用于自动触发英译中）"""
    if not text:
        return False
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_chars = len(re.findall(r"[A-Za-z]", text))
    return en_chars >= 8 and zh_chars < 4


def translate_to_zh(text: str, timeout: int = 10) -> str:
    """零成本三通道英译中：Google gtx -> Google clients5 -> MyMemory，带轻微节流防限流"""
    cleaned = (text or "").strip()
    if not cleaned or not is_mostly_english(cleaned):
        return ""

    snippet = cleaned[:450]
    time.sleep(0.3)

    # 1. Google Translate gtx 通道
    try:
        q = urllib.parse.quote(snippet)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=zh-CN&dt=t&q={q}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, list) and data and isinstance(data[0], list):
            translated = "".join(seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0]).strip()
            if translated and re.search(r"[\u4e00-\u9fff]", translated):
                return translated
    except Exception as exc:
        print(f"[WARN] Google gtx 翻译失败，切换备用通道: {exc}")

    # 2. Google Translate clients5 备用通道
    try:
        q = urllib.parse.quote(snippet)
        url = f"https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=auto&tl=zh-CN&q={q}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        translated = ""
        if isinstance(data, list) and data:
            first = data[0]
            translated = first[0] if isinstance(first, list) and first else (first if isinstance(first, str) else "")
        translated = (translated or "").strip()
        if translated and re.search(r"[\u4e00-\u9fff]", translated):
            return translated
    except Exception as exc:
        print(f"[WARN] Google clients5 翻译失败，切换第三通道: {exc}")

    # 3. 第三备用：MyMemory 免费接口
    try:
        q = urllib.parse.quote(snippet[:350])
        url = f"https://api.mymemory.translated.net/get?q={q}&langpair=en|zh-CN"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        translated = (data.get("responseData", {}).get("translatedText") or "").strip()
        if translated and re.search(r"[\u4e00-\u9fff]", translated) and "MYMEMORY WARNING" not in translated.upper():
            return translated
    except Exception as exc:
        print(f"[WARN] MyMemory 翻译接口失败: {exc}")

    return ""


def clean_html(raw_text: str) -> str:
    if not raw_text:
        return ""
    text = html.unescape(raw_text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fetch_rss(url: str, timeout: int = 15) -> list:
    items = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        root = ET.fromstring(data)
        for item in root.findall(".//item"):
            title = clean_html(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = clean_html(item.findtext("description") or "")
            pub_date_raw = (item.findtext("pubDate") or "").strip()
            source_el = item.find("source")
            source_name = clean_html(source_el.text) if (source_el is not None and source_el.text) else ""

            if not source_name and " - " in title:
                parts = title.rsplit(" - ", 1)
                if len(parts[1]) <= 24:
                    title, source_name = parts[0].strip(), parts[1].strip()

            items.append({
                "title": title,
                "link": link,
                "description": desc,
                "pub_date_raw": pub_date_raw,
                "source_name": source_name or "公开财经信源"
            })
    except Exception as exc:
        print(f"[WARN] RSS 抓取失败: {url[:80]}... -> {exc}")
    return items


def parse_pub_datetime(pub_raw: str) -> datetime.datetime:
    if not pub_raw:
        return NOW_CN
    try:
        dt = email.utils.parsedate_to_datetime(pub_raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(CN_TZ)
    except Exception:
        return NOW_CN


def is_recent(dt: datetime.datetime, hours: int = 72) -> bool:
    delta = NOW_CN - dt
    return -datetime.timedelta(hours=12) <= delta <= datetime.timedelta(hours=hours)


def classify_action_type(title: str, desc: str, source_name: str) -> tuple:
    text = f"{title} {desc} {source_name}".lower()
    av_kw = [
        "播客", "podcast", "视频", "音频", "直播回放", "video", "youtube",
        "对话录", "音视频", "短视频", "专访视频", "watch:", "listen:", "episode", "cnbc", "bloomberg tv"
    ]
    event_kw = [
        "策略会", "峰会", "论坛", "圆桌", "路演", "发布会", "调研活动", "线下", "直播预告",
        "summit", "conference", "webinar", "forum", "fireside", "keynote", "sponsorship", "event", "campaign"
    ]
    opinion_kw = [
        "观点", "专栏", "随笔", "展望", "简报", "来信", "股东信", "致投资者信", "月报", "白皮书",
        "研究报告", "策略报告", "insights", "outlook", "commentary", "letter", "whitepaper",
        "thought leadership", "report", "perspectives", "actual investors"
    ]

    if any(k in text for k in av_kw):
        return "av", "音视频 / 播客线索"
    if any(k in text for k in event_kw):
        return "event", "活动 / 路演 / 峰会"
    if any(k in text for k in opinion_kw):
        return "opinion", "观点专栏 / 研究简报"
    return "media", "核心财经媒体报道"


def extract_signal_and_entities(org: dict, title: str, desc: str, action_type: str) -> tuple:
    text = f"{title} {desc}"
    topic_map = [
        ("AI算力与应用", ["ai", "人工智能", "大模型", "算力", "机器人", "具身智能"]),
        ("红利与现金流", ["红利", "高股息", "自由现金流", "分红"]),
        ("ETF与指数配置", ["etf", "宽基", "指数", "被动投资", "跨境"]),
        ("出海与全球化", ["出海", "全球化", "海外市场", "供应链"]),
        ("宏观利率与配置", ["宏观", "利率", "降息", "通胀", "赤字", "全天候", "multi-asset", "macro", "rates"]),
        ("量化与风控策略", ["量化", "多策略", "风控", "因子", "alpha", "quant"]),
        ("消费与内需复苏", ["消费", "内需", "品牌", "护城河"]),
        ("价值投资与长期主义", ["价值投资", "能力圈", "复利", "长期"])
    ]

    matched_topics = []
    lower_text = text.lower()
    for label, kws in topic_map:
        if any(k in lower_text for k in kws):
            matched_topics.append(label)

    action_prefix = {
        "opinion": "观点输出",
        "av": "音视频发声",
        "event": "市场活动",
        "media": "媒体聚焦"
    }.get(action_type, "品牌动态")

    signal_tag = f"{action_prefix}·{matched_topics[0]}" if matched_topics else f"{action_prefix}·{org['name']}"

    entities = [org["name"]]
    for kw in org["keywords"]:
        if kw.lower() in lower_text and kw not in entities:
            entities.append(kw)
    for t in matched_topics[:2]:
        if t not in entities:
            entities.append(t)

    return signal_tag, entities[:4]


def build_rule_based_points(org_name: str, title: str, desc: str, source_name: str, action_type: str, is_overseas: bool = False) -> dict:
    clean_desc = desc.replace(title, "").replace(source_name, "").strip(" -—|：:·")
    norm_t = re.sub(r"[\W_]+", "", title.lower())
    norm_d = re.sub(r"[\W_]+", "", clean_desc.lower())
    if len(clean_desc) < 20 or (norm_t and norm_d and (norm_d in norm_t or norm_t in norm_d)):
        clean_desc = ""

    is_en_title = is_mostly_english(title)
    title_zh = translate_to_zh(title) if is_en_title else ""
    desc_zh = translate_to_zh(clean_desc) if (clean_desc and is_mostly_english(clean_desc)) else ""

    display_title = f"{title}｜{title_zh}" if title_zh else title

    if desc_zh:
        summary = f"【中文摘要】{desc_zh}"
    elif title_zh:
        summary = f"【中文译文】{title_zh}（信源：{source_name}）"
    elif clean_desc:
        summary = clean_desc
    else:
        summary = f"围绕「{title}」，{org_name}通过{source_name}释放最新品牌与投研动向。"

    summary = summary[:150] + ("..." if len(summary) > 150 else "")
    action_desc = {
        "opinion": "通过公开专栏/展望报告/Thought Leadership 强化投研框架与品牌心智。",
        "av": "借助音视频/播客/财经电视访谈触达更广泛的全球投资受众。",
        "event": "通过策略会、海外峰会、圆桌或品牌赞助活动增强机构影响力。",
        "media": "借助主流财经媒体报道扩大品牌声量与专业观点传播。"
    }.get(action_type, "持续释放机构品牌与市场声音。")

    topic_line = f"{title_zh}（原文：{title}）" if title_zh else title
    key_points = [
        f"核心议题：{topic_line}",
        f"传播路径：{org_name}经由「{source_name}」发声，{action_desc}",
        f"内容要点：{summary}"
    ]
    quote = f"“{title_zh}” / “{title}” —— 摘自 {source_name}" if title_zh else f"“{title}” —— 摘自 {source_name}"

    context_prefix = "监测到海外机构" if is_overseas else "监测到"
    return {
        "displayTitle": display_title,
        "summary": summary,
        "context": f"{context_prefix}{org_name}在「{source_name}」的最新公开品宣与发声动态，已自动归入今日资管品牌雷达批次。",
        "keyPoints": key_points,
        "quote": quote
    }


def enrich_with_llm_if_configured(org_name: str, title: str, desc: str, source_name: str) -> dict:
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        return None

    api_base = os.environ.get("LLM_API_BASE", "https://api.deepseek.com/v1").rstrip("/")
    model = os.environ.get("LLM_MODEL", "deepseek-chat")

    prompt = (
        f"你是资管行业品牌与投研情报编辑。请根据以下公开线索，输出严格 JSON（不要 Markdown 代码块）：\n"
        f"机构：{org_name}\n信源：{source_name}\n标题：{title}\n简介：{desc}\n\n"
        f"JSON 字段要求：\n"
        f'{{"titleZh":"若原标题为英文则给出简洁中文译文，否则留空字符串","summary":"不超过75字的中文核心摘要","context":"不超过80字的传播语境说明",'
        f'"signalTag":"不超过12字的短信号标签","keyPoints":["要点1","要点2","要点3"],'
        f'"quote":"提炼一句适合引用的核心观点金句"}}'
    )

    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3
    }).encode("utf-8")

    try:
        req = urllib.request.Request(
            f"{api_base}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        content = result["choices"][0]["message"]["content"].strip()
        content = re.sub(r"^```(?:json)?|```$", "", content, flags=re.MULTILINE).strip()
        parsed = json.loads(content)
        if isinstance(parsed.get("keyPoints"), list) and len(parsed["keyPoints"]) >= 1:
            return parsed
    except Exception as exc:
        print(f"[WARN] LLM 摘要增强失败，已自动回退规则模式: {exc}")
    return None


def collect_for_institution(org: dict, seen_hashes: set) -> list:
    raw_candidates = []
    is_overseas = org.get("region") == "overseas"
    for query in org["queries"]:
        encoded_q = urllib.parse.quote(query)
        is_en = all(ord(c) < 128 for c in query.replace(" ", ""))
        if is_en:
            gnews_url = f"https://news.google.com/rss/search?q={encoded_q}+when:5d&hl=en-US&gl=US&ceid=US:en"
        else:
            gnews_url = f"https://news.google.com/rss/search?q={encoded_q}+when:3d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
        raw_candidates.extend(fetch_rss(gnews_url))
        time.sleep(0.25)

        if not is_en:
            bing_url = f"https://www.bing.com/news/search?q={encoded_q}&format=rss"
            raw_candidates.extend(fetch_rss(bing_url))
            time.sleep(0.25)

    selected = []
    recent_hours = 120 if is_overseas else 72
    for raw in raw_candidates:
        title = raw["title"]
        if not title or len(title) < 6:
            continue
        combined = f"{title} {raw['description']}".lower()
        if any(nw.lower() in combined for nw in NOISE_WORDS):
            continue

        if not any(kw.lower() in combined for kw in org["keywords"]):
            continue

        dt = parse_pub_datetime(raw["pub_date_raw"])
        if not is_recent(dt, hours=recent_hours):
            continue

        norm_title = re.sub(r"[\W_]+", "", title.lower())[:36]
        dedup_key = hashlib.md5(f"{org['id']}:{norm_title}".encode("utf-8")).hexdigest()
        if dedup_key in seen_hashes:
            continue
        seen_hashes.add(dedup_key)

        action_type, format_meta = classify_action_type(title, raw["description"], raw["source_name"])
        signal_tag, entities = extract_signal_and_entities(org, title, raw["description"], action_type)

        llm_data = enrich_with_llm_if_configured(org["name"], title, raw["description"], raw["source_name"])
        if llm_data:
            llm_title_zh = (llm_data.get("titleZh") or "").strip()
            display_title = f"{title}｜{llm_title_zh}" if (llm_title_zh and is_mostly_english(title)) else title
            summary = llm_data.get("summary") or title
            context = llm_data.get("context") or ""
            key_points = llm_data.get("keyPoints", [])[:3]
            quote = llm_data.get("quote") or f"“{title}”"
            signal_tag = llm_data.get("signalTag") or signal_tag
        else:
            rule_data = build_rule_based_points(
                org["name"], title, raw["description"], raw["source_name"], action_type, is_overseas=is_overseas
            )
            display_title = rule_data["displayTitle"]
            summary = rule_data["summary"]
            context = rule_data["context"]
            key_points = rule_data["keyPoints"]
            quote = rule_data["quote"]

        selected.append({
            "id": f"{TODAY_STR.replace('-', '')}-{dedup_key[:8]}",
            "date": TODAY_STR,
            "timeSlot": dt.strftime("%H:%M"),
            "orgId": org["id"],
            "actionType": action_type,
            "sourceName": raw["source_name"],
            "sourceUrl": raw["link"] or "https://news.google.com",
            "title": display_title,
            "summary": summary,
            "signalTag": signal_tag,
            "entities": entities,
            "formatMeta": format_meta,
            "context": context,
            "keyPoints": key_points,
            "quote": quote,
            "isDispatchKey": len(selected) < 2,
            "_sort_ts": dt.timestamp()
        })

        if len(selected) >= MAX_ITEMS_PER_ORG:
            break

    return selected


def update_manifest():
    date_files = []
    for fname in os.listdir(DATA_DIR):
        if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", fname):
            date_files.append(fname[:-5])

    date_files.sort(reverse=True)

    for old_date in date_files[MAX_KEEP_DAYS:]:
        old_path = os.path.join(DATA_DIR, f"{old_date}.json")
        try:
            os.remove(old_path)
            print(f"[INFO] 已清理过期批次: {old_date}")
        except OSError:
            pass

    kept_dates = date_files[:MAX_KEEP_DAYS]
    manifest = {
        "updatedAt": NOW_CN.isoformat(timespec="seconds"),
        "totalBatches": len(kept_dates),
        "dates": kept_dates
    }

    manifest_path = os.path.join(DATA_DIR, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"[INFO] manifest.json 已更新，当前保留 {len(kept_dates)} 个批次。")


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    seen_hashes = set()
    all_items = []

    print(f"[INFO] 开始采集 {TODAY_STR} 资管品牌动态...")
    for org in INSTITUTIONS:
        org_items = collect_for_institution(org, seen_hashes)
        print(f"  - {org['name']}: 命中 {len(org_items)} 条")
        all_items.extend(org_items)

    all_items.sort(key=lambda x: x.get("_sort_ts", 0), reverse=True)
    for item in all_items:
        item.pop("_sort_ts", None)

    output_path = os.path.join(DATA_DIR, f"{TODAY_STR}.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_items, f, ensure_ascii=False, indent=2)

    print(f"[INFO] 已写入 {output_path}，共 {len(all_items)} 条记录。")
    update_manifest()


if __name__ == "__main__":
    main()
