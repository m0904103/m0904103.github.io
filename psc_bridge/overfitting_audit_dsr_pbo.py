# -*- coding: utf-8 -*-
"""
================================================================================
🛡️ Gen 32 頂刊防過擬合裁判：DSR 縮水夏普比 × CSCV PBO 過擬合機率檢定器
================================================================================
完全依國際量化聖經論文實作（零外部套件依賴，純標準庫精算）：
  1. Bailey & López de Prado (2014), Journal of Portfolio Management, 40(5):
     Deflated Sharpe Ratio (DSR) — 針對多重檢定次數 N、偏態、肥尾峰度校正夏普比。
  2. Bailey, Borwein, López de Prado & Zhu (2017), Journal of Computational Finance, 20(4):
     Probability of Backtest Overfitting (PBO) via Combinatorially Symmetric
     Cross-Validation (CSCV) — 將 20 年切成 S=10 個區塊，窮舉全部 C(10,5)=252 組
     樣本內/樣本外對稱組合，精算「訓練冠軍在未知樣本掉到中位數以下」的真實機率！
================================================================================
"""
import itertools
import json
import math
import statistics
from datetime import datetime
from typing import Any, Dict, List, Tuple

import redteam_20y_study as rt
import tech_upgrade_20y_test as tu

EULER_GAMMA = 0.5772156649015329


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p: float) -> float:
    """Acklam 高精度標準常態反函數 (誤差 < 1.15e-9)。"""
    p = min(1.0 - 1e-12, max(1e-12, p))
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / \
               ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    if p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / \
                ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5])*q / \
           (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1.0)


def run_daily_excess_series(
    dates: List[str],
    spy_ind: Dict[str, Dict[str, float]],
    ind_map: Dict[str, Dict[str, Dict[str, float]]],
    irx_daily_map: Dict[str, float],
    use_weekly_mtf: bool,
    use_avwap: bool,
    use_atr_trail: bool,
    atr_mult: float = 2.5,
) -> List[float]:
    """回傳 20 年每日超額報酬序列 (日淨報酬 - 當日真實 ^IRX 無風險日息)。"""
    max_slots = 4
    slot_w = 1.0 / max_slots
    holdings: Dict[str, Dict[str, float]] = {}
    excess_rets: List[float] = []

    for idx in range(1, len(dates)):
        dt = dates[idx]
        if dt not in spy_ind:
            continue
        rf_d = irx_daily_map.get(dt, 0.0)
        port_r = (1.0 - len(holdings) * slot_w) * rf_d
        fee_today = 0.0
        to_exit = []

        for sym, h in list(holdings.items()):
            rec = ind_map.get(sym, {}).get(dt)
            if not rec:
                continue
            p_now = rec["close"]
            if h["prev_close"] > 0:
                port_r += slot_w * (p_now / h["prev_close"] - 1.0)
            h["prev_close"] = p_now
            if p_now > h["peak"]:
                h["peak"] = p_now
            cum_r = p_now / h["entry"] - 1.0
            hit_exit = False
            if use_atr_trail:
                if p_now <= (h["peak"] - atr_mult * rec["atr14"]) or cum_r <= -0.10:
                    hit_exit = True
            else:
                if cum_r <= -0.07 or (idx % 5 == 0 and p_now < rec["ma60"]):
                    hit_exit = True
            if hit_exit:
                to_exit.append(sym)

        for sym in to_exit:
            del holdings[sym]
            fee_today += slot_w * tu.ONE_WAY_FEE

        if idx % 20 == 0 and len(holdings) < max_slots:
            spy_r20 = spy_ind[dt]["ret20"]
            cands = []
            for sym, mp in ind_map.items():
                if sym in holdings or dt not in mp:
                    continue
                rec = mp[dt]
                p_now = rec["close"]
                bias = (p_now - rec["ma60"]) / rec["ma60"]
                rs = rec["ret20"] - spy_r20
                if not (p_now > rec["ma60"] and bias <= 0.15 and rs >= 0.0):
                    continue
                if use_weekly_mtf and not (p_now > rec["ma100"] and rec["ma100_up"] > 0.5):
                    continue
                if use_avwap and not (p_now > rec["avwap60"]):
                    continue
                cands.append((rs, sym, p_now))
            cands.sort(reverse=True)
            for _, sym, p_now in cands:
                if len(holdings) >= max_slots:
                    break
                holdings[sym] = {"entry": p_now, "peak": p_now, "prev_close": p_now}
                fee_today += slot_w * tu.ONE_WAY_FEE

        day_net = (1.0 - fee_today) * (1.0 + port_r) - 1.0
        excess_rets.append(day_net - rf_d)
    return excess_rets


def daily_sharpe(rets: List[float]) -> float:
    if len(rets) < 2:
        return 0.0
    m = sum(rets) / len(rets)
    sd = statistics.stdev(rets)
    return (m / sd) if sd > 1e-12 else 0.0


def compute_dsr(best_rets: List[float], all_daily_sharpes: List[float]) -> Dict[str, Any]:
    """Bailey & López de Prado (2014) Deflated Sharpe Ratio (DSR)。"""
    T = len(best_rets)
    N = len(all_daily_sharpes)
    sr_hat = daily_sharpe(best_rets)
    sr_ann = sr_hat * math.sqrt(252.0)

    # 計算偏態 (skewness) 與峰度 (kurtosis, 非超額，常態=3)
    m = sum(best_rets) / T
    sd = statistics.stdev(best_rets)
    skew = sum(((r - m) / sd) ** 3 for r in best_rets) / T
    kurt = sum(((r - m) / sd) ** 4 for r in best_rets) / T

    # 多重檢定零假設預期最大日夏普 SR0
    var_sr = statistics.variance(all_daily_sharpes) if N > 1 else 0.0
    sr0 = math.sqrt(var_sr) * (
        (1.0 - EULER_GAMMA) * norm_ppf(1.0 - 1.0 / N)
        + EULER_GAMMA * norm_ppf(1.0 - 1.0 / (N * math.e))
    ) if N > 1 and var_sr > 0 else 0.0

    denom_sq = max(1e-9, 1.0 - skew * sr_hat + ((kurt - 1.0) / 4.0) * (sr_hat ** 2))
    z_dsr = ((sr_hat - sr0) * math.sqrt(T - 1.0)) / math.sqrt(denom_sq)
    dsr_prob = norm_cdf(z_dsr)

    # 順便計算 PSR (單一策略 vs 0 的信心機率)
    z_psr = (sr_hat * math.sqrt(T - 1.0)) / math.sqrt(denom_sq)
    psr_prob = norm_cdf(z_psr)

    return {
        "T_days": T,
        "N_trials_tested": N,
        "annualized_sharpe": round(sr_ann, 3),
        "skewness": round(skew, 3),
        "kurtosis": round(kurt, 3),
        "null_expected_max_sharpe_ann": round(sr0 * math.sqrt(252.0), 3),
        "PSR_vs_zero_pct": round(psr_prob * 100.0, 2),
        "DSR_deflated_confidence_pct": round(dsr_prob * 100.0, 2),
        "DSR_passed_95pct": bool(dsr_prob >= 0.95),
    }


def compute_cscv_pbo(matrix_cols: Dict[str, List[float]], n_blocks: int = 10) -> Dict[str, Any]:
    """
    Bailey et al. (2017) Combinatorially Symmetric Cross-Validation (CSCV) PBO：
    將 20 年日報酬切為 S=10 區塊，窮舉 C(10,5)=252 組對稱樣本內/外對決！
    """
    names = list(matrix_cols.keys())
    T = min(len(v) for v in matrix_cols.values())
    blk_len = T // n_blocks
    blocks: Dict[str, List[List[float]]] = {
        nm: [matrix_cols[nm][b * blk_len : (b + 1) * blk_len] for b in range(n_blocks)]
        for nm in names
    }

    half = n_blocks // 2
    all_idx = set(range(n_blocks))
    overfit_count = 0
    total_splits = 0
    winner_counts: Dict[str, int] = {nm: 0 for nm in names}
    oos_ranks: List[float] = []

    for is_combo in itertools.combinations(range(n_blocks), half):
        oos_combo = tuple(sorted(all_idx - set(is_combo)))
        is_scores = {}
        oos_scores = {}
        for nm in names:
            is_r = [x for b in is_combo for x in blocks[nm][b]]
            oos_r = [x for b in oos_combo for x in blocks[nm][b]]
            is_scores[nm] = daily_sharpe(is_r)
            oos_scores[nm] = daily_sharpe(oos_r)

        best_is = max(names, key=lambda nm: is_scores[nm])
        winner_counts[best_is] += 1

        # 計算訓練冠軍 best_is 在未知 OOS 的相對排名 (0=最差, 1=最好)
        sorted_oos = sorted(names, key=lambda nm: oos_scores[nm])
        rank_pos = sorted_oos.index(best_is) + 1  # 1..N
        rel_rank = rank_pos / (len(names) + 1.0)
        oos_ranks.append(rel_rank)
        if rel_rank < 0.5:
            overfit_count += 1
        total_splits += 1

    pbo = overfit_count / total_splits
    return {
        "n_blocks": n_blocks,
        "total_cscv_splits": total_splits,
        "PBO_overfitting_prob_pct": round(pbo * 100.0, 2),
        "PBO_passed_below_30pct": bool(pbo < 0.30),
        "avg_oos_relative_rank": round(sum(oos_ranks) / len(oos_ranks), 3),
        "in_sample_winner_frequency": winner_counts,
    }


def main():
    spy_raw = tu.fetch_yahoo_ohlcv("SPY", "20y")
    spy_ind = tu.precompute_indicators(spy_raw)
    dates = [x["date"] for x in spy_raw]

    irx_raw = dict(rt.fetch_yahoo_adjclose("^IRX", "20y"))
    irx_daily_map: Dict[str, float] = {}
    last_r = 4.5
    for d in dates:
        if d in irx_raw:
            last_r = max(0.0, min(10.0, irx_raw[d]))
        irx_daily_map[d] = (last_r / 100.0) / 252.0

    ind_map: Dict[str, Dict[str, Dict[str, float]]] = {}
    for sym in rt.UNIVERSE_20Y:
        if sym == "SPY":
            continue
        raw = tu.fetch_yahoo_ohlcv(sym, "20y")
        if len(raw) >= 2000:
            ind_map[sym] = tu.precompute_indicators(raw)

    configs = {
        "1_baseline_fixed_7pct_sl": (False, False, False, 2.5),
        "2_plus_weekly_mtf": (True, False, False, 2.5),
        "3_plus_60d_avwap": (False, True, False, 2.5),
        "4_plus_2.5x_atr_trailing": (False, False, True, 2.5),
        "5_full_pro_all_three": (True, True, True, 2.5),
        "6_full_pro_3.0x_atr": (True, True, True, 3.0),
    }

    matrix: Dict[str, List[float]] = {}
    for nm, (wm, av, atr, mult) in configs.items():
        matrix[nm] = run_daily_excess_series(dates, spy_ind, ind_map, irx_daily_map, wm, av, atr, mult)

    all_sr = [daily_sharpe(v) for v in matrix.values()]
    dsr_res = compute_dsr(matrix["5_full_pro_all_three"], all_sr)
    pbo_res = compute_cscv_pbo(matrix, n_blocks=10)

    out = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "audited_champion": "5_full_pro_all_three (Weekly MTF + 60d AVWAP + 2.5x ATR Trailing)",
        "DSR_bailey_lopez_de_prado_2014": dsr_res,
        "PBO_cscv_2017": pbo_res,
    }
    with open("overfitting_audit_results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
