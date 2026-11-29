# -*- coding: utf-8 -*-
"""
================================================================================
🎯 張大哥 56 歲專屬：未來 5 年（56→61 歲）120 萬真實歷史拔靴蒙地卡羅模擬器
(Age-56 5-Year Empirical Block-Bootstrap Monte Carlo Simulator)
================================================================================
方法論（絕不假設常態分佈、絕不灌水）：
  1. 先從真實 20 年（2007–2026）Yahoo 還原股價日線中，逐日精算四套策略的真實月度淨報酬
     （完整包含 2008 金融海嘯、2011 歐債、2018 縮表、2020 熔斷、2022 熊市、2024–2026 AI 震盪）。
  2. 徹底修正「強制 20 天換手」手續費黑洞：改用「趨勢續抱（Trailing Hold）」，
     只有在真正進出場或觸發 7% 硬停損時才扣 -0.50% 複委託費用！
  3. 採用「移動區塊拔靴法 (Moving Block Bootstrap, 區塊=3個月)」抽樣 10,000 條未來 5 年路徑
     (60 個月)，完整保留真實市場的「連續下跌群聚效應 (Volatility Clustering)」與肥尾風險！
  4. 針對 120 萬台幣本金，精算：
     - 5 年後中位數總資產 & 平均每月淨賺金額（台幣）
     - 「5 年平均月賺 ≥ 1 萬 (年化 ≥ 10%)」之真實機率
     - 「單一年度賺 ≥ 12 萬」之真實機率
     - 「單一月份虧損」比例 & 「5 年內最壞 5% / 1% 最大回撤（台幣虧損額）」
================================================================================
"""
import json
import math
import random
import statistics
from datetime import datetime
from typing import Any, Dict, List, Tuple

import redteam_20y_study as rt

CAPITAL_TWD = 1_200_000.0  # 張大哥現有總投資本金約 120 萬台幣
TARGET_MONTHLY_TWD = 10_000.0  # 目標平均每月淨賺 1 萬台幣 (= 年賺 12 萬 = 10%/年)
FUTURE_RF_ANNUAL_PCT = 3.5  # 保守假設未來 5 年短債/定存平均年息 3.5% (反映可能降息)
ROUND_TRIP_FEE = 0.005  # 0.50% 來回手續費 (單邊 0.25%)
ONE_WAY_FEE = 0.0025
TRIALS = 10_000
MONTHS_5Y = 60
BLOCK_LEN = 3  # 3 個月連續區塊抽樣，保留股災連跌特性


def build_monthly_strategy_series() -> Tuple[List[str], Dict[str, List[float]]]:
    """用真實 20 年 (2007–2026) 日線建構四套策略的真實月度淨報酬序列 (%)。"""
    spy = rt.fetch_yahoo_adjclose("SPY", "20y")
    if len(spy) < 2000:
        raise RuntimeError("SPY 20y data unavailable")

    # 衛星候選池（含歷史重災考官 C, KRE, BA, INTC, EWY, ORCL 消除倖存者偏差）
    sat_tickers = [t for t in rt.UNIVERSE_20Y if t != "SPY"]
    data_map: Dict[str, Dict[str, float]] = {}
    for sym in sat_tickers:
        ser = rt.fetch_yahoo_adjclose(sym, "20y")
        if len(ser) >= 2000:
            data_map[sym] = dict(ser)

    dates = [d for d, _ in spy]
    spy_c = [c for _, c in spy]
    rf_daily = (FUTURE_RF_ANNUAL_PCT / 100.0) / 252.0

    # --- 1. SPY Buy & Hold 每日淨值 ---
    eq_spy = [1.0]
    for i in range(1, len(spy_c)):
        eq_spy.append(eq_spy[-1] * (spy_c[i] / spy_c[i - 1]))

    # --- 2. Core Trend Hold (SPY 站上 MA60 續抱，跌破 MA60 轉短債，只在切換時扣單邊 0.25%) ---
    eq_core = [1.0]
    in_mkt = False
    for i in range(1, len(spy_c)):
        if i >= 60:
            ma60 = sum(spy_c[i - 60 : i]) / 60.0
            want_in = spy_c[i - 1] > ma60
        else:
            want_in = False
        fee = ONE_WAY_FEE if want_in != in_mkt else 0.0
        in_mkt = want_in
        day_r = (spy_c[i] / spy_c[i - 1] - 1.0) if in_mkt else rf_daily
        eq_core.append(eq_core[-1] * (1.0 - fee) * (1.0 + day_r))

    # --- 3. 多空雙向靈活操作 (SPY > MA60 做多，SPY < MA60 轉 1x 反向 ETF，含真實日反向複利損耗＋切換手續費) ---
    eq_ls = [1.0]
    pos_ls = 0  # +1 long, -1 short
    for i in range(1, len(spy_c)):
        if i >= 60:
            ma60 = sum(spy_c[i - 60 : i]) / 60.0
            want_pos = 1 if spy_c[i - 1] > ma60 else -1
        else:
            want_pos = 1
        # 翻多翻空需要賣舊買新 = 2 次單邊費 (0.50%)
        fee = ROUND_TRIP_FEE if (pos_ls != 0 and want_pos != pos_ls) else (ONE_WAY_FEE if pos_ls == 0 else 0.0)
        pos_ls = want_pos
        spy_r = spy_c[i] / spy_c[i - 1] - 1.0
        # 反向 ETF 額外管理費/借券年化 ~1.0%/年 + 真實每日反向複利拖累
        if pos_ls == 1:
            day_r = spy_r
        else:
            day_r = -spy_r - (0.01 / 252.0)
        eq_ls.append(eq_ls[-1] * (1.0 - fee) * (1.0 + day_r))

    # --- 4. 衛星趨勢續抱 (Trailing Hold：最多同時持 4 檔強勢股，站上 MA60 續抱、觸發 7% 硬停損或破 MA60 才出場！) ---
    # 預先對齊各檔日線陣列
    aligned: Dict[str, List[float]] = {}
    for sym, mp in data_map.items():
        arr = []
        last_v = None
        for d in dates:
            if d in mp:
                last_v = mp[d]
            arr.append(last_v if last_v is not None else -1.0)
        aligned[sym] = arr

    eq_sat = [1.0]
    # holdings: sym -> entry_price (each slot = 25% of satellite sleeve)
    holdings: Dict[str, float] = {}
    max_slots = 4
    slot_w = 1.0 / max_slots

    for i in range(1, len(dates)):
        # 計算今日既有持股損益
        invested_slots = len(holdings)
        port_day_r = (1.0 - invested_slots * slot_w) * rf_daily
        fee_today = 0.0

        to_exit = []
        for sym, entry_p in list(holdings.items()):
            p_prev = aligned[sym][i - 1]
            p_now = aligned[sym][i]
            if p_prev <= 0 or p_now <= 0:
                continue
            r_stock = p_now / p_prev - 1.0
            port_day_r += slot_w * r_stock

            # 收盤檢查：是否觸發 7% 硬停損 或 跌破 MA60（每 5 日檢查一次季線減低雜訊）
            cum_r = p_now / entry_p - 1.0
            if cum_r <= -0.07:
                to_exit.append(sym)
            elif i >= 60 and i % 5 == 0:
                win = aligned[sym][i - 59 : i + 1]
                if min(win) > 0 and p_now < sum(win) / 60.0:
                    to_exit.append(sym)

        for sym in to_exit:
            del holdings[sym]
            fee_today += slot_w * ONE_WAY_FEE

        # 每 20 個交易日檢查是否有空位補進新的強勢股（且不亂賣原本賺錢續抱的股票！）
        if i >= 60 and i % 20 == 0 and len(holdings) < max_slots:
            spy_20r = (spy_c[i] / spy_c[i - 20] - 1.0) if spy_c[i - 20] > 0 else 0.0
            cands = []
            for sym, arr in aligned.items():
                if sym in holdings:
                    continue
                p_now = arr[i]
                p_20 = arr[i - 20]
                if p_now <= 0 or p_20 <= 0:
                    continue
                win = arr[i - 59 : i + 1]
                if min(win) <= 0:
                    continue
                ma60 = sum(win) / 60.0
                bias = (p_now - ma60) / ma60
                rs = (p_now / p_20 - 1.0) - spy_20r
                if p_now > ma60 and bias <= 0.15 and rs >= 0.0:
                    cands.append((rs, sym, p_now))
            cands.sort(reverse=True)
            for _, sym, p_now in cands:
                if len(holdings) >= max_slots:
                    break
                holdings[sym] = p_now
                fee_today += slot_w * ONE_WAY_FEE

        eq_sat.append(eq_sat[-1] * (1.0 - fee_today) * (1.0 + port_day_r))

    # --- 5. 組合四套方案的每日淨值，再取每 21 交易日（約 1 個月）的真實月度報酬 ---
    # 方案 A: 40% 短債 (3.5%) + 40% 核心趨勢續抱 + 20% 衛星趨勢續抱
    # 方案 B: 20% 短債 (3.5%) + 60% 核心趨勢續抱 + 20% 衛星趨勢續抱
    # 方案 C: 20% 短債 (3.5%) + 60% 多空雙向靈活 + 20% 衛星趨勢續抱
    # 方案 D: 100% SPY 買進持有
    def daily_rets(eq):
        return [eq[k] / eq[k - 1] - 1.0 for k in range(1, len(eq))]

    r_spy = daily_rets(eq_spy)
    r_core = daily_rets(eq_core)
    r_ls = daily_rets(eq_ls)
    r_sat = daily_rets(eq_sat)

    # 從第 60 天開始計算月度區塊 (每 21 交易日 = 1 個月)
    month_dates = []
    strat_monthly: Dict[str, List[float]] = {
        "A_442_retire_trend": [],
        "B_622_growth_trend": [],
        "C_long_short_active": [],
        "D_100pct_spy_bh": [],
    }
    for start in range(60, len(r_spy) - 21, 21):
        month_dates.append(dates[start + 21])
        ea = eb = ec = ed = 1.0
        for j in range(start, start + 21):
            ea *= 1.0 + (0.40 * rf_daily + 0.40 * r_core[j] + 0.20 * r_sat[j])
            eb *= 1.0 + (0.20 * rf_daily + 0.60 * r_core[j] + 0.20 * r_sat[j])
            ec *= 1.0 + (0.20 * rf_daily + 0.60 * r_ls[j] + 0.20 * r_sat[j])
            ed *= 1.0 + r_spy[j]
        strat_monthly["A_442_retire_trend"].append(ea - 1.0)
        strat_monthly["B_622_growth_trend"].append(eb - 1.0)
        strat_monthly["C_long_short_active"].append(ec - 1.0)
        strat_monthly["D_100pct_spy_bh"].append(ed - 1.0)

    return month_dates, strat_monthly


def run_bootstrap_5y(monthly_rets: List[float], seed: int = 42) -> Dict[str, Any]:
    """用 3 個月移動區塊拔靴法跑 10,000 次未來 5 年（60 個月）模擬。"""
    rng = random.Random(seed)
    n_hist = len(monthly_rets)
    max_start = n_hist - BLOCK_LEN

    final_twds = []
    avg_monthly_twds = []
    cagrs = []
    mdds = []
    hit_5y_10k = 0
    hit_any_year_120k = 0
    total_years = 0
    pos_months = 0
    total_months = 0
    hit_every_month_10k = 0

    for _ in range(TRIALS):
        path = []
        while len(path) < MONTHS_5Y:
            st = rng.randint(0, max_start)
            path.extend(monthly_rets[st : st + BLOCK_LEN])
        path = path[:MONTHS_5Y]

        eq = CAPITAL_TWD
        peak = CAPITAL_TWD
        mdd = 0.0
        all_m_hit = True
        for y in range(5):
            y_start = eq
            for m in range(12):
                r = path[y * 12 + m]
                m_gain = eq * r
                if m_gain < TARGET_MONTHLY_TWD:
                    all_m_hit = False
                if r > 0:
                    pos_months += 1
                total_months += 1
                eq *= (1.0 + r)
                if eq > peak:
                    peak = eq
                dd = (eq - peak) / peak
                if dd < mdd:
                    mdd = dd
            total_years += 1
            if (eq - y_start) >= TARGET_MONTHLY_TWD * 12.0:
                hit_any_year_120k += 1

        if all_m_hit:
            hit_every_month_10k += 1
        total_profit = eq - CAPITAL_TWD
        avg_m_profit = total_profit / MONTHS_5Y
        if avg_m_profit >= TARGET_MONTHLY_TWD:
            hit_5y_10k += 1

        final_twds.append(eq)
        avg_monthly_twds.append(avg_m_profit)
        cagrs.append((eq / CAPITAL_TWD) ** (1.0 / 5.0) - 1.0)
        mdds.append(mdd)

    final_twds.sort()
    avg_monthly_twds.sort()
    cagrs.sort()
    mdds.sort()  # 最慘在 index 0

    def pct(arr, p):
        idx = min(len(arr) - 1, max(0, int(len(arr) * p)))
        return arr[idx]

    # 歷史 20 年原始實測指標
    hist_eq = 1.0
    hist_pk = 1.0
    hist_mdd = 0.0
    for r in monthly_rets:
        hist_eq *= (1.0 + r)
        hist_pk = max(hist_pk, hist_eq)
        hist_mdd = min(hist_mdd, (hist_eq - hist_pk) / hist_pk)
    hist_cagr = (hist_eq ** (12.0 / len(monthly_rets)) - 1.0) * 100.0

    return {
        "hist_20y_cagr_pct": round(hist_cagr, 2),
        "hist_20y_max_dd_pct": round(hist_mdd * 100.0, 2),
        "mc_5y_median_final_twd": round(pct(final_twds, 0.50)),
        "mc_5y_median_cagr_pct": round(pct(cagrs, 0.50) * 100.0, 2),
        "mc_5y_median_monthly_profit_twd": round(pct(avg_monthly_twds, 0.50)),
        "mc_5y_p25_monthly_profit_twd": round(pct(avg_monthly_twds, 0.25)),
        "mc_5y_p75_monthly_profit_twd": round(pct(avg_monthly_twds, 0.75)),
        "prob_5y_avg_10k_per_month_pct": round(hit_5y_10k / TRIALS * 100.0, 1),
        "prob_single_year_120k_pct": round(hit_any_year_120k / total_years * 100.0, 1),
        "prob_every_month_10k_pct": round(hit_every_month_10k / TRIALS * 100.0, 2),
        "prob_5y_lose_money_pct": round(sum(1 for x in final_twds if x < CAPITAL_TWD) / TRIALS * 100.0, 2),
        "worst_5pct_mdd_pct": round(pct(mdds, 0.05) * 100.0, 2),
        "worst_5pct_mdd_twd": round(CAPITAL_TWD * abs(pct(mdds, 0.05))),
        "worst_1pct_mdd_pct": round(pct(mdds, 0.01) * 100.0, 2),
        "worst_1pct_mdd_twd": round(CAPITAL_TWD * abs(pct(mdds, 0.01))),
    }


def main():
    month_dates, strat_monthly = build_monthly_strategy_series()
    out = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "capital_twd": int(CAPITAL_TWD),
        "target_monthly_twd": int(TARGET_MONTHLY_TWD),
        "historical_months": len(month_dates),
        "historical_span": f"{month_dates[0]} ~ {month_dates[-1]}",
        "monte_carlo_trials": TRIALS,
        "future_rf_assumed_pct": FUTURE_RF_ANNUAL_PCT,
        "results": {k: run_bootstrap_5y(v) for k, v in strat_monthly.items()},
    }
    with open("age56_monte_carlo_results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
