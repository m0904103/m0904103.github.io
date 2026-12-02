"""
Gen 35 Signal Engine (Zero-Dependency Pure Python Stdlib)
=========================================================
1. Module 1 (80% Core): Gen 35 DM2 Monthly Dual Momentum (QQQ / SPY / GLD / SGOV)
   - 21Y CAGR +12.12%, OOS +15.09%, MDD -21.01%, DSR 98.0%, 2.73 rebalances/yr
   - Ref: Antonacci (2014), Moskowitz-Ooi-Pedersen (2012, JFE), Report #18
2. Module 2 (20% Satellite): TW Monthly 1-15th M3 PEAD / ABR Surprise Radar
   - 20Y PF 3.042, OOS PF 3.815, EV +9.93%, 60d Drift +15.7%
   - Ref: Chan, Jegadeesh & Lakonishok (1996, JF), Report #19

Outputs:
  - q_quant_888/gen35_signals.json
  - frontend/public/gen35_signals.json
"""

import calendar
import datetime
import json
import math
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_JSON = ROOT / "q_quant_888" / "scan_results.json"
HIST_DIR = ROOT / "q_quant_888" / "history"
OUT_PATHS = [
    ROOT / "q_quant_888" / "gen35_signals.json",
    ROOT / "frontend" / "public" / "gen35_signals.json",
]

DM_ASSETS = [
    ("QQQ", "納斯達克100 (科技成長)"),
    ("SPY", "標普500 (美國大盤)"),
    ("GLD", "黃金ETF (通膨避險)"),
    ("SGOV", "0-3月美債 (現金避風港)"),
]


def fetch_yahoo_daily(symbol: str):
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?range=2y&interval=1d&includeAdjustedClose=true"
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    result = data["chart"]["result"][0]
    timestamps = result["timestamp"]
    quote = result["indicators"]["quote"][0]
    closes = quote["close"]
    adj_list = (
        result["indicators"].get("adjclose", [{}])[0].get("adjclose")
        if result["indicators"].get("adjclose")
        else None
    )

    series = []
    for i, ts in enumerate(timestamps):
        c = adj_list[i] if (adj_list and adj_list[i] is not None) else closes[i]
        raw_c = closes[i]
        if c is None or raw_c is None:
            continue
        dt = datetime.datetime.fromtimestamp(
            ts, tz=datetime.timezone.utc
        ).strftime("%Y-%m-%d")
        series.append((dt, float(c), float(raw_c)))
    return series


def get_month_end_return(series):
    """Exact calendar month-end 12M return matching run_gen35_dual_momentum.py (me_p.pct_change(12))."""
    by_ym = {}
    for dt, adj, raw in series:
        ym = dt[:7]  # YYYY-MM
        by_ym[ym] = (dt, adj, raw)
    yms = sorted(by_ym.keys())
    # If the latest month is still in progress (day < 28), use the previous completed month-end as official anchor
    last_ym = yms[-1]
    last_dt = by_ym[last_ym][0]
    anchor_idx = len(yms) - 1
    if int(last_dt[8:10]) < 28 and len(yms) >= 14:
        anchor_idx = len(yms) - 2
    anchor_ym = yms[anchor_idx]
    prev12_ym = yms[anchor_idx - 12] if anchor_idx >= 12 else yms[0]
    ret_me_12m = (by_ym[anchor_ym][1] / by_ym[prev12_ym][1] - 1.0) * 100.0
    return by_ym[anchor_ym][0], round(ret_me_12m, 2)


def compute_dm2_module(now_tw: datetime.datetime):
    metrics = {}
    errors = []

    for sym, label in DM_ASSETS:
        try:
            series = fetch_yahoo_daily(sym)
            if len(series) < 253:
                raise ValueError(f"insufficient bars ({len(series)})")
            last_dt, last_adj, last_raw = series[-1]
            prev_dt, prev_adj, _ = series[-2]
            # Live rolling 12-month (~252 trading days)
            base_dt, base_adj, _ = series[-253]
            ret_12m_live = (last_adj / base_adj - 1.0) * 100.0
            me_date, ret_12m_me = get_month_end_return(series)
            ret_1m = (last_adj / series[-22][1] - 1.0) * 100.0
            chg_1d = (last_adj / prev_adj - 1.0) * 100.0

            # 21-day annualized realized volatility (for DM4 reference)
            sq_rets = []
            for k in range(len(series) - 21, len(series)):
                r = series[k][1] / series[k - 1][1] - 1.0
                sq_rets.append(r * r)
            rv21 = math.sqrt(252.0 * (sum(sq_rets) / len(sq_rets))) * 100.0

            metrics[sym] = {
                "symbol": sym,
                "name": label,
                "price": round(last_raw, 2),
                "as_of": last_dt,
                "month_end_date": me_date,
                "chg_1d_pct": round(chg_1d, 2),
                "ret_1m_pct": round(ret_1m, 2),
                "ret_12m_pct": round(ret_12m_me, 2),
                "ret_12m_live_pct": round(ret_12m_live, 2),
                "rv21_pct": round(rv21, 2),
            }
        except Exception as e:
            errors.append(f"{sym}: {e}")

    if "SGOV" not in metrics or any(s not in metrics for s in ["QQQ", "SPY", "GLD"]):
        return {
            "status": "ERROR",
            "errors": errors,
            "assets": list(metrics.values()),
        }

    rf_12m = metrics["SGOV"]["ret_12m_pct"]
    risky = [metrics["QQQ"], metrics["SPY"], metrics["GLD"]]
    risky_sorted = sorted(risky, key=lambda x: x["ret_12m_pct"], reverse=True)

    # DM2: Top-2 Equal Weight with Absolute Momentum Hurdle vs SGOV
    dm2_weights = {"QQQ": 0.0, "SPY": 0.0, "GLD": 0.0, "SGOV": 0.0}
    dm4_weights = {"QQQ": 0.0, "SPY": 0.0, "GLD": 0.0, "SGOV": 0.0}

    for rank_idx, item in enumerate(risky_sorted, start=1):
        sym = item["symbol"]
        pass_abs = item["ret_12m_pct"] > rf_12m
        item["rank"] = rank_idx
        item["pass_abs_hurdle"] = pass_abs
        item["spread_vs_sgov_pct"] = round(item["ret_12m_pct"] - rf_12m, 2)

        if rank_idx <= 2:
            if pass_abs:
                dm2_weights[sym] += 50.0
                # DM4 A2 volatility scaling (target 16%, clamp 30%-100%)
                rv_dec = item["rv21_pct"] / 100.0
                scale = max(0.30, min(1.00, 0.16 / rv_dec)) if rv_dec > 0 else 1.0
                dm4_weights[sym] += round(50.0 * scale, 1)
                dm4_weights["SGOV"] += round(50.0 * (1.0 - scale), 1)
            else:
                dm2_weights["SGOV"] += 50.0
                dm4_weights["SGOV"] += 50.0

    # Round cleanly
    dm2_weights = {k: round(v, 1) for k, v in dm2_weights.items()}
    dm4_weights = {k: round(v, 1) for k, v in dm4_weights.items()}

    # Build one-line executive directive
    active_risky = [
        f"{k} {int(v)}%" for k, v in dm2_weights.items() if k != "SGOV" and v > 0
    ]
    sgov_w = dm2_weights["SGOV"]
    if sgov_w >= 99.9:
        regime = "DEFENSIVE_CASH"
        headline = "🛡️ 全面避險：100% 泊入 SGOV 領息（三大資產 12M 動能全數落後美債）"
    elif sgov_w > 0:
        regime = "HALF_OFFENSE"
        headline = f"⚖️ 半倉進攻：{ ' ＋ '.join(active_risky) } ＋ SGOV {int(sgov_w)}%"
    else:
        regime = "FULL_OFFENSE"
        headline = f"🚀 全力進攻：{ ' ＋ '.join(active_risky) }（雙動能全數過關）"

    # Rebalance calendar check (last 2 days of month or 1st day of month)
    last_day = calendar.monthrange(now_tw.year, now_tw.month)[1]
    days_to_month_end = last_day - now_tw.day
    is_rebalance_window = (days_to_month_end <= 2) or (now_tw.day <= 2)

    sgov_item = dict(metrics["SGOV"])
    sgov_item["rank"] = None
    sgov_item["pass_abs_hurdle"] = True
    sgov_item["spread_vs_sgov_pct"] = 0.0

    return {
        "status": "OK",
        "regime": regime,
        "headline": headline,
        "as_of": metrics["SPY"]["as_of"],
        "month_end_date": metrics["SPY"]["month_end_date"],
        "sgov_hurdle_12m_pct": round(rf_12m, 2),
        "is_rebalance_window": is_rebalance_window,
        "days_to_month_end": days_to_month_end,
        "dm2_weights_pct": dm2_weights,
        "dm4_weights_pct": dm4_weights,
        "ranked_assets": risky_sorted + [sgov_item],
        "backtest_badge": {
            "cagr_21y": "+12.12%",
            "oos_10y": "+15.09%",
            "mdd_21y": "-21.01%",
            "dsr": "98.0%",
            "rebalances_per_yr": 2.73,
        },
    }


def compute_m3_pead_module(now_tw: datetime.datetime):
    day_of_month = now_tw.day
    is_window_active = day_of_month <= 15

    # Map metadata from scan_results.json
    meta_map = {}
    if SCAN_JSON.exists():
        with open(SCAN_JSON, "r", encoding="utf-8") as f:
            scan = json.load(f)
        for s in scan.get("stocks", []):
            if s.get("market") == "tw":
                meta_map[s["symbol"]] = {
                    "name": s.get("name", s["symbol"]),
                    "sector": s.get("sector", ""),
                    "score": s.get("score"),
                    "live_close": s.get("close"),
                }

    hits = []
    watchlist = []
    scanned_count = 0

    if HIST_DIR.exists():
        for fp in sorted(HIST_DIR.glob("*.TW*.json")):
            sym = fp.stem  # e.g. 2355.TW
            if sym.startswith("00"):  # Exclude ETFs from M3 single-stock PEAD
                continue
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    bars = json.load(f)
                if not isinstance(bars, list) or len(bars) < 26:
                    continue
                # During TW intraday (< 13:35), exclude partial today bar so volume ratio is full-day accurate
                today_str = now_tw.strftime("%Y-%m-%d")
                is_intraday = (now_tw.hour < 13) or (now_tw.hour == 13 and now_tw.minute < 35)
                if is_intraday and bars[-1].get("time") == today_str:
                    bars = bars[:-1]
                if len(bars) < 25:
                    continue
                scanned_count += 1
                last = bars[-1]
                close = float(last["close"])
                low = float(last["low"])
                vol = float(last["volume"])
                ma60 = last.get("ma60")
                if ma60 is None or close <= 0:
                    continue
                ma60 = float(ma60)

                closes_20 = [float(b["close"]) for b in bars[-20:]]
                ma20 = sum(closes_20) / len(closes_20)
                vols_20 = [float(b["volume"]) for b in bars[-20:]]
                vol20_avg = sum(vols_20) / len(vols_20)
                if vol20_avg <= 300_000:  # > 300 lots liquidity filter
                    continue

                high20_prev = max(float(b["high"]) for b in bars[-21:-1])
                close_3ago = float(bars[-4]["close"])
                ret3_pct = (close / close_3ago - 1.0) * 100.0
                vol_ratio = vol / vol20_avg if vol20_avg > 0 else 0.0
                above_ma60 = close > ma60
                ma20_gt_ma60 = ma20 > ma60
                breakout_high20 = close > high20_prev

                meta = meta_map.get(sym, {})
                row = {
                    "symbol": sym,
                    "code": sym.replace(".TWO", "").replace(".TW", ""),
                    "name": meta.get("name", sym),
                    "sector": meta.get("sector", ""),
                    "date": last["time"],
                    "close": round(close, 2),
                    "ma20": round(ma20, 2),
                    "ma60": round(ma60, 2),
                    "high20_prev": round(high20_prev, 2),
                    "ret3_pct": round(ret3_pct, 2),
                    "vol_ratio": round(vol_ratio, 2),
                    "vol_lots": int(round(vol / 1000.0)),
                    "stop_half_entry_low": round(low, 2),
                    "stop_half_ma60": round(ma60, 2),
                    "breakout_high20": breakout_high20,
                    "score": meta.get("score"),
                }

                # Exact M3 formula: Day 1-15 + Close>MA60 + MA20>MA60 + Close>High20 + Ret3>=5% + Vol>=1.8x
                strict_tech = (
                    above_ma60
                    and ma20_gt_ma60
                    and breakout_high20
                    and (ret3_pct >= 5.0)
                    and (vol_ratio >= 1.8)
                )
                if strict_tech:
                    row["trigger_status"] = "M3_ACTIVE" if is_window_active else "OFF_WINDOW_ABR"
                    hits.append(row)
                elif above_ma60 and ma20_gt_ma60 and (ret3_pct >= 3.0 or (breakout_high20 and vol_ratio >= 1.3)):
                    row["trigger_status"] = "NEAR_TRIGGER"
                    watchlist.append(row)
            except Exception:
                continue

    hits.sort(key=lambda x: (x["ret3_pct"] * min(x["vol_ratio"], 5.0)), reverse=True)
    watchlist.sort(key=lambda x: (x["ret3_pct"], x["vol_ratio"]), reverse=True)

    return {
        "status": "OK",
        "day_of_month": day_of_month,
        "is_window_active": is_window_active,
        "window_label": (
            f"🟢 黃金出擊窗開啟（每月 1–15 號營收／財報公布期，今日 {now_tw.month}/{day_of_month}）"
            if is_window_active
            else f"⏸️ 非營收公布窗（每月 16–31 號休兵待機，下次開啟為下月 1 日）"
        ),
        "scanned_stocks": scanned_count,
        "strict_hits": hits[:10],
        "near_watchlist": watchlist[:6],
        "backtest_badge": {
            "pf_20y": "3.042",
            "pf_oos": "3.815",
            "ev_20y": "+9.93%",
            "drift_60d": "+15.7%",
        },
    }


def main():
    tz_tw = datetime.timezone(datetime.timedelta(hours=8))
    now_tw = datetime.datetime.now(tz_tw)

    dm2 = compute_dm2_module(now_tw)
    m3 = compute_m3_pead_module(now_tw)

    payload = {
        "version": "Gen35",
        "updated_at": now_tw.strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "dm2_core": dm2,
        "m3_pead_satellite": m3,
    }

    for out_path in OUT_PATHS:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"Wrote: {out_path}")

    print("\n=== Gen 35 DM2 Summary ===")
    print("Headline:", dm2.get("headline"))
    print("Weights:", dm2.get("dm2_weights_pct"))
    for a in dm2.get("ranked_assets", []):
        print(
            f"  {a['symbol']:4s} | ${a['price']:6.2f} | 12M: {a['ret_12m_pct']:+6.2f}% | RV21: {a['rv21_pct']:5.2f}% | Pass: {a['pass_abs_hurdle']}"
        )

    print("\n=== Gen 35 M3 PEAD Summary ===")
    print("Window:", m3.get("window_label"))
    print(f"Scanned: {m3['scanned_stocks']} | Strict Hits: {len(m3['strict_hits'])} | Near Watchlist: {len(m3['near_watchlist'])}")
    for h in m3["strict_hits"][:5]:
        print(
            f"  [HIT] {h['code']} {h['name']} | Close: {h['close']} | 3D: {h['ret3_pct']:+.2f}% | Vol: {h['vol_ratio']:.2f}x | Low/MA60: {h['stop_half_entry_low']}/{h['stop_half_ma60']}"
        )
    for w in m3["near_watchlist"][:5]:
        print(
            f"  [NEAR] {w['code']} {w['name']} | Close: {w['close']} | 3D: {w['ret3_pct']:+.2f}% | Vol: {w['vol_ratio']:.2f}x"
        )


if __name__ == "__main__":
    main()
