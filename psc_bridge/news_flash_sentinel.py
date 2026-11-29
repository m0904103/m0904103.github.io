# -*- coding: utf-8 -*-
"""
================================================================================
📡 Gen 32 消息面 24H 自動哨兵 (News Flash Sentinel)
================================================================================
目的：徹底取代人工複製貼上富途牛牛快訊！
合法抓取 4 大公開免費財經即時快訊源（免登入、純標準庫、支援 GitHub Actions）：
  1. 鉅亨網 (cnyes) 美股＋頭條繁體中文即時快訊 API
  2. CNBC 市場與經濟頭條 RSS
  3. Yahoo Finance 自選持股即時快訊 RSS (SPY, GLD, GOOGL, ITA, KRE, TSM)
  4. Google News 總經風險與地緣衝突 RSS

內建雙語「三級核彈濾網」：
  - 🔴 RED_NUKE    (風險分數 >= 80)：銀行倒閉、戰事封鎖、重大關稅、持股訴訟/暴雷 -> 觸發即時警示
  - 🟡 YELLOW_WATCH (分數 40 ~ 79) ：聯準會、CPI/非農、持股動態、黃金/美債/油價 -> 寫入儀表板
  - ⚪ NOISE        (分數 < 40)    ：無意義盤中雜訊 -> 自動丟棄，絕不洗版！
================================================================================
"""
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "application/json, application/xml, text/xml, */*",
}

WATCHLIST_TICKERS = ["SPY", "VTI", "DIA", "GLD", "SGOV", "GOOGL", "ITA", "PGR", "KRE", "TSM", "NVDA", "AAPL"]

# 🔴 核彈級關鍵字（雙語：命中直接標紅燈警告）
RED_KEYWORDS: List[Tuple[str, str]] = [
    ("bank failure", "銀行倒閉/接管"),
    ("fdic", "FDIC接管銀行"),
    ("seized by", "監管接管"),
    ("bankrupt", "破產違約"),
    ("default", "債務違約"),
    ("credit crisis", "信用危機"),
    ("liquidity crisis", "流動性危機"),
    ("hormuz", "荷姆茲海峽風險"),
    ("blockade", "航道封鎖"),
    ("missile", "飛彈/軍事衝突"),
    ("airstrike", "空襲戰事"),
    ("retaliat", "軍事報復"),
    ("circuit breaker", "熔斷警報"),
    ("crash", "市場崩盤"),
    ("plunge", "重挫暴跌"),
    ("emergency rate", "央行緊急動作"),
    ("lawsuit", "重大訴訟"),
    ("sues ", "提起訴訟"),
    ("sued ", "遭起訴"),
    ("indict", "遭起訴/調查"),
    ("銀行倒閉", "銀行倒閉"),
    ("接管", "金融接管"),
    ("破產", "破產危機"),
    ("違約", "債務違約"),
    ("擠兌", "銀行擠兌"),
    ("荷姆茲", "荷姆茲海峽"),
    ("海峽封鎖", "戰事封鎖"),
    ("航道封鎖", "戰事封鎖"),
    ("海上封鎖", "戰事封鎖"),
    ("空襲", "戰事升溫"),
    ("飛彈", "飛彈攻擊"),
    ("崩盤", "市場崩盤"),
    ("熔斷", "熔斷警報"),
    ("閃崩", "閃崩警報"),
    ("暴跌", "重挫警報"),
    ("起訴", "重大訴訟"),
    ("提告", "重大訴訟"),
    ("緊急降息", "央行緊急動作"),
    ("緊急升息", "央行緊急動作"),
    ("金融危機", "系統性危機"),
    ("區域銀行", "區域銀行風險"),
    ("私募信貸", "私募信貸風險"),
]

# 🟡 關注級關鍵字（總經、聯準會、關稅、持股核心）
YELLOW_KEYWORDS: List[Tuple[str, str]] = [
    ("fed ", "聯準會"),
    ("federal reserve", "聯準會"),
    ("fomc", "FOMC會議"),
    ("powell", "鮑爾談話"),
    ("tariff", "川普關稅"),
    ("trump", "川普政策"),
    ("inflation", "通膨數據"),
    ("cpi", "CPI通膨"),
    ("payroll", "非農就業"),
    ("treasury", "美債殖利率"),
    ("yield", "殖利率變動"),
    ("gold", "黃金動態"),
    ("oil", "原油動態"),
    ("crude", "原油動態"),
    ("vix", "恐慌指數"),
    ("s&p 500", "美股大盤"),
    ("nasdaq", "那斯達克"),
    ("nvidia", "AI龍頭NVDA"),
    ("tsmc", "台積電"),
    ("alphabet", "持股GOOGL"),
    ("google", "持股GOOGL"),
    ("apple", "科技權值AAPL"),
    ("openai", "AI產業鏈"),
    ("聯準會", "聯準會"),
    ("鮑爾", "鮑爾談話"),
    ("降息", "利率政策"),
    ("升息", "利率政策"),
    ("關稅", "關稅政策"),
    ("川普", "川普政策"),
    ("非農", "非農就業"),
    ("通膨", "通膨數據"),
    ("美債", "美債殖利率"),
    ("黃金", "黃金動態"),
    ("原油", "原油動態"),
    ("台積電", "台積電"),
    ("輝達", "AI龍頭NVDA"),
    ("google", "持股GOOGL"),
    ("美股", "美股盤勢"),
    ("道瓊", "美股大盤"),
    ("標普", "美股大盤"),
    ("那斯達克", "那斯達克"),
    ("法說會", "法說會"),
    ("財報", "財報動態"),
]


def _clean_text(s: str) -> str:
    if not s:
        return ""
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _http_get(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_cnyes(category: str = "us_stock", limit: int = 15) -> List[Dict[str, Any]]:
    """抓取鉅亨網公開即時快訊 API（繁體中文）。"""
    url = f"https://api.cnyes.com/media/api/v1/newslist/category/{category}?limit={limit}"
    items: List[Dict[str, Any]] = []
    try:
        data = json.loads(_http_get(url))
        rows = data.get("items", {}).get("data", [])
        for r in rows:
            title = _clean_text(r.get("title", ""))
            summary = _clean_text(r.get("summary", ""))
            ts = r.get("publishAt")
            pub_str = (
                datetime.fromtimestamp(int(ts), timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                if ts
                else ""
            )
            nid = r.get("newsId", "")
            link = f"https://news.cnyes.com/news/id/{nid}" if nid else ""
            if title:
                items.append({
                    "source": f"鉅亨網({category})",
                    "title": title,
                    "summary": summary[:160],
                    "published": pub_str,
                    "url": link,
                })
    except Exception as e:
        items.append({"source": f"鉅亨網({category})", "error": str(e)})
    return items


def fetch_rss(url: str, source_name: str, limit: int = 15) -> List[Dict[str, Any]]:
    """抓取標準財經 RSS（CNBC / Yahoo Finance / Google News）。"""
    items: List[Dict[str, Any]] = []
    try:
        xml_text = _http_get(url)
        root = ET.fromstring(xml_text)
        for node in root.findall(".//item")[:limit]:
            title = _clean_text(node.findtext("title", ""))
            desc = _clean_text(node.findtext("description", ""))
            pub = _clean_text(node.findtext("pubDate", ""))
            link = _clean_text(node.findtext("link", ""))
            if title:
                items.append({
                    "source": source_name,
                    "title": title,
                    "summary": desc[:160],
                    "published": pub,
                    "url": link,
                })
    except Exception as e:
        items.append({"source": source_name, "error": str(e)})
    return items


def classify_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """雙語三級核彈過濾器：區分 🔴核彈 / 🟡關注 / ⚪雜訊。"""
    blob = f"{item.get('title', '')} {item.get('summary', '')}".lower()
    red_tags: List[str] = []
    yellow_tags: List[str] = []

    for kw, tag in RED_KEYWORDS:
        if kw in blob and tag not in red_tags:
            red_tags.append(tag)
    for kw, tag in YELLOW_KEYWORDS:
        if kw in blob and tag not in yellow_tags:
            yellow_tags.append(tag)

    # 檢查是否命中大哥自選持股代號
    hit_tickers = [t for t in WATCHLIST_TICKERS if re.search(rf"\b{t.lower()}\b", blob)]

    score = min(100, len(red_tags) * 45 + len(yellow_tags) * 18 + len(hit_tickers) * 20)
    if red_tags:
        score = max(score, 80)
        level = "RED_NUKE"
    elif score >= 36 or hit_tickers:
        level = "YELLOW_WATCH"
    else:
        level = "NOISE"

    return {
        **item,
        "level": level,
        "risk_score": score,
        "tags": (red_tags + yellow_tags)[:4],
        "hit_tickers": hit_tickers,
    }


def run_news_sentinel() -> Dict[str, Any]:
    raw_feeds: List[Dict[str, Any]] = []
    raw_feeds.extend(fetch_cnyes("us_stock", limit=15))
    raw_feeds.extend(fetch_cnyes("headline", limit=15))
    raw_feeds.extend(
        fetch_rss(
            "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
            "CNBC_TopNews",
            limit=12,
        )
    )
    raw_feeds.extend(
        fetch_rss(
            "https://feeds.finance.yahoo.com/rss/2.0/headline?s=SPY,GLD,GOOGL,ITA,KRE,TSM&region=US&lang=en-US",
            "YahooFinance_Watchlist",
            limit=15,
        )
    )
    raw_feeds.extend(
        fetch_rss(
            "https://news.google.com/rss/search?q=Federal+Reserve+OR+tariff+OR+bank+failure+OR+Hormuz+OR+gold+price&hl=en-US&gl=US&ceid=US:en",
            "GoogleNews_MacroRisk",
            limit=12,
        )
    )

    errors = [x for x in raw_feeds if "error" in x]
    valid = [x for x in raw_feeds if "error" not in x]

    # 去重（依標題前 28 字）
    seen = set()
    deduped = []
    for item in valid:
        key = re.sub(r"\W+", "", item["title"].lower())[:28]
        if key and key not in seen:
            seen.add(key)
            deduped.append(classify_item(item))

    red_alerts = sorted([x for x in deduped if x["level"] == "RED_NUKE"], key=lambda x: x["risk_score"], reverse=True)
    yellow_watch = sorted([x for x in deduped if x["level"] == "YELLOW_WATCH"], key=lambda x: x["risk_score"], reverse=True)
    noise_count = sum(1 for x in deduped if x["level"] == "NOISE")

    # 計算整體消息面風險溫度 (0~100)
    risk_temp = min(100, len(red_alerts) * 18 + min(30, len(yellow_watch) * 2))
    regime = "RED_ALERT" if len(red_alerts) >= 3 else ("YELLOW_CAUTION" if len(red_alerts) >= 1 else "GREEN_CALM")

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sources_status": {
            "total_fetched": len(valid),
            "unique_articles": len(deduped),
            "feed_errors": errors,
        },
        "news_risk_temperature": risk_temp,
        "news_regime": regime,
        "summary_counts": {
            "red_nuke_alerts": len(red_alerts),
            "yellow_watch": len(yellow_watch),
            "noise_filtered_out": noise_count,
        },
        "red_nuke_top": red_alerts[:10],
        "yellow_watch_top": yellow_watch[:12],
    }


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    report = run_news_sentinel()
    with open("news_flash_latest.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
