# -*- coding: utf-8 -*-
"""
動能崩盤預警燈（Shadow / Display Layer Only）
文獻：Daniel & Moskowitz (JFE, 2016) "Momentum crashes" & Barroso & Santa-Clara (JFE, 2015)
紅線：僅顯示與記錄，絕不觸發交易或更動憲法 / Gen32 / 熔斷 / cash_pct / Gen35 / 既有影子欄位。
"""
import json
import os
from datetime import datetime

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BRIDGE_DIR)
STATE_JSON = os.path.join(BRIDGE_DIR, "crash_light_state.json")
MUSE_DIR = r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\crash_light_20261213"
MUSE_MD = os.path.join(MUSE_DIR, "00_動能崩盤預警燈日報.md")


def _fetch_twse_taiex_metrics():
    """優先抓取證交所官方 MI_5MINS_HIST（避免 Yahoo ^TWII 漏掉 12/22 等交易日）"""
    try:
        import urllib.request
        from datetime import timedelta
        now = datetime.now()
        months = []
        cur = now.replace(day=1)
        for _ in range(4):
            months.append(cur.strftime("%Y%m01"))
            cur = (cur - timedelta(days=1)).replace(day=1)
        months.reverse()
        dedup = {}
        for ym in months:
            url = f"https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST?response=json&date={ym}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            d = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8"))
            for r in d.get("data") or []:
                parts = str(r[0]).strip().split("/")
                if len(parts) == 3:
                    dt = f"{int(parts[0]) + 1911:04d}-{int(parts[1]):02d}-{int(parts[2]):02d}"
                    dedup[dt] = float(str(r[4]).replace(",", ""))
        if len(dedup) >= 2:
            sorted_rows = sorted(dedup.items())
            closes = [v for _, v in sorted_rows]
            c = closes[-1]
            p = closes[-2]
            ma60 = sum(closes[-60:]) / min(60, len(closes))
            return {
                "close": round(c, 2),
                "ma60": round(ma60, 2),
                "below_ma60": c < ma60,
                "bias_ma60_pct": round((c - ma60) / ma60 * 100.0, 2) if ma60 > 0 else 0.0,
                "chg_1d_pct": round((c - p) / p * 100.0, 2) if p > 0 else 0.0,
                "as_of": sorted_rows[-1][0],
            }
    except Exception:
        pass
    return None


def _fetch_index_metrics(symbol):
    try:
        import yfinance as yf
        s = yf.Ticker(symbol).history(period="6mo", interval="1d")["Close"].dropna()
        if len(s) >= 2:
            c = float(s.iloc[-1])
            p = float(s.iloc[-2])
            ma60 = float(s.tail(60).mean()) if len(s) >= 60 else float(s.mean())
            bias_pct = round((c - ma60) / ma60 * 100.0, 2) if ma60 > 0 else 0.0
            chg_1d_pct = round((c - p) / p * 100.0, 2) if p > 0 else 0.0
            return {
                "close": round(c, 2),
                "ma60": round(ma60, 2),
                "below_ma60": c < ma60,
                "bias_ma60_pct": bias_pct,
                "chg_1d_pct": chg_1d_pct,
                "as_of": s.index[-1].strftime("%Y-%m-%d"),
            }
    except Exception:
        pass
    return None


def compute_crash_light(scan_data=None):
    indices = (scan_data or {}).get("indices", {}) if isinstance(scan_data, dict) else {}

    tw_m = _fetch_twse_taiex_metrics() or _fetch_index_metrics("^TWII")
    if tw_m is None:
        tw_node = indices.get("加權指數") or {}
        c = float(tw_node.get("close") or 36814.39)
        m60 = float(tw_node.get("ma60") or 44014.85)
        tw_m = {
            "close": round(c, 2),
            "ma60": round(m60, 2),
            "below_ma60": c < m60,
            "bias_ma60_pct": round((c - m60) / m60 * 100.0, 2) if m60 > 0 else 0.0,
            "chg_1d_pct": round(float(tw_node.get("chg_pct") or -5.31), 2),
        }

    spy_m = _fetch_index_metrics("SPY")
    if spy_m is None:
        spy_m = {"close": 705.36, "ma60": 751.96, "below_ma60": True, "bias_ma60_pct": -6.20, "chg_1d_pct": 0.26}

    us_vix_m = _fetch_index_metrics("^VIX")
    idx_us_vix = (indices.get("US VIX (恐慌)") or {}).get("close")
    if idx_us_vix is not None and float(idx_us_vix) > 0:
        us_vix = float(idx_us_vix)
        us_vix_source = "live_indices (Yahoo ^VIX)"
        us_vix_as_of = datetime.now().strftime("%Y-%m-%d")
    elif us_vix_m:
        us_vix = float(us_vix_m["close"])
        us_vix_source = "yfinance ^VIX"
        us_vix_as_of = us_vix_m.get("as_of")
    else:
        us_vix = 23.42
        us_vix_source = "fallback"
        us_vix_as_of = None
    tw_vix = float((indices.get("台指VIX (波動率)") or indices.get("台指 VIX (波動率)") or {}).get("close") or 28.25)
    effective_vix = round(max(us_vix, tw_vix), 2)

    cond1_below_ma60 = bool(tw_m["below_ma60"] or spy_m["below_ma60"])
    cond2_vix_high = bool(effective_vix > 25.0)
    cond3_rebound = bool(tw_m["chg_1d_pct"] > 2.0 or spy_m["chg_1d_pct"] > 2.0)

    true_cnt = int(cond1_below_ma60) + int(cond2_vix_high) + int(cond3_rebound)
    if true_cnt == 3:
        light = "red"
        verdict = "紅燈：動能崩盤高風險期，衛星訊號降權觀察，不抄底"
    elif true_cnt == 2:
        light = "yellow"
        verdict = "黃燈：動能崩盤警戒（已跌破季線＋高波動，嚴防暴彈誘多）"
    else:
        light = "green"
        verdict = "綠燈：動能結構正常"

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today_str = datetime.now().strftime("%Y-%m-%d")

    payload = {
        "updated_at": now_str,
        "trade_date": today_str,
        "light": light,
        "active_conditions_count": true_cnt,
        "verdict": verdict,
        "conditions": {
            "market_below_ma60": {
                "triggered": cond1_below_ma60,
                "tw_below_ma60": tw_m["below_ma60"],
                "tw_bias_ma60_pct": tw_m["bias_ma60_pct"],
                "tw_as_of": tw_m.get("as_of"),
                "spy_below_ma60": spy_m["below_ma60"],
                "spy_bias_ma60_pct": spy_m["bias_ma60_pct"],
                "spy_as_of": spy_m.get("as_of"),
            },
            "vix_high": {
                "triggered": cond2_vix_high,
                "threshold": 25.0,
                "effective_vix": effective_vix,
                "us_vix": round(us_vix, 2),
                "us_vix_source": us_vix_source,
                "us_vix_as_of": us_vix_as_of,
                "tw_vix": round(tw_vix, 2),
            },
            "sharp_rebound": {
                "triggered": cond3_rebound,
                "threshold_pct": 2.0,
                "tw_chg_1d_pct": tw_m["chg_1d_pct"],
                "spy_chg_1d_pct": spy_m["chg_1d_pct"],
            },
        },
    }

    for rel in ("crash_light.json", os.path.join("q_quant_888", "crash_light.json"), os.path.join("frontend", "public", "crash_light.json")):
        dst = os.path.join(ROOT_DIR, rel)
        if os.path.exists(os.path.dirname(dst)):
            tmp = dst + f".tmp.{os.getpid()}"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp, dst)

    state = {"daily": {}}
    if os.path.exists(STATE_JSON):
        try:
            with open(STATE_JSON, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            pass

    # 回填前一日之隔日表現（驗證預警是否有效）
    prev_dates = sorted(d for d in state.get("daily", {}) if d < today_str)
    if prev_dates:
        last_prev = prev_dates[-1]
        if state["daily"][last_prev].get("next_day_tw_chg_pct") is None:
            state["daily"][last_prev]["next_day_tw_chg_pct"] = tw_m["chg_1d_pct"]
            state["daily"][last_prev]["next_day_spy_chg_pct"] = spy_m["chg_1d_pct"]

    state.setdefault("daily", {})[today_str] = {
        "updated_at": now_str,
        "light": light,
        "true_cnt": true_cnt,
        "tw_bias": tw_m["bias_ma60_pct"],
        "spy_bias": spy_m["bias_ma60_pct"],
        "effective_vix": effective_vix,
        "us_vix": round(us_vix, 2),
        "tw_vix": round(tw_vix, 2),
        "tw_chg_1d": tw_m["chg_1d_pct"],
        "spy_chg_1d": spy_m["chg_1d_pct"],
        "next_day_tw_chg_pct": None,
        "next_day_spy_chg_pct": None,
    }
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    try:
        os.makedirs(MUSE_DIR, exist_ok=True)
        icon = {"red": "🔴 紅燈", "yellow": "🟡 黃燈", "green": "🟢 綠燈"}[light]
        lines = [
            "# 動能崩盤預警燈日報（Shadow / Display Only）",
            "",
            f"- **更新時間**：`{now_str}`",
            "- **文獻依據**：Daniel & Moskowitz (JFE, 2016) & Barroso & Santa-Clara (JFE, 2015)",
            f"- **目前燈號**：**{icon}**（成立 `{true_cnt}/3` 條件）— {verdict}",
            "",
            "## 一、三項條件即時明細",
            f"1. **市場跌破季線 (`< 60MA`)**：`{cond1_below_ma60}`（加權乖離 `{tw_m['bias_ma60_pct']:+.2f}%`、SPY 乖離 `{spy_m['bias_ma60_pct']:+.2f}%`）",
            f"2. **VIX 高檔 (`> 25`)**：`{cond2_vix_high}`（台指 VIX `{tw_vix}`、美股 VIX `{us_vix}`、取高 `{effective_vix}`）",
            f"3. **單日大反彈 (`> +2%`)**：`{cond3_rebound}`（加權 `{tw_m['chg_1d_pct']:+.2f}%`、SPY `{spy_m['chg_1d_pct']:+.2f}%`）",
            "",
            "## 二、每日燈號與隔日市場表現對照",
            "| 日期 | 燈號 | 條件數 | 台/美季線乖離 | VIX (台/美) | 當日漲跌 (台/美) | 隔日表現 (台/美) |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
        for dk in sorted(state["daily"].keys()):
            r = state["daily"][dk]
            ic = {"red": "🔴", "yellow": "🟡", "green": "🟢"}[r["light"]]
            nxt = (
                f"`{r['next_day_tw_chg_pct']:+.2f}% / {r['next_day_spy_chg_pct']:+.2f}%`"
                if r.get("next_day_tw_chg_pct") is not None
                else "待隔日結算"
            )
            lines.append(
                f"| `{dk}` | {ic} `{r['light']}` | `{r['true_cnt']}/3` | "
                f"`{r['tw_bias']:+.2f}% / {r['spy_bias']:+.2f}%` | `{r['tw_vix']} / {r['us_vix']}` | "
                f"`{r['tw_chg_1d']:+.2f}% / {r['spy_chg_1d']:+.2f}%` | {nxt} |"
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
    res = compute_crash_light(sd)
    print(f"Crash Light ({res['updated_at']}): {res['light'].upper()} ({res['active_conditions_count']}/3) | {res['verdict']}")
    print("Conditions:", json.dumps(res["conditions"], ensure_ascii=False))
