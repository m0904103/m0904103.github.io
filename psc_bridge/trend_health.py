# -*- coding: utf-8 -*-
"""
2027 組合趨勢健康度儀表板（Shadow / Display Layer Only）
計算 Gen 32 紅隊 2027 核心組合 16 檔標的之 60MA / 20MA 趨勢健康度，
輸出 trend_health.json、寫入 live_portfolio.json -> trend_health，並同步每日紀錄至 LocalKnowledge。
紅線：僅顯示與記錄，絕不觸發交易或更動憲法 / Gen32 / 熔斷 / cash_pct / Gen35 權重。
"""
import json
import os
from datetime import datetime

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BRIDGE_DIR)
STATE_JSON = os.path.join(BRIDGE_DIR, "trend_health_state.json")
MUSE_DIR = r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\trend_health_20261213"
MUSE_MD = os.path.join(MUSE_DIR, "00_2027組合趨勢健康度日報.md")

PORTFOLIO_16 = [
    {"symbol": "SGOV", "name": "iShares 0-3月美短債", "weight_pct": 29.0, "excluded": False},
    {"symbol": "2330.TW", "name": "台積電", "weight_pct": 10.0, "excluded": False},
    {"symbol": "PGR", "name": "Progressive 前進保險", "weight_pct": 10.0, "excluded": False},
    {"symbol": "2886.TW", "name": "兆豐金", "weight_pct": 10.0, "excluded": False},
    {"symbol": "AVGO", "name": "Broadcom 博通", "weight_pct": 8.0, "excluded": False},
    {"symbol": "LLY", "name": "Eli Lilly 禮來", "weight_pct": 7.0, "excluded": False},
    {"symbol": "GLD", "name": "SPDR 黃金 ETF", "weight_pct": 5.0, "excluded": False},
    {"symbol": "ITA", "name": "iShares 國防航太 ETF", "weight_pct": 5.0, "excluded": False},
    {"symbol": "MU", "name": "Micron 美光科技", "weight_pct": 5.0, "excluded": False},
    {"symbol": "2308.TW", "name": "台達電", "weight_pct": 4.0, "excluded": False},
    {"symbol": "SEI", "name": "Solaris 離網電力", "weight_pct": 4.0, "excluded": False},
    {"symbol": "COPX", "name": "Global X 銅礦 ETF", "weight_pct": 3.0, "excluded": False},
    {"symbol": "JPM", "name": "JPMorgan 摩根大通", "weight_pct": 0.0, "excluded": True},
    {"symbol": "3017.TW", "name": "奇鋐", "weight_pct": 0.0, "excluded": True},
    {"symbol": "CEG", "name": "Constellation 核電", "weight_pct": 0.0, "excluded": True},
    {"symbol": "NVDA", "name": "輝達", "weight_pct": 0.0, "excluded": True},
]


def _fetch_yf_ma(symbol):
    try:
        import yfinance as yf
        hist = yf.Ticker(symbol).history(period="6mo", interval="1d")["Close"].dropna()
        if len(hist) >= 20:
            c = float(hist.iloc[-1])
            ma20 = float(hist.tail(20).mean())
            ma60 = float(hist.tail(60).mean()) if len(hist) >= 60 else float(hist.mean())
            return c, ma20, ma60
    except Exception:
        pass
    return None, None, None


def compute_trend_health(scan_data=None):
    scan_map = {}
    if isinstance(scan_data, dict):
        for s in scan_data.get("stocks", []):
            sym = str(s.get("symbol", "")).strip()
            if sym:
                scan_map[sym] = s

    market_regime = (scan_data or {}).get("market_regime", {}) if isinstance(scan_data, dict) else {}
    regime_code = market_regime.get("code", "BEAR_LIQUIDITY_CRISIS")
    taiex_above_ma60 = bool(market_regime.get("taiex_above_ma60", False))
    foreign_oi = float(market_regime.get("foreign_oi", -96653))
    breaker_active = (regime_code == "BEAR_LIQUIDITY_CRISIS") or (not taiex_above_ma60) or (foreign_oi <= -70000)

    items = []
    above_16 = 0
    above_active_12 = 0
    weighted_sum = 0.0
    total_active_weight = 0.0
    excluded_above = 0

    for cfg in PORTFOLIO_16:
        sym = cfg["symbol"]
        w = float(cfg["weight_pct"])
        excl = bool(cfg["excluded"])

        if sym in scan_map:
            s = scan_map[sym]
            c = float(s.get("price") or s.get("close") or 0.0)
            ma60 = float(s.get("ma60") or 0.0)
            ma20 = float(s.get("ma20") or ma60 or 0.0)
        else:
            c, ma20, ma60 = _fetch_yf_ma(sym)

        c = round(float(c or 0.0), 2)
        ma20 = round(float(ma20 or 0.0), 2)
        ma60 = round(float(ma60 or 0.0), 2)
        above_ma60 = (round(c, 2) > round(ma60, 2) > 0)
        bias_pct = round((c - ma60) / ma60 * 100.0, 2) if ma60 > 0 and c > 0 else 0.0
        ma20_above_ma60 = (ma20 > ma60 > 0)

        if above_ma60:
            above_16 += 1
            if excl:
                excluded_above += 1
            else:
                above_active_12 += 1
                weighted_sum += w

        if not excl:
            total_active_weight += w

        items.append({
            "symbol": sym,
            "name": cfg["name"],
            "weight_pct": w,
            "excluded": excl,
            "close": c,
            "ma20": ma20,
            "ma60": ma60,
            "above_ma60": above_ma60,
            "status_label": "站上季線" if above_ma60 else "跌破季線",
            "bias_ma60_pct": bias_pct,
            "ma20_above_ma60": ma20_above_ma60,
        })

    weighted_health_pct = round(weighted_sum / max(1.0, total_active_weight) * 100.0, 1)
    breadth_16_pct = round(above_16 / 16.0 * 100.0, 1)

    # 風險袖健康度（排除 SGOV 29%，分母 71%）
    risky_items = [x for x in items if x["symbol"] != "SGOV" and not x["excluded"]]
    risky_total_w = sum(x["weight_pct"] for x in risky_items)
    risky_above_w = sum(x["weight_pct"] for x in risky_items if x["above_ma60"])
    risk_sleeve_health_pct = round(risky_above_w / max(1.0, risky_total_w) * 100.0, 2)

    # 因子分組健康度
    factor_defs = [
        ("ai_chain", "AI 鏈", {"2330.TW", "AVGO", "MU", "2308.TW"}),
        ("financials", "金融保險", {"PGR", "2886.TW"}),
        ("commodities", "商品避險", {"GLD", "COPX"}),
        ("defensive_infra", "防禦/基建", {"LLY", "ITA", "SEI"}),
    ]
    factor_health = {}
    for f_key, f_label, f_syms in factor_defs:
        sub = [x for x in risky_items if x["symbol"] in f_syms]
        fw = sum(x["weight_pct"] for x in sub)
        fa = sum(x["weight_pct"] for x in sub if x["above_ma60"])
        factor_health[f_key] = {
            "label": f_label,
            "weight_pct": round(fw, 1),
            "above_weight_pct": round(fa, 1),
            "health_pct": round(fa / max(1.0, fw) * 100.0, 1),
        }

    if weighted_health_pct < 30.0:
        verdict = "趨勢未修復，衛星不進場"
        tone = "red"
    elif weighted_health_pct <= 50.0:
        verdict = "修復中，觀察"
        tone = "amber"
    else:
        if not breaker_active:
            verdict = "衛星進場窗口開啟（仍須個股站上季線加 Gen32 通過）"
            tone = "emerald"
        else:
            verdict = "加權健康度 > 50%，但買進風險閘門尚未解除，仍須觀望"
            tone = "amber"

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today_str = datetime.now().strftime("%Y-%m-%d")

    # 讀取歷史狀態計算 3 日平滑風險袖健康度與遲滯開關窗 (>52.5% 開 / <47.5% 關)
    state = {"daily": {}, "risk_sleeve_window_open": False}
    if os.path.exists(STATE_JSON):
        try:
            with open(STATE_JSON, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            pass
    daily_map = state.setdefault("daily", {})
    prev_days = [daily_map[d].get("risk_sleeve_health_pct") for d in sorted(daily_map.keys()) if d != today_str and daily_map[d].get("risk_sleeve_health_pct") is not None]
    recent_3 = (prev_days[-2:] + [risk_sleeve_health_pct])[-3:]
    risk_sleeve_smoothed_pct = round(sum(recent_3) / len(recent_3), 2)
    prev_win_open = bool(state.get("risk_sleeve_window_open", False))
    if not prev_win_open and risk_sleeve_smoothed_pct > 52.5:
        risk_sleeve_window_open = True
    elif prev_win_open and risk_sleeve_smoothed_pct < 47.5:
        risk_sleeve_window_open = False
    else:
        risk_sleeve_window_open = prev_win_open
    state["risk_sleeve_window_open"] = risk_sleeve_window_open

    payload = {
        "updated_at": now_str,
        "trade_date": today_str,
        "total_tickers": 16,
        "active_tickers": 12,
        "excluded_tickers": 4,
        "above_ma60_count": above_16,
        "active_above_ma60_count": above_active_12,
        "excluded_above_ma60_count": excluded_above,
        "breadth_16_pct": breadth_16_pct,
        "weighted_health_pct": weighted_health_pct,
        "risk_sleeve_health_pct": risk_sleeve_health_pct,
        "risk_sleeve_smoothed_pct": risk_sleeve_smoothed_pct,
        "risk_sleeve_window_open": risk_sleeve_window_open,
        "factor_health": factor_health,
        "breaker_active": breaker_active,
        "verdict": verdict,
        "tone": tone,
        "above_ma60_symbols": [x["symbol"] for x in items if x["above_ma60"]],
        "tickers": items,
    }

    # 寫入獨立 trend_health.json 至各發布目錄
    for rel in ("trend_health.json", os.path.join("q_quant_888", "trend_health.json"), os.path.join("frontend", "public", "trend_health.json")):
        dst = os.path.join(ROOT_DIR, rel)
        if os.path.exists(os.path.dirname(dst)):
            tmp = dst + f".tmp.{os.getpid()}"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp, dst)

    # 更新每日歷史與 LocalKnowledge 日報
    state.setdefault("daily", {})[today_str] = {
        "updated_at": now_str,
        "above_ma60_count": above_16,
        "weighted_health_pct": weighted_health_pct,
        "risk_sleeve_health_pct": risk_sleeve_health_pct,
        "risk_sleeve_smoothed_pct": risk_sleeve_smoothed_pct,
        "risk_sleeve_window_open": risk_sleeve_window_open,
        "verdict": verdict,
        "above_ma60_symbols": payload["above_ma60_symbols"],
    }
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    try:
        os.makedirs(MUSE_DIR, exist_ok=True)
        lines = [
            "# 2027 核心推薦組合趨勢健康度日報（Shadow / Display Only）",
            "",
            f"- **更新時間**：`{now_str}`",
            f"- **站上季線檔數**：**`{above_16} / 16`**（目標權重組 `{above_active_12} / 12`、剔除組 `{excluded_above} / 4`）",
            f"- **加權健康度（依目標權重加權）**：**`{weighted_health_pct}%`**",
            f"- **判讀狀態**：**{verdict}**（買進風險閘門鎖定中：`{breaker_active}`）",
            "",
            "## 一、每日健康度變化紀錄",
            "| 日期 | 站上季線 | 加權健康度 | 判讀狀態 | 站上季線名單 |",
            "| :--- | :---: | :---: | :--- | :--- |",
        ]
        for dk in sorted(state["daily"].keys()):
            r = state["daily"][dk]
            syms = ", ".join(r.get("above_ma60_symbols", [])) or "無"
            lines.append(f"| `{dk}` | `{r['above_ma60_count']}/16` | `{r['weighted_health_pct']}%` | {r['verdict']} | {syms} |")

        lines.extend([
            "",
            "## 二、16 檔標的趨勢明細",
            "| 代號 | 名稱 | 目標權重 | 現價 | 20MA | 60MA | 季線狀態 | 季線乖離% | 20MA > 60MA |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for it in items:
            tag = "（剔除）" if it["excluded"] else f"{it['weight_pct']:.0f}%"
            st_icon = "🟢 站上" if it["above_ma60"] else "🔴 跌破"
            ma_icon = "✅" if it["ma20_above_ma60"] else "❌"
            lines.append(
                f"| `{it['symbol']}` | {it['name']} | {tag} | `{it['close']}` | `{it['ma20']}` | `{it['ma60']}` | {st_icon} | `{it['bias_ma60_pct']:+.2f}%` | {ma_icon} |"
            )

        with open(MUSE_MD, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        pass

    return payload


if __name__ == "__main__":
    scan_path = os.path.join(ROOT_DIR, "q_quant_888", "live_portfolio.json")
    sd = {}
    if os.path.exists(scan_path):
        with open(scan_path, "r", encoding="utf-8") as f:
            sd = json.load(f)
    res = compute_trend_health(sd)
    print(f"Trend Health ({res['updated_at']}): {res['above_ma60_count']}/16 | Weighted: {res['weighted_health_pct']}% | {res['verdict']}")
    print("Above MA60:", res["above_ma60_symbols"])
