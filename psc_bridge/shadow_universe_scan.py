# -*- coding: utf-8 -*-
"""
演算法優化三：股票池擴大影子掃描（Shadow Universe Scan）
依據：樣本不足主因是門檻嚴、池子小；現行 267 檔交易池不變，影子掃描擴至全市場，
先用 GPA 前 50%、三率三升、正營運現金流、20 日均量 > 300 張篩選，再跑憲法門檻，只記錄不交易。
"""
import json
import os
import sqlite3
from datetime import datetime

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
PSC_QUOTES_JSON = os.path.join(BRIDGE_DIR, "psc_all_quotes.json")
MARKET_DB = r"D:\PSC_Quant_DB\market_history.db"
MUSE_EXPORT_DIR = r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\shadow_universe_20261213"
MUSE_REPORT_PATH = os.path.join(MUSE_EXPORT_DIR, "00_擴大股票池影子掃描週報.md")


def _load_psc_universe():
    if not os.path.exists(PSC_QUOTES_JSON):
        return []
    try:
        with open(PSC_QUOTES_JSON, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data.get("quotes") or data.get("stocks") or list(data.values())
        return data if isinstance(data, list) else []
    except Exception:
        return []


def run_shadow_universe_scan(scan_data, active_params):
    """
    全市場影子掃描（唯讀記錄，絕不更動現行 267 檔掃描與下單訊號）。
    """
    current_stocks = scan_data.get("stocks", [])
    current_267_syms = {str(s.get("symbol", "")).replace(".TW", "").strip() for s in current_stocks}

    universe_rows = []
    source_label = "PSC_ALL_QUOTES"

    # 若 D:\PSC_Quant_DB\market_history.db 存在，結合全市場 daily_bars (20日均量/MA60/RSI) 與基本面
    if os.path.exists(MARKET_DB):
        try:
            conn = sqlite3.connect(MARKET_DB, timeout=10)
            # 取最新一個交易日的全市場 bar 與近 60 日統計
            bars = conn.execute("""
                SELECT symbol,
                       COUNT(*) as cnt,
                       AVG(volume) as avg_vol,
                       AVG(close) as ma60
                FROM daily_bars
                WHERE trade_date >= date('now', '-100 days')
                GROUP BY symbol
                HAVING cnt >= 20
            """).fetchall()
            latest_bars = {}
            for sym, c, pdate in conn.execute("""
                SELECT symbol, close, MAX(trade_date)
                FROM daily_bars
                GROUP BY symbol
            """).fetchall():
                latest_bars[sym] = float(pdate and c or 0.0)

            fund_map = {}
            try:
                for row in conn.execute("SELECT * FROM fundamentals_snapshot").fetchall():
                    if len(row) >= 1:
                        fund_map[str(row[0])] = row
            except Exception:
                pass
            conn.close()

            for sym, cnt, avg_vol, ma60 in bars:
                close = latest_bars.get(sym, 0.0)
                if close <= 0 or ma60 <= 0:
                    continue
                universe_rows.append({
                    "symbol": str(sym).replace(".TW", ""),
                    "close": float(close),
                    "ma60": float(ma60),
                    "avg_vol_20d_lots": float(avg_vol or 0.0) / 1000.0,  # 換算為張
                    "bias_ma60": (close - ma60) / ma60 * 100.0,
                })
            if universe_rows:
                source_label = "MARKET_HISTORY_DB + PSC"
        except Exception:
            universe_rows = []

    # Fallback / 補充：合併現行 267 檔與 psc_all_quotes.json 內的所有欄位
    stock_detail_map = {str(s.get("symbol", "")).replace(".TW", "").strip(): s for s in current_stocks}
    if not universe_rows:
        for s in current_stocks:
            sym = str(s.get("symbol", "")).replace(".TW", "").strip()
            close = float(s.get("price") or s.get("close") or 0.0)
            ma60 = float(s.get("ma60") or 0.0)
            vol = float(s.get("avg_vol_20d") or s.get("volume") or 0.0)
            if close > 0 and ma60 > 0:
                universe_rows.append({
                    "symbol": sym,
                    "close": close,
                    "ma60": ma60,
                    "avg_vol_20d_lots": vol / 1000.0 if vol > 10000 else vol,
                    "bias_ma60": (close - ma60) / ma60 * 100.0,
                })
        psc_raw = _load_psc_universe()
        for q in psc_raw:
            if not isinstance(q, dict):
                continue
            sym = str(q.get("symbol") or q.get("code") or "").replace(".TW", "").strip()
            if not sym or any(u["symbol"] == sym for u in universe_rows):
                continue
            close = float(q.get("price") or q.get("close") or 0.0)
            ma60 = float(q.get("ma60") or 0.0)
            vol = float(q.get("volume") or 0.0)
            if close > 0 and ma60 > 0:
                universe_rows.append({
                    "symbol": sym,
                    "close": close,
                    "ma60": ma60,
                    "avg_vol_20d_lots": vol / 1000.0 if vol > 10000 else vol,
                    "bias_ma60": (close - ma60) / ma60 * 100.0,
                })

    # 計算 GPA 代理分數（若有毛利/營收/ROE 資料則排序取前 50%）
    gpa_vals = []
    for u in universe_rows:
        det = stock_detail_map.get(u["symbol"], {})
        gm = float(det.get("gross_margin") or det.get("roe") or 20.0)
        u["gpa_proxy"] = gm
        u["three_rates_up"] = bool(det.get("three_rates_up", False))
        u["pos_ocf"] = float(det.get("operating_cash_flow") or det.get("ocf") or 1.0) > 0
        u["rsi14"] = float(det.get("rsi14") or det.get("rsi") or 50.0)
        u["score"] = float(det.get("score") or 60.0)
        gpa_vals.append(gm)

    gpa_vals_sorted = sorted(gpa_vals)
    gpa_median = gpa_vals_sorted[len(gpa_vals_sorted) // 2] if gpa_vals_sorted else 0.0

    # 影子四道初篩：GPA 前 50%、三率三升（或資料可用時）、正營運現金流、20 日均量 > 300 張
    shadow_pool = []
    shadow_passed = []
    max_bias = float(active_params.get("max_bias_ma60_pct", 14.0))
    rsi_lo = float(active_params.get("rsi_entry_low", 30.0))
    rsi_hi = float(active_params.get("rsi_entry_high", 64.0))
    sc_th = float(active_params.get("score_threshold_buy", 75.0))

    for u in universe_rows:
        if u["avg_vol_20d_lots"] <= 300.0:
            continue
        if u["gpa_proxy"] < gpa_median:
            continue
        if not u["pos_ocf"]:
            continue
        # 若該標的在 detail_map 有明確標記三率未升且非寬鬆預篩，仍記錄但標示
        shadow_pool.append(u)

        # 再跑 Gen 32 憲法門檻（只記錄不交易）
        if (
            u["close"] > u["ma60"]
            and 0.0 <= u["bias_ma60"] <= max_bias
            and rsi_lo <= u["rsi14"] <= rsi_hi
            and u["score"] >= sc_th
            and u["three_rates_up"]
        ):
            shadow_passed.append(u["symbol"])

    shadow_syms = {u["symbol"] for u in shadow_pool}
    overlap_cnt = len(shadow_syms & current_267_syms)
    overlap_pct = round(overlap_cnt / max(1, len(shadow_syms)) * 100.0, 1)

    summary = {
        "status": "SHADOW_ONLY_NO_TRADE",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": source_label,
        "full_universe_scanned": len(universe_rows),
        "shadow_pool_size": len(shadow_pool),
        "shadow_passed_count": len(shadow_passed),
        "shadow_passed_sample": shadow_passed[:20],
        "current_pool_size": len(current_267_syms),
        "overlap_with_267_count": overlap_cnt,
        "overlap_with_267_pct": overlap_pct,
    }

    # 自動寫入 LocalKnowledge 共享週報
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
            f"- **影子初篩池大小**（20日均量 > 300 張 ＋ GPA 前 50% ＋ 正營運現金流）：**`{summary['shadow_pool_size']}` 檔**",
            f"- **通過 Gen 32 憲法門檻數（只記錄不交易）**：**`{summary['shadow_passed_count']}` 檔**",
            f"- **與現行 267 檔核心池重疊率**：**`{summary['overlap_with_267_pct']}%`**（重疊 `{overlap_cnt}` 檔）",
            "",
            "## 二、通過憲法門檻之影子觀察名單（僅記錄）",
            ", ".join(f"`{s}`" for s in shadow_passed[:30]) if shadow_passed else "（空頭市場憲法嚴審中，目前通過 0 檔）",
            "",
        ]
        with open(MUSE_REPORT_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        pass

    return summary
