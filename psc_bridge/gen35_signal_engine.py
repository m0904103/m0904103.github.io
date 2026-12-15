"""
Gen 35 / Gen 36 Grandmaster Signal Engine (Zero-Dependency Pure Python Stdlib)
==============================================================================
1. Module 1 (80% Core): Gen 35 DM2 / DM4 Monthly Dual Momentum (QQQ / SPY / GLD / SGOV)
   - 21Y CAGR +12.12%, OOS +15.09%, MDD -21.01%, DSR 98.0%, 2.73 rebalances/yr
   - Ref: Antonacci (2014), Moskowitz-Ooi-Pedersen (2012, JFE), Report #18
2. Module 2 (20% Satellite): TW Monthly 1-15th M3 PEAD / ABR Surprise Radar + Meta-Labeling
   - 20Y PF 3.042, OOS PF 3.815 -> Meta-Labeling Top 30% OOS PF 4.545 (WR 45.2%, t=5.31)
   - Includes 1/4 Kelly sizing (5.7%-7.1%) & Prof. Yen Dual-Track TP1 reference
   - Ref: Chan et al. (1996, JF), López de Prado (2018), Harvey-Liu-Zhu (2016), Reports #19/#25/#26
3. Module 3 (Black Swan Radar): Cross-Sectional Hill Power-Law Tail Risk (lambda_t)
   - Top 20% tail risk -> next 60d TAIEX -0.87% vs +3.76% (Welch t=-3.69, p=0.0004)
   - Ref: Kelly & Jiang (2014, RFS), Report #26
4. Module 4 (Options & Vol Climate): Variance Risk Premium (VRP = VIX^2 - RV21^2)
   - High VRP -> next 3M SPY +4.56% vs +1.27% (t=2.58, p=0.0108); bans Protective Put (-8.82%/yr drag)
   - Ref: Bollerslev, Tauchen & Zhou (2009, RFS), Israelov (2017), Report #27
5. Module 5 (5% Short-Term Guardrails):
   - ETF Rebalance Friday Lock (Mar/Jun/Sep/Dec 3rd Friday; Petajisto 2011, Report #27)
   - 07:00 US Leaders (>=+3%) -> 13:15 TW Supply Chain Lead-Lag Radar (Cohen & Frazzini 2008, Report #25)
   - Barber & Odean (2008) 4x Volume Attention Trap Filter (Report #26)

Outputs (100% backward-compatible with q_quant_888 frontend):
  - q_quant_888/gen35_signals.json
  - frontend/public/gen35_signals.json
"""

import calendar
import datetime
import json
import math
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

US_LEADERS_MAP = [
    ("NVDA", "輝達 (AI 伺服器/散熱)", ["3017 奇鋐", "2383 台光電", "2330 台積電"]),
    ("TSM", "台積電 ADR (晶圓代工)", ["2330 台積電", "3037 欣興"]),
    ("AVGO", "博通 (ASIC/高速網通)", ["2383 台光電", "3037 欣興"]),
    ("MU", "美光 (HBM/記憶體)", ["2408 南亞科"]),
    ("AAPL", "蘋果 (消費電子/PCB)", ["2330 台積電", "3037 欣興"]),
]


def fetch_yahoo_daily(symbol: str, range_str: str = "2y"):
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?range={range_str}&interval=1d&includeAdjustedClose=true"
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
    """Exact calendar month-end 12M return matching run_gen35_dual_momentum.py."""
    me_date, rets = get_month_end_returns_multi(series, horizons=(12,))
    return me_date, rets[12]


def get_month_end_returns_multi(series, horizons=(6, 9, 12)):
    """Calendar month-end returns for multiple lookback horizons (months)."""
    by_ym = {}
    for dt, adj, raw in series:
        ym = dt[:7]
        by_ym[ym] = (dt, adj, raw)
    yms = sorted(by_ym.keys())
    last_ym = yms[-1]
    last_dt = by_ym[last_ym][0]
    anchor_idx = len(yms) - 1
    if int(last_dt[8:10]) < 28 and len(yms) >= 14:
        anchor_idx = len(yms) - 2
    anchor_ym = yms[anchor_idx]
    out = {}
    for h in horizons:
        prev_ym = yms[anchor_idx - h] if anchor_idx >= h else yms[0]
        ret_h = (by_ym[anchor_ym][1] / by_ym[prev_ym][1] - 1.0) * 100.0
        out[h] = round(ret_h, 2)
    return by_ym[anchor_ym][0], out


# ==============================================================================
# MODULE 1: Gen 35 DM2 / DM4 Dual Momentum Core
# ==============================================================================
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
            base_dt, base_adj, _ = series[-253]
            ret_12m_live = (last_adj / base_adj - 1.0) * 100.0
            me_date, rets_multi = get_month_end_returns_multi(series, horizons=(6, 9, 12))
            ret_12m_me = rets_multi[12]
            ret_1m = (last_adj / series[-22][1] - 1.0) * 100.0
            chg_1d = (last_adj / prev_adj - 1.0) * 100.0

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
                "ret_6m_pct": rets_multi[6],
                "ret_9m_pct": rets_multi[9],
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
                rv_dec = item["rv21_pct"] / 100.0
                scale = max(0.30, min(1.00, 0.16 / rv_dec)) if rv_dec > 0 else 1.0
                dm4_weights[sym] += round(50.0 * scale, 1)
                dm4_weights["SGOV"] += round(50.0 * (1.0 - scale), 1)
            else:
                dm2_weights["SGOV"] += 50.0
                dm4_weights["SGOV"] += 50.0

    dm2_weights = {k: round(v, 1) for k, v in dm2_weights.items()}
    dm4_weights = {k: round(v, 1) for k, v in dm4_weights.items()}

    active_risky = [
        f"{k} {int(v)}%" for k, v in dm2_weights.items() if k != "SGOV" and v > 0
    ]
    sgov_w = dm2_weights["SGOV"]
    if sgov_w >= 99.9:
        regime = "DEFENSIVE_CASH"
        headline = "🛡️ 全面避險：100% 泊入 SGOV 領息（三大資產 12M 動能全數落後美債）"
    elif sgov_w > 0:
        regime = "HALF_OFFENSE"
        headline = f"⚖️ 半倉進攻：{' ＋ '.join(active_risky)} ＋ SGOV {int(sgov_w)}%"
    else:
        regime = "FULL_OFFENSE"
        headline = f"🚀 全力進攻：{' ＋ '.join(active_risky)}（雙動能全數過關）"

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


# ==============================================================================
# MODULE 2: M3 PEAD Satellite + Meta-Labeling Quality Score + 1/4 Kelly
# ==============================================================================
def compute_meta_score(close, ma20, ma60, high_250, ret3_pct, vol_ratio, rv20_pct):
    """
    Lightweight Meta-Labeling quality scorer aligned with Report #26 (López de Prado 2018):
    Rewards:
      - Proximity to 52w high (George & Hwang 2004, Report #23)
      - Clean trend alignment (Close > MA20 > MA60) without extreme overextension
      - Healthy volume confirmation (1.8x ~ 3.8x; penalizes >=5x blow-off traps)
      - Controlled 20-day volatility (avoids lottery/overheated spikes)
    Returns (score 0..100, tier, kelly_quarter_pct).
    """
    score = 50.0
    # 1. Near 52-week high (+20 max)
    if high_250 > 0:
        dist_52w = close / high_250
        if dist_52w >= 0.95:
            score += 20.0
        elif dist_52w >= 0.88:
            score += 12.0
        elif dist_52w < 0.75:
            score -= 10.0

    # 2. Controlled distance above MA60 (+15 if 3%..25%, penalize >40% parabolic)
    ext_ma60 = (close / ma60 - 1.0) * 100.0 if ma60 > 0 else 0.0
    if 3.0 <= ext_ma60 <= 25.0:
        score += 15.0
    elif ext_ma60 > 40.0:
        score -= 12.0

    # 3. Volume sweet spot (1.8x..3.8x healthy institutional accumulation; >=4.5x blow-off risk)
    if 1.8 <= vol_ratio <= 3.8:
        score += 10.0
    elif vol_ratio >= 4.5:
        score -= 8.0

    # 4. Controlled realized vol (<45% annualized)
    if rv20_pct <= 40.0:
        score += 8.0
    elif rv20_pct >= 65.0:
        score -= 12.0

    # 5. Clean momentum burst (5%..18% 3d)
    if 5.0 <= ret3_pct <= 18.0:
        score += 7.0
    elif ret3_pct > 25.0:
        score -= 8.0

    score = max(0.0, min(100.0, round(score, 1)))
    if score >= 75.0:
        return score, "TOP_30_ALPHA", 7.0
    elif score >= 60.0:
        return score, "TOP_50_PASS", 5.7
    else:
        return score, "BOTTOM_50_FILTER", 0.0


def compute_m3_pead_and_tail_risk(now_tw: datetime.datetime):
    day_of_month = now_tw.day
    is_window_active = day_of_month <= 15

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
    attention_traps = []
    scanned_count = 0

    # Collect cross-sectional daily returns for Kelly & Jiang (2014) tail risk lambda_t
    cross_returns_by_date = {}

    if HIST_DIR.exists():
        today_str = now_tw.strftime("%Y-%m-%d")
        is_intraday = (now_tw.hour < 13) or (now_tw.hour == 13 and now_tw.minute < 35)

        for fp in sorted(HIST_DIR.glob("*.TW*.json")):
            sym = fp.stem
            if sym.startswith("00"):
                continue
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    bars = json.load(f)
                if not isinstance(bars, list) or len(bars) < 26:
                    continue
                if is_intraday and bars[-1].get("time") == today_str:
                    bars = bars[:-1]
                if len(bars) < 25:
                    continue

                # Feed last 65 daily returns into cross-sectional tail-risk pool
                start_k = max(1, len(bars) - 65)
                for k in range(start_k, len(bars)):
                    c_prev = float(bars[k - 1]["close"])
                    c_curr = float(bars[k]["close"])
                    if c_prev > 0 and c_curr > 0:
                        r_d = c_curr / c_prev - 1.0
                        if -0.11 <= r_d <= 0.11:  # clean TW limit-down/up bounds
                            dt_k = bars[k]["time"]
                            cross_returns_by_date.setdefault(dt_k, []).append(r_d)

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
                if vol20_avg <= 300_000:
                    continue

                high20_prev = max(float(b["high"]) for b in bars[-21:-1])
                high_250 = max(float(b["high"]) for b in bars[-min(len(bars), 250):])
                close_1ago = float(bars[-2]["close"])
                close_3ago = float(bars[-4]["close"])
                ret1_pct = (close / close_1ago - 1.0) * 100.0 if close_1ago > 0 else 0.0
                ret3_pct = (close / close_3ago - 1.0) * 100.0 if close_3ago > 0 else 0.0
                vol_ratio = vol / vol20_avg if vol20_avg > 0 else 0.0

                # 20-day realized annualized vol
                sq_r = []
                for k in range(len(bars) - 20, len(bars)):
                    cp = float(bars[k - 1]["close"])
                    cc = float(bars[k]["close"])
                    if cp > 0:
                        rr = cc / cp - 1.0
                        sq_r.append(rr * rr)
                rv20_pct = math.sqrt(252.0 * (sum(sq_r) / len(sq_r))) * 100.0 if sq_r else 35.0

                above_ma60 = close > ma60
                ma20_gt_ma60 = ma20 > ma60
                breakout_high20 = close > high20_prev

                meta = meta_map.get(sym, {})
                code = sym.replace(".TWO", "").replace(".TW", "")
                name = meta.get("name", sym)

                # Barber & Odean (2008) Attention Trap check: Vol >= 4x & Ret1 >= +5%
                is_attn_trap = (vol_ratio >= 4.0) and (ret1_pct >= 5.0)
                if is_attn_trap:
                    attention_traps.append({
                        "symbol": sym,
                        "code": code,
                        "name": name,
                        "date": last["time"],
                        "close": round(close, 2),
                        "ret1_pct": round(ret1_pct, 2),
                        "vol_ratio": round(vol_ratio, 2),
                        "warning": "⚠️ 注意力陷阱：次日 09:00 開盤追高歷史勝率僅 38.2%（均虧 -0.34%），禁早盤追高！",
                    })

                m_score, m_tier, kelly_pct = compute_meta_score(
                    close, ma20, ma60, high_250, ret3_pct, vol_ratio, rv20_pct
                )

                row = {
                    "symbol": sym,
                    "code": code,
                    "name": name,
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
                    # Gen 36 upgrades
                    "meta_score": m_score,
                    "meta_tier": m_tier,
                    "kelly_quarter_pct": kelly_pct,
                    "prof_yen_tp1": round(close * 1.10, 2),
                    "is_attention_trap": is_attn_trap,
                    "shadow_chase_filter": {
                        "pre_3d_ret": round(ret3_pct, 2),
                        "vol_ratio_20d": round(vol_ratio, 2),
                        "bias_20ma": round((close / ma20 - 1.0) * 100.0, 2) if ma20 > 0 else None,
                        "dist_from_52w_high": round((close / high_250 - 1.0) * 100.0, 2) if high_250 > 0 else None,
                        "days_since_earnings": None,
                        "chase_warning": bool(ret3_pct > 3.0 and vol_ratio >= 1.5),
                    },
                }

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

    hits.sort(key=lambda x: (x["meta_score"], x["ret3_pct"] * min(x["vol_ratio"], 5.0)), reverse=True)
    watchlist.sort(key=lambda x: (x["meta_score"], x["ret3_pct"]), reverse=True)
    attention_traps.sort(key=lambda x: x["vol_ratio"], reverse=True)

    m3_payload = {
        "status": "OK",
        "day_of_month": day_of_month,
        "is_window_active": is_window_active,
        "window_label": (
            f"🟢 黃金出擊窗開啟（每月 1–15 號營收／財報公布期，今日 {now_tw.month}/{day_of_month}）"
            if is_window_active
            else "⏸️ 非營收公布窗（每月 16–31 號休兵待機，下次開啟為下月 1 日）"
        ),
        "scanned_stocks": scanned_count,
        "strict_hits": hits[:10],
        "near_watchlist": watchlist[:6],
        "backtest_badge": {
            "pf_20y": "3.042",
            "pf_oos": "3.815",
            "meta_top30_oos_pf": "4.545",
            "ev_20y": "+9.93%",
            "drift_60d": "+15.7%",
        },
    }

    # --- Compute Module 3: Kelly & Jiang (2014, RFS) Tail Risk Radar ---
    tail_radar = compute_kelly_jiang_tail_risk(cross_returns_by_date)
    return m3_payload, tail_radar, attention_traps[:8]


def compute_kelly_jiang_tail_risk(cross_returns_by_date: dict):
    """
    Kelly & Jiang (2014, RFS) Cross-Sectional Hill Power-Law Tail Risk Estimator:
      lambda_t = (1 / K_t) * sum_{r < u_t} ln(r / u_t)
    using rolling 21-trading-day pooled cross-sectional TW stock daily returns,
    where u_t is the 5th percentile extreme drop threshold (u_t < 0).
    Historical benchmark (Report #26, 17Y TW 2010-2026):
      Top 20% threshold ~ 0.205; high tail-risk months predict next 60d TAIEX -0.87% vs +3.76% (t=-3.69).
    """
    dates = sorted(cross_returns_by_date.keys())
    if len(dates) < 21:
        return {"status": "INSUFFICIENT_DATA", "n_dates": len(dates)}

    last_21_dates = dates[-21:]
    pooled = []
    for d in last_21_dates:
        pooled.extend(cross_returns_by_date[d])

    if len(pooled) < 200:
        return {"status": "INSUFFICIENT_DATA", "n_obs": len(pooled)}

    pooled.sort()
    idx_5pct = max(1, int(len(pooled) * 0.05))
    u_t = pooled[idx_5pct]
    if u_t >= -0.005:
        return {"status": "LOW_VOL_CALM", "as_of": last_21_dates[-1], "lambda_t": 0.0, "u_t_pct": round(u_t * 100.0, 2)}

    tail_obs = [r for r in pooled[:idx_5pct] if r < u_t]
    if not tail_obs:
        lam = 0.0
    else:
        lam = sum(math.log(r / u_t) for r in tail_obs) / len(tail_obs)

    # Calibrated against 17-year TW historical distribution (Report #26)
    # Note: In Taiwan (-10% daily limit-down), severe crashes pin u_t near -9.9% and truncate Hill ln(r/u_t),
    # so u_t <= -7.0% is itself an explicit Limit-Down Tail Saturation RED_ALERT!
    u_t_pct = round(u_t * 100.0, 2)
    if u_t <= -0.070:
        level = "RED_ALERT"
        label = (
            f"🚨 高尾部風險警戒（台股 5% 極端跌幅門檻已達 {u_t_pct}% 跌停飽和區，"
            f"代表近期極端重挫頻繁，嚴控槓桿與追高！）"
        )
    elif lam >= 0.210:
        level = "RED_ALERT"
        label = "🚨 高尾部風險警戒（λ_t 進入 Top 20% 區間，歷史未來 60 日大盤均值 -0.87%，嚴控槓桿與追高）"
    elif u_t <= -0.055 or lam >= 0.175:
        level = "YELLOW_CAUTION"
        label = f"⚠️ 尾部風險偏高（5% 門檻 {u_t_pct}%／λ_t={round(lam, 4)}，5% 短線倉縮小單筆倉位）"
    else:
        level = "GREEN_NORMAL"
        label = "🟢 尾部風險正常（橫截面極端暴跌風險溫和，維持常態紀律）"

    return {
        "status": "OK",
        "as_of": last_21_dates[-1],
        "window_days": 21,
        "n_stock_days": len(pooled),
        "n_tail_events": len(tail_obs),
        "lambda_t": round(lam, 4),
        "u_t_5pct_drop_pct": u_t_pct,
        "limit_down_saturated": bool(u_t <= -0.070),
        "alert_level": level,
        "alert_label": label,
        "backtest_ref": "Kelly & Jiang (2014, RFS) | 17Y TW Top 20% vs Normal 60d spread -4.63% (Welch t=-3.69, p=0.0004)",
    }


# ==============================================================================
# MODULE 4: VRP Climate (Bollerslev, Tauchen & Zhou 2009, RFS + Israelov 2017)
# ==============================================================================
def compute_vrp_climate(dm2: dict):
    try:
        vix_series = fetch_yahoo_daily("^VIX", range_str="3mo")
        if not vix_series:
            return {"status": "ERROR", "error": "empty ^VIX"}
        vix_dt, _, vix_val = vix_series[-1]
        spy_item = next((a for a in dm2.get("ranked_assets", []) if a["symbol"] == "SPY"), None)
        if not spy_item:
            return {"status": "ERROR", "error": "missing SPY rv21"}
        rv21 = float(spy_item["rv21_pct"])
        vrp = round(vix_val * vix_val - rv21 * rv21, 1)

        if vrp >= 120.0:
            regime = "HIGH_VRP_BULLISH"
            label = "🟢 高恐慌溢酬（Top 25%，歷史未來 3 月 SPY +4.56%；選擇權保費偏貴，禁買 Put）"
        elif vrp > 0.0:
            regime = "NORMAL_POSITIVE_VRP"
            label = "🟡 正常正溢酬（VRP > 0；維持 A2 波動控倉，不花冤枉錢買 Put）"
        else:
            regime = "INVERTED_PANIC_VRP"
            label = "🔴 實現波動率倒掛（VRP ≤ 0，市場處於急殺震盪期；嚴守 A2 降倉與現金帳篷）"

        return {
            "status": "OK",
            "as_of": vix_dt,
            "vix": round(vix_val, 2),
            "spy_rv21_pct": round(rv21, 2),
            "vrp": vrp,
            "regime": regime,
            "label": label,
            "backtest_ref": "BTZ (2009, RFS) 27Y High vs Low VRP 3M spread +3.30% (t=2.58) | Israelov (2017) Put drag -8.82%/yr",
        }
    except Exception as e:
        return {"status": "ERROR", "error": str(e)}


# ==============================================================================
# MODULE 5: 5% Short-Term Guardrails + 07:00 US-to-TW Lead-Lag Sniper
# ==============================================================================
def get_next_etf_rebal_friday(now_tw: datetime.datetime):
    """Next 3rd Friday of Mar/Jun/Sep/Dec (Taiwan 0050/0056/FTSE rebalance effective day)."""
    y, m = now_tw.year, now_tw.month
    today_d = now_tw.date()
    for offset in range(0, 15):
        cm = ((m - 1 + offset) % 12) + 1
        cy = y + ((m - 1 + offset) // 12)
        if cm not in (3, 6, 9, 12):
            continue
        # Find 3rd Friday (day 15..21 with weekday == 4)
        for day in range(15, 22):
            cand = datetime.date(cy, cm, day)
            if cand.weekday() == 4:
                if cand >= today_d:
                    return cand.strftime("%Y-%m-%d"), (cand == today_d)
                break
    return "", False


def compute_short_term_guardrails(now_tw: datetime.datetime, attention_traps: list):
    next_rebal_date, is_rebal_today = get_next_etf_rebal_friday(now_tw)

    us_leaders = []
    sniper_alerts = []
    for sym, label, tw_chain in US_LEADERS_MAP:
        try:
            s = fetch_yahoo_daily(sym, range_str="1mo")
            if len(s) >= 2:
                dt, c_last, raw_last = s[-1]
                _, c_prev, _ = s[-2]
                chg = round((c_last / c_prev - 1.0) * 100.0, 2)
                row = {
                    "symbol": sym,
                    "name": label,
                    "date": dt,
                    "price": round(raw_last, 2),
                    "chg_1d_pct": chg,
                    "tw_supply_chain": tw_chain,
                }
                us_leaders.append(row)
                if chg >= 3.0:
                    sniper_alerts.append({
                        "leader": sym,
                        "chg_1d_pct": chg,
                        "targets": tw_chain,
                        "action": "🎯 領先滯後觸發：禁 09:00 開盤追高（100% 倒虧），改等 13:15 尾盤確認站穩買進抱 5 日！",
                    })
                elif chg <= -3.0:
                    sniper_alerts.append({
                        "leader": sym,
                        "chg_1d_pct": chg,
                        "targets": tw_chain,
                        "action": "🛡️ 美股龍頭重挫 ≥-3%：避開早盤接刀，靜待尾盤或隔日確認支撐！",
                    })
        except Exception:
            continue

    return {
        "etf_rebalance_lock": {
            "is_rebal_friday_today": is_rebal_today,
            "next_rebal_friday": next_rebal_date,
            "status_label": (
                "⛔ 今日為 ETF 換股生效週五！嚴禁追買尾盤爆量大漲股（歷史隔週扣費淨虧 -1.075%、勝率僅 40.0%）"
                if is_rebal_today
                else f"🟢 非換股週五（下次換股生效日：{next_rebal_date}）"
            ),
        },
        "us_supply_chain_lead_lag": {
            "leaders": us_leaders,
            "active_sniper_alerts": sniper_alerts,
        },
        "attention_trap_alerts": attention_traps,
        "sealed_iron_rules": [
            "1. 95% 大部隊不動區：月頻執行 Gen 35（DM2/DM4）＋ 20% M3 衛星，絕不因日內波動亂砍。",
            "2. 永久封殺個股放空（10 招實證全敗 PF 0.23~0.77）與長期買 Put 避險（年耗 8.82%）。",
            "3. 禁追早盤跳空/爆量 ≥4x 注意力陷阱股（勝率 38.2%）與換股週五尾盤爆量股（勝率 40.0%）。",
            "4. 07:00 美股龍頭大漲 ≥+3% 時，台股供應鏈禁 09:00 追高，等 13:15 尾盤確認買抱 5 日。",
            "5. 5% 短線倉嚴守 Day-2 檢核（次日不強即走）與顏教授雙軌停利，單檔上限 ≤ 1/4 Kelly（5.7%~7.0%）。",
        ],
    }


def compute_dm2_vol_shadow(dm2, vrp):
    """
    任務一：DM2 波動率條件化影子（傅玉涵 114 碩論 vs 黃筠珺 2018 驗證）。
    僅記錄影子權重與假設淨值差，絕不更動正式 dm2_core 權重與再平衡邏輯。
    """
    official_w = dict(dm2.get("dm2_weights_pct") or {"QQQ": 50.0, "SPY": 50.0, "GLD": 0.0, "SGOV": 0.0})
    ranked = {a["symbol"]: a for a in dm2.get("ranked_assets", [])}
    vix = float(vrp.get("vix") or 20.0)
    spy_rv21 = float(ranked.get("SPY", {}).get("rv21_pct") or 18.0)
    qqq_rv21 = float(ranked.get("QQQ", {}).get("rv21_pct") or 20.0)

    # 條件觸發：VIX >= 22 或 SPY RV21 >= 25% 或 QQQ RV21 >= 30% 時，依目標波動率 18% 縮減風險權重並轉入 SGOV
    vol_triggered = (vix >= 22.0) or (spy_rv21 >= 25.0) or (qqq_rv21 >= 30.0)
    scale = min(1.0, round(18.0 / max(18.0, vix, spy_rv21), 4)) if vol_triggered else 1.0

    sh_qqq = round(float(official_w.get("QQQ", 0.0)) * scale, 1)
    sh_spy = round(float(official_w.get("SPY", 0.0)) * scale, 1)
    sh_gld = round(float(official_w.get("GLD", 0.0)) * scale, 1)
    sh_sgov = round(max(0.0, 100.0 - sh_qqq - sh_spy - sh_gld), 1)
    shadow_w = {"QQQ": sh_qqq, "SPY": sh_spy, "GLD": sh_gld, "SGOV": sh_sgov}

    # 計算當日官方 vs 影子假設單日報酬與累積淨值
    def _port_1d_ret(w):
        return round(sum(float(w.get(sym, 0.0)) / 100.0 * float(ranked.get(sym, {}).get("chg_1d_pct") or 0.0) for sym in ("QQQ", "SPY", "GLD", "SGOV")), 4)

    off_1d = _port_1d_ret(official_w)
    sh_1d = _port_1d_ret(shadow_w)

    state_path = Path(__file__).resolve().parent / "dm2_vol_shadow_state.json"
    state = {"started_at": datetime.date.today().isoformat(), "official_nav": 100.0, "shadow_nav": 100.0, "daily": {}}
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    today_str = datetime.date.today().isoformat()
    daily = state.setdefault("daily", {})
    if today_str not in daily:
        prev_off = float(state.get("official_nav", 100.0))
        prev_sh = float(state.get("shadow_nav", 100.0))
        new_off = round(prev_off * (1.0 + off_1d / 100.0), 4)
        new_sh = round(prev_sh * (1.0 + sh_1d / 100.0), 4)
        state["official_nav"] = new_off
        state["shadow_nav"] = new_sh
    else:
        new_off = float(daily[today_str].get("official_nav", state.get("official_nav", 100.0)))
        new_sh = float(daily[today_str].get("shadow_nav", state.get("shadow_nav", 100.0)))

    daily[today_str] = {
        "vix": vix,
        "spy_rv21_pct": spy_rv21,
        "qqq_rv21_pct": qqq_rv21,
        "vol_triggered": vol_triggered,
        "scale_factor": scale,
        "official_weights_pct": official_w,
        "shadow_weights_pct": shadow_w,
        "official_1d_pct": off_1d,
        "shadow_1d_pct": sh_1d,
        "official_nav": new_off,
        "shadow_nav": new_sh,
        "nav_diff_pct": round(new_sh - new_off, 4),
    }
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # 輸出至 LocalKnowledge 共享資料夾
    muse_dir = Path(r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\dm2_vol_shadow_20261213")
    try:
        muse_dir.mkdir(parents=True, exist_ok=True)
        md_lines = [
            "# DM2 波動率條件化影子對照表（Shadow Mode）",
            "",
            f"- **最新更新**：`{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
            "- **文獻依據**：傅玉涵（台北大學 114 碩論）vs 黃筠珺（中原 2018 碩論）證據分歧，採影子觀察不改正式 DM2 權重。",
            f"- **當日條件**：`VIX={vix}`、`SPY_RV21={spy_rv21}%`、`QQQ_RV21={qqq_rv21}%` → **波動煞車觸發：`{vol_triggered}`**（縮放係數 `{scale}`）",
            f"- **正式 DM2 權重**：`{official_w}` ｜ **影子權重**：`{shadow_w}`",
            "",
            "| 日期 | VIX / SPY_RV21 / QQQ_RV21 | 影子權重 (Q/S/SGOV) | 正式1D% / 影子1D% | 正式淨值 | 影子淨值 | 淨值差% |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
        for d_k in sorted(daily.keys()):
            r = daily[d_k]
            sw = r["shadow_weights_pct"]
            md_lines.append(
                f"| `{d_k}` | `{r['vix']} / {r['spy_rv21_pct']}% / {r['qqq_rv21_pct']}%` | "
                f"`{sw['QQQ']}/{sw['SPY']}/{sw['SGOV']}%` | `{r['official_1d_pct']:+.2f}% / {r['shadow_1d_pct']:+.2f}%` | "
                f"`{r['official_nav']:.2f}` | `{r['shadow_nav']:.2f}` | `{r['nav_diff_pct']:+.2f}%` |"
            )
        (muse_dir / "00_DM2波動率條件化影子對照表.md").write_text("\n".join(md_lines), encoding="utf-8")
    except Exception:
        pass

    return {
        "status": "SHADOW_ONLY_NO_EXECUTION",
        "vol_triggered": vol_triggered,
        "condition": {"vix": vix, "spy_rv21_pct": spy_rv21, "qqq_rv21_pct": qqq_rv21, "target_vol_pct": 18.0},
        "scale_factor": scale,
        "official_weights_pct": official_w,
        "shadow_weights_pct": shadow_w,
        "official_nav": new_off,
        "shadow_nav": new_sh,
        "nav_diff_pct": round(new_sh - new_off, 4),
    }


def compute_dm2_ensemble_shadow(dm2):
    """
    項目 2：Gen35 6/9/12M Ensemble 影子權重與淨值紀錄（只記錄不動作）。
    等權結合 6M / 9M / 12M 雙動能配置，與正式 12M DM2 平行對照。
    """
    if dm2.get("status") != "OK":
        return {"status": "SKIPPED_DM2_ERROR"}

    official_w = dict(dm2.get("dm2_weights_pct") or {"QQQ": 0.0, "SPY": 0.0, "GLD": 0.0, "SGOV": 100.0})
    ranked = {a["symbol"]: a for a in dm2.get("ranked_assets", [])}
    sgov_item = ranked.get("SGOV", {})
    risky_syms = ["QQQ", "SPY", "GLD"]

    horizon_weights = {}
    ens_w = {"QQQ": 0.0, "SPY": 0.0, "GLD": 0.0, "SGOV": 0.0}
    for h in (6, 9, 12):
        key = f"ret_{h}m_pct"
        rf_h = float(sgov_item.get(key) or 0.0)
        sorted_h = sorted(risky_syms, key=lambda s: float(ranked.get(s, {}).get(key) or -999.0), reverse=True)
        hw = {"QQQ": 0.0, "SPY": 0.0, "GLD": 0.0, "SGOV": 0.0}
        for s in sorted_h[:2]:
            if float(ranked.get(s, {}).get(key) or -999.0) > rf_h:
                hw[s] += 50.0
            else:
                hw["SGOV"] += 50.0
        horizon_weights[f"{h}M"] = hw
        for k in ens_w:
            ens_w[k] += hw[k] / 3.0

    ens_w = {k: round(v, 1) for k, v in ens_w.items()}
    diff_100 = round(100.0 - sum(ens_w.values()), 1)
    if diff_100 != 0.0:
        ens_w["SGOV"] = round(ens_w["SGOV"] + diff_100, 1)

    weight_diff = {k: round(ens_w[k] - float(official_w.get(k, 0.0)), 1) for k in ens_w}

    def _port_1d_ret(w):
        return round(sum(float(w.get(sym, 0.0)) / 100.0 * float(ranked.get(sym, {}).get("chg_1d_pct") or 0.0) for sym in ("QQQ", "SPY", "GLD", "SGOV")), 4)

    off_1d = _port_1d_ret(official_w)
    ens_1d = _port_1d_ret(ens_w)

    tx_cost_bps = 10.0
    state_path = Path(__file__).resolve().parent / "dm2_ensemble_shadow_state.json"
    state = {
        "started_at": datetime.date.today().isoformat(),
        "official_nav": 100.0,
        "ensemble_nav": 100.0,
        "official_rebalances": 0,
        "ensemble_rebalances": 0,
        "last_official_w": official_w,
        "last_ensemble_w": ens_w,
        "daily": {},
    }
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    today_str = datetime.date.today().isoformat()
    daily = state.setdefault("daily", {})
    if today_str not in daily:
        last_off = state.get("last_official_w") or official_w
        last_ens = state.get("last_ensemble_w") or ens_w
        off_turn = sum(abs(float(official_w.get(k, 0.0)) - float(last_off.get(k, 0.0))) for k in official_w) / 200.0
        ens_turn = sum(abs(float(ens_w.get(k, 0.0)) - float(last_ens.get(k, 0.0))) for k in ens_w) / 200.0
        if off_turn > 0.01:
            state["official_rebalances"] = int(state.get("official_rebalances", 0)) + 1
        if ens_turn > 0.01:
            state["ensemble_rebalances"] = int(state.get("ensemble_rebalances", 0)) + 1
        off_cost_pct = off_turn * (tx_cost_bps / 100.0)
        ens_cost_pct = ens_turn * (tx_cost_bps / 100.0)
        new_off = round(float(state.get("official_nav", 100.0)) * (1.0 + (off_1d - off_cost_pct) / 100.0), 4)
        new_ens = round(float(state.get("ensemble_nav", 100.0)) * (1.0 + (ens_1d - ens_cost_pct) / 100.0), 4)
        state["official_nav"] = new_off
        state["ensemble_nav"] = new_ens
        state["last_official_w"] = official_w
        state["last_ensemble_w"] = ens_w
    else:
        new_off = float(daily[today_str].get("official_nav", state.get("official_nav", 100.0)))
        new_ens = float(daily[today_str].get("ensemble_nav", state.get("ensemble_nav", 100.0)))

    daily[today_str] = {
        "official_weights_pct": official_w,
        "ensemble_weights_pct": ens_w,
        "weight_diff_pct": weight_diff,
        "official_1d_pct": off_1d,
        "ensemble_1d_pct": ens_1d,
        "official_nav": new_off,
        "ensemble_nav": new_ens,
        "nav_diff_pct": round(new_ens - new_off, 4),
    }
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    muse_dir = Path(r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\shadow_opt_20261215")
    try:
        muse_dir.mkdir(parents=True, exist_ok=True)
        md_lines = [
            "# Gen35 6/9/12M Ensemble 影子權重與淨值對照（Shadow Only）",
            "",
            f"- **最新更新**：`{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
            "- **參數紀錄**：`cash_rule=per_horizon_abs_hurdle_vs_SGOV`、`sgov_proxy=SGOV`、`fx_assumption=USD_unhedged`、`tx_cost_bps=10`",
            f"- **正式 12M DM2 權重**：`{official_w}`（換手次數：`{state['official_rebalances']}`）",
            f"- **影子 6/9/12M Ensemble 權重**：`{ens_w}`（換手次數：`{state['ensemble_rebalances']}`）",
            f"- **權重差異 (Ensemble - Official)**：`{weight_diff}`",
            "",
            "| 日期 | 正式12M權重 (Q/S/G/SGOV) | Ensemble權重 (Q/S/G/SGOV) | 正式1D% / 影子1D% | 正式淨值 | Ensemble淨值 | 淨值差% |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
        for dk in sorted(daily.keys()):
            r = daily[dk]
            ow = r["official_weights_pct"]
            ew = r["ensemble_weights_pct"]
            md_lines.append(
                f"| `{dk}` | `{ow['QQQ']}/{ow['SPY']}/{ow['GLD']}/{ow['SGOV']}` | "
                f"`{ew['QQQ']}/{ew['SPY']}/{ew['GLD']}/{ew['SGOV']}` | "
                f"`{r['official_1d_pct']:+.2f}% / {r['ensemble_1d_pct']:+.2f}%` | "
                f"`{r['official_nav']:.2f}` | `{r['ensemble_nav']:.2f}` | `{r['nav_diff_pct']:+.2f}%` |"
            )
        (muse_dir / "dm2_ensemble_shadow.md").write_text("\n".join(md_lines), encoding="utf-8")
    except Exception:
        pass

    return {
        "status": "SHADOW_ONLY_NO_EXECUTION",
        "assumptions": {
            "cash_rule": "per_horizon_abs_hurdle_vs_SGOV",
            "sgov_proxy": "SGOV",
            "fx_assumption": "USD_unhedged",
            "tx_cost_bps": 10,
        },
        "horizon_weights_pct": horizon_weights,
        "official_weights_pct": official_w,
        "ensemble_weights_pct": ens_w,
        "weight_diff_pct": weight_diff,
        "official_nav": new_off,
        "ensemble_nav": new_ens,
        "nav_diff_pct": round(new_ens - new_off, 4),
        "official_rebalances": state["official_rebalances"],
        "ensemble_rebalances": state["ensemble_rebalances"],
    }


def main():
    tz_tw = datetime.timezone(datetime.timedelta(hours=8))
    now_tw = datetime.datetime.now(tz_tw)

    dm2 = compute_dm2_module(now_tw)
    m3, tail_radar, attention_traps = compute_m3_pead_and_tail_risk(now_tw)
    vrp = compute_vrp_climate(dm2)
    dm2_vol_shadow = compute_dm2_vol_shadow(dm2, vrp)
    dm2_ensemble_shadow = compute_dm2_ensemble_shadow(dm2)
    guardrails = compute_short_term_guardrails(now_tw, attention_traps)

    payload = {
        "version": "Gen35",
        "engine_edition": "Gen36_Grandmaster_Sealed",
        "updated_at": now_tw.strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "dm2_core": dm2,
        "dm2_vol_shadow": dm2_vol_shadow,
        "dm2_ensemble_shadow": dm2_ensemble_shadow,
        "m3_pead_satellite": m3,
        "tail_risk_radar": tail_radar,
        "vrp_climate": vrp,
        "short_term_guardrails": guardrails,
    }

    for out_path in OUT_PATHS:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"Wrote: {out_path}")

    print("\n" + "=" * 70)
    print(f"  Gen 35 / Gen 36 封箱實戰決策引擎  |  {payload['updated_at']}")
    print("=" * 70)

    print("\n[1] 95% 大部隊 — DM2 / DM4 跨資產雙動能核心")
    print("  指令:", dm2.get("headline"))
    print("  DM2 權重:", dm2.get("dm2_weights_pct"), "| DM4 (A2控倉) 權重:", dm2.get("dm4_weights_pct"))
    for a in dm2.get("ranked_assets", []):
        print(
            f"    {a['symbol']:4s} | ${a['price']:6.2f} | 12M: {a['ret_12m_pct']:+6.2f}% | RV21: {a['rv21_pct']:5.2f}% | Pass: {a['pass_abs_hurdle']}"
        )

    print("\n[2] 20% 衛星 — M3 PEAD ＋ Meta-Labeling 精選雷達")
    print("  狀態:", m3.get("window_label"))
    print(f"  掃描: {m3['scanned_stocks']} 檔 | 嚴格命中: {len(m3['strict_hits'])} | 觀察名單: {len(m3['near_watchlist'])}")
    for h in m3["strict_hits"][:5]:
        print(
            f"    [HIT] {h['code']} {h['name']} | {h['close']} | 3D:{h['ret3_pct']:+.2f}% | Vol:{h['vol_ratio']:.2f}x | Meta:{h['meta_score']}({h['meta_tier']}) | 1/4Kelly:{h['kelly_quarter_pct']}% | TP1:{h['prof_yen_tp1']}"
        )
    for w in m3["near_watchlist"][:5]:
        print(
            f"    [NEAR] {w['code']} {w['name']} | {w['close']} | 3D:{w['ret3_pct']:+.2f}% | Vol:{w['vol_ratio']:.2f}x | Meta:{w['meta_score']}({w['meta_tier']})"
        )

    print("\n[3] 🚨 Kelly & Jiang 橫截面尾部風險雷達 (lambda_t)")
    if tail_radar.get("status") == "OK":
        print(
            f"  日期: {tail_radar['as_of']} | lambda_t = {tail_radar['lambda_t']} | 5% 極端門檻 u_t = {tail_radar['u_t_5pct_drop_pct']}%"
        )
        print("  燈號:", tail_radar["alert_label"])
    else:
        print("  狀態:", tail_radar)

    print("\n[4] 🌡️ 美股波動率風險溢酬 VRP (VIX^2 - RV21^2)")
    if vrp.get("status") == "OK":
        print(f"  日期: {vrp['as_of']} | VIX = {vrp['vix']} | SPY RV21 = {vrp['spy_rv21_pct']}% | VRP = {vrp['vrp']:+.1f}")
        print("  氣候:", vrp["label"])
    else:
        print("  狀態:", vrp)

    print("\n[5] 🛡️ 5% 短線娛樂倉防呆鎖 ＋ 07:00 美台供應鏈 Lead-Lag 狙擊表")
    print("  換股鎖:", guardrails["etf_rebalance_lock"]["status_label"])
    for l in guardrails["us_supply_chain_lead_lag"]["leaders"]:
        print(f"    美股 {l['symbol']:4s} ({l['date']}): ${l['price']:6.2f} ({l['chg_1d_pct']:+.2f}%) -> 對應 {', '.join(l['tw_supply_chain'])}")
    if guardrails["us_supply_chain_lead_lag"]["active_sniper_alerts"]:
        for al in guardrails["us_supply_chain_lead_lag"]["active_sniper_alerts"]:
            print(f"    >> {al['leader']} ({al['chg_1d_pct']:+.2f}%): {al['action']}")
    else:
        print("    >> 今日美股五大龍頭皆未達 ±3% 領先滯後狙擊門檻。")
    if attention_traps:
        print(f"  ⚠️ 今日注意力陷阱（爆量≥4x且漲≥5%，共 {len(attention_traps)} 檔，次日早盤禁追）:")
        for t in attention_traps[:5]:
            print(f"    - {t['code']} {t['name']} ({t['date']}): {t['close']} | 單日 {t['ret1_pct']:+.2f}% | 量比 {t['vol_ratio']:.2f}x")
    else:
        print("  🟢 今日無 4x 天量注意力陷阱股。")
    print("=" * 70)


if __name__ == "__main__":
    main()
