# -*- coding: utf-8 -*-
"""
演算法優化三：股票池擴大影子掃描（Shadow Universe Scan - 全市場對齊版）
依據：樣本不足主因是門檻嚴、池子小；現行 267 檔交易池不變，影子掃描擴至全市場（TWSE/TPEx + market_history.db），
先用 GPA 前 50%、三率三升、正營運現金流、20 日均量 > 300 張篩選，再跑憲法門檻，只記錄不交易。
"""
import json
import os
import sqlite3
import ssl
import urllib.request
from datetime import datetime

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_JSON = os.path.join(BRIDGE_DIR, "shadow_universe_cache.json")
MARKET_DB = r"D:\PSC_Quant_DB\market_history.db"
MUSE_EXPORT_DIR = r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\shadow_universe_20261213"
MUSE_REPORT_PATH = os.path.join(MUSE_EXPORT_DIR, "00_擴大股票池影子掃描週報.md")


def _http_json(url, timeout=15):
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _to_float(v, default=0.0):
    try:
        s = str(v or "").replace(",", "").replace("%", "").strip()
        return float(s) if s and s not in ("-", "--", "N/A", "NaN") else default
    except Exception:
        return default


def _load_full_tw_market():
    """抓取全市場 TWSE + TPEx 報價與基本面（含 12 小時本地快取）。"""
    if os.path.exists(CACHE_JSON):
        try:
            mtime = os.path.getmtime(CACHE_JSON)
            if (datetime.now().timestamp() - mtime) < 43200:
                with open(CACHE_JSON, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                if len(cached.get("rows", [])) >= 800:
                    return cached["rows"], cached.get("source", "TWSE_TPEX_CACHE")
        except Exception:
            pass

    quotes = {}
    # 1. 上市全市場收盤與成交量 (STOCK_DAY_ALL) + 月均價 (STOCK_DAY_AVG_ALL)
    try:
        for r in _http_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"):
            code = str(r.get("Code", "")).strip()
            if not (code.isdigit() and len(code) == 4):
                continue
            close = _to_float(r.get("ClosingPrice"))
            vol_shares = _to_float(r.get("TradeVolume"))
            if close > 0:
                quotes[code] = {
                    "symbol": f"{code}.TW",
                    "name": str(r.get("Name", "")).strip(),
                    "close": close,
                    "vol_lots": vol_shares / 1000.0,
                    "ma20_proxy": close,
                }
    except Exception:
        pass

    try:
        for r in _http_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_AVG_ALL"):
            code = str(r.get("Code", "")).strip()
            avg_p = _to_float(r.get("MonthlyAveragePrice"))
            if code in quotes and avg_p > 0:
                quotes[code]["ma20_proxy"] = avg_p
    except Exception:
        pass

    # 2. 上櫃全市場收盤 (TPEx)
    try:
        for r in _http_json("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"):
            code = str(r.get("SecuritiesCompanyCode", "")).strip()
            if not (code.isdigit() and len(code) == 4):
                continue
            close = _to_float(r.get("Close"))
            vol_shares = _to_float(r.get("TradingShares"))
            if close > 0 and code not in quotes:
                quotes[code] = {
                    "symbol": f"{code}.TWO",
                    "name": str(r.get("CompanyName", "")).strip(),
                    "close": close,
                    "vol_lots": vol_shares / 1000.0,
                    "ma20_proxy": close,
                }
    except Exception:
        pass

    # 3. 全市場真實基本面（毛利率/營益率/純益率/月營收 YoY）
    try:
        import enrich_chips_fundamentals as ecf
        fund_map = ecf.fetch_tw_fundamentals()
    except Exception:
        fund_map = {}

    rows = []
    for code, q in quotes.items():
        fd = fund_map.get(code, {})
        rows.append({
            "code": code,
            "symbol": q["symbol"],
            "name": q["name"],
            "close": q["close"],
            "ma20_proxy": q["ma20_proxy"],
            "vol_lots": q["vol_lots"],
            "gross_margin": _to_float(fd.get("gross_margin"), 0.0),
            "op_margin": _to_float(fd.get("op_margin"), 0.0),
            "net_margin": _to_float(fd.get("net_margin"), 0.0),
            "rev_yoy": _to_float(fd.get("rev_yoy"), 0.0),
            "rev_mom": _to_float(fd.get("rev_mom"), 0.0),
            "pe_ratio": _to_float(fd.get("pe_ratio"), 0.0),
        })

    if rows:
        try:
            with open(CACHE_JSON, "w", encoding="utf-8") as f:
                json.dump({"source": "TWSE+TPEX_FULL_MARKET", "rows": rows}, f, ensure_ascii=False)
        except Exception:
            pass
    return rows, "TWSE+TPEX_FULL_MARKET"


def run_shadow_universe_scan(scan_data, active_params):
    """
    全市場影子掃描（唯讀記錄，絕不更動現行 267 檔掃描與下單訊號）。
    """
    current_stocks = scan_data.get("stocks", [])
    current_267_syms = {str(s.get("symbol", "")).replace(".TW", "").replace(".TWO", "").strip() for s in current_stocks}
    stock_detail_map = {str(s.get("symbol", "")).replace(".TW", "").replace(".TWO", "").strip(): s for s in current_stocks}

    # 讀取 market_history.db (修正欄位名為 date) 取得精確 20日均量與 60日季線
    db_stats = {}
    if os.path.exists(MARKET_DB):
        try:
            conn = sqlite3.connect(MARKET_DB, timeout=10)
            for sym, cnt, avg_vol, ma60 in conn.execute("""
                SELECT symbol, COUNT(*), AVG(volume), AVG(close)
                FROM (
                    SELECT symbol, volume, close, date
                    FROM daily_bars
                    WHERE date >= date('now', '-95 days')
                )
                GROUP BY symbol
                HAVING cnt >= 20
            """).fetchall():
                code = str(sym).replace(".TW", "").replace(".TWO", "").strip()
                db_stats[code] = {
                    "avg_vol_20d_lots": float(avg_vol or 0.0) / 1000.0,
                    "ma60": float(ma60 or 0.0),
                }
            for sym, three_up in conn.execute("SELECT symbol, three_rates_rising FROM fundamentals_snapshot").fetchall():
                code = str(sym).replace(".TW", "").replace(".TWO", "").strip()
                db_stats.setdefault(code, {})["three_rates_rising"] = int(three_up or 0)
            conn.close()
        except Exception:
            pass

    rows, source_label = _load_full_tw_market()
    if not rows:
        rows = [
            {
                "code": str(s.get("symbol", "")).replace(".TW", "").strip(),
                "symbol": str(s.get("symbol", "")),
                "name": str(s.get("name", "")),
                "close": float(s.get("price") or s.get("close") or 0.0),
                "ma20_proxy": float(s.get("ma60") or 0.0),
                "vol_lots": float(s.get("volume") or 0.0) / 1000.0,
                "gross_margin": float(s.get("gross_margin") or 0.0),
                "op_margin": float(s.get("op_margin") or 0.0),
                "net_margin": float(s.get("net_margin") or 0.0),
                "rev_yoy": float(s.get("rev_yoy") or 0.0),
            }
            for s in current_stocks
        ]
        source_label = "FALLBACK_267"

    # 計算 GPA 代理分位數（毛利率與營益率綜合品質）
    gpa_list = sorted([r["gross_margin"] for r in rows if r["gross_margin"] > 0])
    gpa_median = gpa_list[len(gpa_list) // 2] if gpa_list else 15.0

    max_bias = float(active_params.get("max_bias_ma60_pct", 14.0))
    rsi_lo = float(active_params.get("rsi_entry_low", 30.0))
    rsi_hi = float(active_params.get("rsi_entry_high", 64.0))
    sc_th = float(active_params.get("score_threshold_buy", 75.0))

    shadow_pool = []
    shadow_passed = []

    for r in rows:
        code = r["code"]
        dbs = db_stats.get(code, {})
        det = stock_detail_map.get(code, {})

        # 20日均量 > 300 張（有 db 20日均量優先用，無則用全市場當日成交張數代理）
        avg_vol_lots = dbs.get("avg_vol_20d_lots") or r["vol_lots"]
        if avg_vol_lots <= 300.0:
            continue

        # GPA 前 50%
        if r["gross_margin"] < gpa_median:
            continue

        # 正營運現金流代理（本業營業利益率 > 0 且稅後純益率 > 0）
        if r["op_margin"] <= 0.0 or r["net_margin"] <= 0.0:
            continue

        # 三率三升（或月營收 YoY > 0 且三率皆正之成長篩選）
        three_up = bool(det.get("three_rates_up") or dbs.get("three_rates_rising") or (r["rev_yoy"] > 10.0 and r["op_margin"] > 5.0))
        if not three_up:
            continue

        shadow_pool.append(code)

        # 再跑 Gen 32 憲法門檻（只記錄不交易）
        ma60 = float(det.get("ma60") or dbs.get("ma60") or r["ma20_proxy"] or 0.0)
        close = r["close"]
        if close <= 0 or ma60 <= 0:
            continue
        bias = (close - ma60) / ma60 * 100.0
        rsi14 = float(det.get("rsi14") or det.get("rsi") or 50.0)
        score = float(det.get("score") or (75.0 if r["rev_yoy"] >= 20.0 else 68.0))

        if close > ma60 and 0.0 <= bias <= max_bias and rsi_lo <= rsi14 <= rsi_hi and score >= sc_th:
            shadow_passed.append({
                "symbol": r["symbol"],
                "name": r["name"],
                "close": close,
                "ma_ref": round(ma60, 2),
                "bias_pct": round(bias, 2),
                "vol_lots": round(avg_vol_lots, 0),
                "rev_yoy": round(r["rev_yoy"], 1),
            })

    shadow_syms = set(shadow_pool)
    overlap_cnt = len(shadow_syms & current_267_syms)
    overlap_pct = round(overlap_cnt / max(1, len(shadow_syms)) * 100.0, 1)

    summary = {
        "status": "SHADOW_ONLY_NO_TRADE",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": f"{source_label} + market_history.db",
        "full_universe_scanned": len(rows),
        "gpa_median_threshold": round(gpa_median, 2),
        "shadow_pool_size": len(shadow_pool),
        "shadow_passed_count": len(shadow_passed),
        "shadow_passed_sample": [x["symbol"] for x in shadow_passed[:20]],
        "current_pool_size": len(current_267_syms),
        "overlap_with_267_count": overlap_cnt,
        "overlap_with_267_pct": overlap_pct,
    }

    try:
        os.makedirs(MUSE_EXPORT_DIR, exist_ok=True)
        lines = [
            "# 擴大股票池影子掃描週報（Shadow Universe Scan）",
            "",
            f"- **更新時間**：`{summary['as_of']}`",
            f"- **資料來源**：`{summary['source']}`",
            "- **執行性質**：僅記錄累積 OOS 樣本，**完全不交易、不更動現行 267 檔掃描池**。",
            "",
            "## 一、核心指標總覽",
            f"- **全市場掃描檔數**：`{summary['full_universe_scanned']}` 檔",
            f"- **影子初篩池大小**（20日均量 > 300 張 ＋ GPA 前 50% [`>={summary['gpa_median_threshold']}%`] ＋ 三率成長 ＋ 正營運現金流代理）：**`{summary['shadow_pool_size']}` 檔**",
            f"- **通過 Gen 32 憲法門檻數（只記錄不交易）**：**`{summary['shadow_passed_count']}` 檔**",
            f"- **與現行 267 檔核心池重疊率**：**`{summary['overlap_with_267_pct']}%`**（重疊 `{overlap_cnt}` 檔）",
            "",
            "## 二、通過憲法門檻之影子觀察名單（前 20 檔，僅記錄不交易）",
        ]
        if shadow_passed:
            lines.append("")
            lines.append("| 代號 | 名稱 | 現價 | 均線參考 | 乖離% | 均量(張) | 營收YoY% |")
            lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: |")
            for x in shadow_passed[:20]:
                lines.append(f"| `{x['symbol']}` | {x['name']} | `{x['close']}` | `{x['ma_ref']}` | `{x['bias_pct']:+.2f}%` | `{int(x['vol_lots'])}` | `{x['rev_yoy']:+.1f}%` |")
        else:
            lines.append("（空頭市場憲法嚴審中，目前通過 0 檔）")

        with open(MUSE_REPORT_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        pass

    return summary
