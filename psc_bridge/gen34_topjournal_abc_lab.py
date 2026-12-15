# -*- coding: utf-8 -*-
"""
================================================================================
🧪 Gen 34 頂刊三大實證紅隊實驗室 (A: 波動率控倉 | B: 熊市煞車+品質濾網 | C: 零遺產退休滑行軌道)
================================================================================
嚴守最高紅線：
  - 強扣真實複委託手續費 (-0.25% 單邊 / -0.50% 來回)
  - 真實 ^IRX (13週美國國庫券) 作為現金 / SGOV 停泊日息
  - 20 年完整實測 (2007–2026) + Bailey & López de Prado (2014/2017) DSR & 252組 CSCV PBO
  - 不夠強就直接憲法退貨，絕不造假美化！
================================================================================
"""
import itertools
import json
import math
import os
import random
import statistics
import sys
from datetime import datetime
from typing import Any, Dict, List, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import overfitting_audit_dsr_pbo as oa
import redteam_20y_study as rt
import tech_upgrade_20y_test as tu

ONE_WAY_FEE = 0.0025  # 0.25% single-side (-0.50% round-trip)
OUTPUT_JSON = os.path.join(BASE_DIR, "gen34_abc_results.json")


def calc_metrics_from_daily(daily_net: List[float], daily_rf: List[float], n_trials: int = 12) -> Dict[str, Any]:
    """統一計算 CAGR, MDD, Sharpe, Calmar, Sortino, PSR, DSR(N=n_trials)。"""
    n = len(daily_net)
    if n < 252:
        return {}
    eq = 1.0
    peak = 1.0
    mdd = 0.0
    for r in daily_net:
        eq *= (1.0 + r)
        if eq > peak:
            peak = eq
        dd = (eq / peak) - 1.0
        if dd < mdd:
            mdd = dd

    years = n / 252.0
    cagr = (eq ** (1.0 / years)) - 1.0
    excess = [r - rf for r, rf in zip(daily_net, daily_rf)]
    mean_ex = sum(excess) / n
    sd_ex = statistics.stdev(excess) if n > 1 else 1e-9
    sr_daily = mean_ex / sd_ex if sd_ex > 0 else 0.0
    sharpe = sr_daily * math.sqrt(252.0)

    downside = [min(0.0, x) for x in excess]
    down_sd = math.sqrt(sum(d * d for d in downside) / n)
    sortino = (mean_ex / down_sd * math.sqrt(252.0)) if down_sd > 0 else 0.0
    calmar = cagr / abs(mdd) if mdd < 0 else 0.0

    # Skewness & Kurtosis for PSR / DSR (Bailey & López de Prado 2014)
    m3 = sum(((x - mean_ex) / sd_ex) ** 3 for x in excess) / n if sd_ex > 0 else 0.0
    m4 = sum(((x - mean_ex) / sd_ex) ** 4 for x in excess) / n if sd_ex > 0 else 3.0

    denom = math.sqrt(max(1e-12, 1.0 - m3 * sr_daily + ((m4 - 1.0) / 4.0) * (sr_daily ** 2)))
    psr = oa.norm_cdf((sr_daily * math.sqrt(n - 1)) / denom) * 100.0

    # Expected max SR under N independent trials (approx with cross-trial var ~ 0.02 daily^2 scaled)
    euler = oa.EULER_GAMMA
    z1 = oa.norm_ppf(1.0 - 1.0 / max(2, n_trials))
    z2 = oa.norm_ppf(1.0 - 1.0 / (max(2, n_trials) * math.e))
    sr_std_trials = 0.015  # conservative daily SR std across trials (~0.24 annualized)
    sr_star = sr_std_trials * ((1.0 - euler) * z1 + euler * z2)
    dsr = oa.norm_cdf(((sr_daily - sr_star) * math.sqrt(n - 1)) / denom) * 100.0

    return {
        "cagr_pct": round(cagr * 100.0, 2),
        "total_mult": round(eq, 2),
        "mdd_pct": round(mdd * 100.0, 2),
        "sharpe": round(sharpe, 3),
        "sortino": round(sortino, 3),
        "calmar": round(calmar, 3),
        "psr_pct": round(psr, 2),
        "dsr_pct": round(dsr, 2),
        "years": round(years, 2),
    }


def compute_cscv_pbo(series_matrix: List[List[float]], s_blocks: int = 10) -> float:
    """Bailey et al. (2017 JCF) 252組 CSCV PBO。"""
    n_strats = len(series_matrix)
    n_obs = min(len(s) for s in series_matrix)
    block_len = n_obs // s_blocks
    blocks = []
    for b in range(s_blocks):
        st = b * block_len
        ed = st + block_len
        blocks.append([s[st:ed] for s in series_matrix])

    combos = list(itertools.combinations(range(s_blocks), s_blocks // 2))
    under_med = 0
    for is_idx in combos:
        oos_idx = [i for i in range(s_blocks) if i not in is_idx]
        is_srs = []
        oos_srs = []
        for k in range(n_strats):
            is_r = [x for b in is_idx for x in blocks[b][k]]
            oos_r = [x for b in oos_idx for x in blocks[b][k]]
            is_sd = statistics.stdev(is_r) if len(is_r) > 1 else 1e-9
            oos_sd = statistics.stdev(oos_r) if len(oos_r) > 1 else 1e-9
            is_srs.append((sum(is_r) / len(is_r)) / is_sd if is_sd > 0 else 0.0)
            oos_srs.append((sum(oos_r) / len(oos_r)) / oos_sd if oos_sd > 0 else 0.0)
        best_is = max(range(n_strats), key=lambda k: is_srs[k])
        rank_oos = sum(1 for v in oos_srs if v < oos_srs[best_is])
        if (rank_oos + 0.5) / n_strats <= 0.5:
            under_med += 1
    return round((under_med / len(combos)) * 100.0, 2)


# ==============================================================================
# 🅰️ 實驗 A：Moreira & Muir (2017 JF) + Cederburg (2020 JFE) 波動率動態控倉
# ==============================================================================
def run_experiment_a(dates, spy_close, gld_close, irx_daily):
    print("\n[實驗 A] 正在跑 20 年核心波動率動態控倉實測 (Moreira & Muir 2017 + Cederburg 2020)...")
    spy_r = {}
    gld_r = {}
    for i in range(1, len(dates)):
        d0, d1 = dates[i - 1], dates[i]
        if d0 in spy_close and d1 in spy_close and spy_close[d0] > 0:
            spy_r[d1] = spy_close[d1] / spy_close[d0] - 1.0
        if d0 in gld_close and d1 in gld_close and gld_close[d0] > 0:
            gld_r[d1] = gld_close[d1] / gld_close[d0] - 1.0

    valid_dates = [d for d in dates if d in spy_r and d in gld_r]
    # Precompute 22-day realized vol of SPY
    rv22 = {}
    for i in range(22, len(valid_dates)):
        win = [spy_r[valid_dates[j]] for j in range(i - 22, i)]
        rv22[valid_dates[i]] = max(0.06, statistics.stdev(win) * math.sqrt(252.0))

    eval_dates = [d for d in valid_dates if d in rv22]
    rf_series = [irx_daily.get(d, 0.0) for d in eval_dates]

    # 1. SPY Buy & Hold
    bh_net = [spy_r[d] for d in eval_dates]
    bh_net[0] -= ONE_WAY_FEE

    # 2. Core 60% SPY + 15% GLD + 25% SGOV (Annual Rebalance)
    core_net = []
    w_s, w_g, w_c = 0.60, 0.15, 0.25
    cur_s, cur_g, cur_c = w_s, w_g, w_c
    last_year = eval_dates[0][:4]
    for i, d in enumerate(eval_dates):
        fee = ONE_WAY_FEE * (w_s + w_g) if i == 0 else 0.0
        if d[:4] != last_year:
            last_year = d[:4]
            tot = cur_s + cur_g + cur_c
            cur_s, cur_g, cur_c = cur_s / tot, cur_g / tot, cur_c / tot
            turnover = abs(w_s - cur_s) + abs(w_g - cur_g)
            fee += turnover * ONE_WAY_FEE
            cur_s, cur_g, cur_c = w_s, w_g, w_c
        rf = irx_daily.get(d, 0.0)
        r = cur_s * spy_r[d] + cur_g * gld_r[d] + cur_c * rf - fee
        core_net.append(r)
        # drift
        ns = cur_s * (1.0 + spy_r[d])
        ng = cur_g * (1.0 + gld_r[d])
        nc = cur_c * (1.0 + rf)
        tot = ns + ng + nc
        cur_s, cur_g, cur_c = ns / tot, ng / tot, nc / tot

    # 3. A1: Pure Moreira-Muir 2017 (No-Leverage Cap 1.0x, Monthly Variance Scaling on SPY)
    a1_net = []
    w_eq = 0.85
    last_m = ""
    a1_trades = 0
    for i, d in enumerate(eval_dates):
        fee = 0.0
        ym = d[:7]
        if ym != last_m:
            last_m = ym
            target_w = min(1.0, (0.15 / rv22[d]) ** 2)
            fee = abs(target_w - (0.0 if i == 0 else w_eq)) * ONE_WAY_FEE
            if abs(target_w - w_eq) > 0.01:
                a1_trades += 1
            w_eq = target_w
        rf = irx_daily.get(d, 0.0)
        a1_net.append(w_eq * spy_r[d] + (1.0 - w_eq) * rf - fee)

    # 4. A2: Cederburg 2020 防呆版 (Linear Vol Target 15%, Cap 0.85x + 15% GLD + ±15% Deadband 省複委託費)
    a2_net = []
    w_eq = 0.60
    w_gld = 0.15
    last_m = ""
    a2_trades = 0
    for i, d in enumerate(eval_dates):
        fee = 0.0
        ym = d[:7]
        if ym != last_m:
            last_m = ym
            raw_target = min(0.85, 0.85 * (0.15 / rv22[d]))
            if i == 0:
                fee = (raw_target + w_gld) * ONE_WAY_FEE
                w_eq = raw_target
            elif abs(raw_target - w_eq) >= 0.15:
                fee = abs(raw_target - w_eq) * ONE_WAY_FEE
                w_eq = raw_target
                a2_trades += 1
        rf = irx_daily.get(d, 0.0)
        w_cash = max(0.0, 1.0 - w_eq - w_gld)
        a2_net.append(w_eq * spy_r[d] + w_gld * gld_r[d] + w_cash * rf - fee)

    # 5. A3: 84萬美金分批進場 20年滾動 5年窗口 (Lump Sum vs 6M DCA vs Vol-Managed 6M Entry)
    win_len = 252 * 5
    step = 21
    ls_5y, dca_5y, vm_5y = [], [], []
    ls_dd, dca_dd, vm_dd = [], [], []
    for st in range(0, len(eval_dates) - win_len, step):
        seg = eval_dates[st : st + win_len]
        # Lump Sum (80% SPY + 20% GLD)
        eq_l, pk_l, dd_l = 1.0 - ONE_WAY_FEE, 1.0, 0.0
        # 6M Equal DCA (each month deploy 1/6 into 80% SPY + 20% GLD, rest in SGOV)
        eq_d, pk_d, dd_d, inv_d = 1.0, 1.0, 0.0, 0.0
        # Vol-Managed Entry (deploy faster when RV22 < 18%, slower when RV22 >= 22%)
        eq_v, pk_v, dd_v, inv_v = 1.0, 1.0, 0.0, 0.0
        for idx, d in enumerate(seg):
            r_port = 0.80 * spy_r[d] + 0.20 * gld_r[d]
            rf = irx_daily.get(d, 0.0)
            # LS
            eq_l *= (1.0 + r_port)
            pk_l = max(pk_l, eq_l)
            dd_l = min(dd_l, eq_l / pk_l - 1.0)
            # DCA
            fee_d = 0.0
            if idx % 21 == 0 and inv_d < 0.999:
                add_w = min(1.0 - inv_d, 1.0 / 6.0)
                inv_d += add_w
                fee_d = add_w * ONE_WAY_FEE
            eq_d *= (1.0 + inv_d * r_port + (1.0 - inv_d) * rf - fee_d)
            pk_d = max(pk_d, eq_d)
            dd_d = min(dd_d, eq_d / pk_d - 1.0)
            # Vol-Managed Entry
            fee_v = 0.0
            if idx % 21 == 0 and inv_v < 0.999:
                step_w = 0.25 if rv22[d] < 0.16 else (0.167 if rv22[d] < 0.22 else 0.06)
                add_w = min(1.0 - inv_v, step_w)
                inv_v += add_w
                fee_v = add_w * ONE_WAY_FEE
            eq_v *= (1.0 + inv_v * r_port + (1.0 - inv_v) * rf - fee_v)
            pk_v = max(pk_v, eq_v)
            dd_v = min(dd_v, eq_v / pk_v - 1.0)
        ls_5y.append((eq_l ** 0.2 - 1.0) * 100.0)
        dca_5y.append((eq_d ** 0.2 - 1.0) * 100.0)
        vm_5y.append((eq_v ** 0.2 - 1.0) * 100.0)
        ls_dd.append(dd_l * 100.0)
        dca_dd.append(dd_d * 100.0)
        vm_dd.append(dd_v * 100.0)

    def summarize_5y(cagrs, dds):
        sc = sorted(cagrs)
        sd = sorted(dds)
        return {
            "median_cagr_pct": round(statistics.median(sc), 2),
            "win_rate_5y_pct": round(sum(1 for x in sc if x > 0) / len(sc) * 100.0, 2),
            "worst5_mdd_pct": round(sd[max(0, int(len(sd) * 0.05))], 2),
        }

    return {
        "SPY_BuyHold": calc_metrics_from_daily(bh_net, rf_series, n_trials=4),
        "Core_60SPY_15GLD_25SGOV_Annual": calc_metrics_from_daily(core_net, rf_series, n_trials=4),
        "A1_MoreiraMuir2017_Cap1x": {**calc_metrics_from_daily(a1_net, rf_series, n_trials=4), "rebalance_trades": a1_trades},
        "A2_Cederburg2020_Linear_Deadband15_GLD": {**calc_metrics_from_daily(a2_net, rf_series, n_trials=4), "rebalance_trades": a2_trades},
        "Entry_Comparison_5Y_Rolling": {
            "LumpSum_80SPY_20GLD": summarize_5y(ls_5y, ls_dd),
            "DCA_6Months_Equal": summarize_5y(dca_5y, dca_dd),
            "VolManaged_Dynamic_Entry": summarize_5y(vm_5y, vm_dd),
        },
    }


# ==============================================================================
# 🅱️ 實驗 B：Gen 32 vs Gen 34 (DM2016 熊市煞車 + QMJ/Novy-Marx 品質濾網)
# ==============================================================================
def run_satellite_variant(
    dates: List[str],
    spy_ind: Dict[str, Dict[str, float]],
    ind_map: Dict[str, Dict[str, Dict[str, float]]],
    irx_daily: Dict[str, float],
    bear_brake_map: Dict[str, float],
    quality_pass_map: Dict[str, Dict[str, bool]],
    use_dm_brake: bool = False,
    use_quality_filter: bool = False,
) -> Tuple[List[float], List[float]]:
    """回傳 (daily_net_returns, daily_rf_returns)。"""
    max_slots = 4
    base_slot_w = 1.0 / max_slots
    holdings: Dict[str, Dict[str, float]] = {}
    daily_net: List[float] = []
    daily_rf: List[float] = []

    for idx in range(1, len(dates)):
        dt = dates[idx]
        if dt not in spy_ind:
            continue
        rf_d = irx_daily.get(dt, 0.0)
        scale = bear_brake_map.get(dt, 1.0) if use_dm_brake else 1.0
        eff_slot_w = base_slot_w * scale

        invested_w = sum(h["w"] for h in holdings.values())
        port_r = max(0.0, 1.0 - invested_w) * rf_d
        fee_today = 0.0
        to_exit = []

        for sym, h in list(holdings.items()):
            rec = ind_map.get(sym, {}).get(dt)
            if not rec:
                continue
            p_now = rec["close"]
            if h["prev_close"] > 0:
                port_r += h["w"] * (p_now / h["prev_close"] - 1.0)
            h["prev_close"] = p_now
            if p_now > h["peak"]:
                h["peak"] = p_now
            atr = rec.get("atr14") or (p_now * 0.02)
            chandelier = max(h["peak"] - 2.5 * atr, h["entry"] * 0.90)
            if p_now <= chandelier or p_now < rec["ma60"]:
                to_exit.append(sym)

        for sym in to_exit:
            fee_today += holdings[sym]["w"] * ONE_WAY_FEE
            del holdings[sym]

        # Open new positions every 20 trading days (exact Gen32 cadence) if slots available and scale > 0
        if idx % 20 == 0 and scale > 0.0 and len(holdings) < max_slots:
            spy_r20 = spy_ind[dt]["ret20"]
            cands = []
            for sym, smap in ind_map.items():
                if sym in holdings or dt not in smap:
                    continue
                rec = smap[dt]
                p_now = rec["close"]
                bias = (p_now - rec["ma60"]) / rec["ma60"] if rec["ma60"] > 0 else 9.0
                rs = rec["ret20"] - spy_r20
                if not (
                    p_now > rec["ma60"]
                    and bias <= 0.15
                    and rs >= 0.0
                    and p_now > rec["ma100"]
                    and rec["ma100_up"] > 0.5
                    and p_now > rec["avwap60"]
                ):
                    continue
                if use_quality_filter and not quality_pass_map.get(dt, {}).get(sym, False):
                    continue
                cands.append((rs, sym, p_now))
            cands.sort(reverse=True)
            for _, sym, p_entry in cands:
                if len(holdings) >= max_slots:
                    break
                holdings[sym] = {
                    "entry": p_entry,
                    "peak": p_entry,
                    "prev_close": p_entry,
                    "w": eff_slot_w,
                }
                fee_today += eff_slot_w * ONE_WAY_FEE

        daily_net.append(port_r - fee_today)
        daily_rf.append(rf_d)

    return daily_net, daily_rf


def run_experiment_b(dates, spy_raw, spy_ind, raw_map, ind_map, irx_daily):
    print("\n[實驗 B] 正在跑 20 年衛星倉 Gen 32 vs Gen 34 (DM2016 熊市煞車 + QMJ/Novy-Marx 品質濾網 + 252組 PBO)...")
    # 1. Precompute Daniel & Moskowitz (2016 JFE) Bear Flag I_B (24M SPY return < 0) x Realized Vol
    spy_closes = [r["close"] for r in spy_raw]
    spy_dates = [r["date"] for r in spy_raw]
    spy_ret_d = [0.0] + [(spy_closes[i] / spy_closes[i - 1] - 1.0) for i in range(1, len(spy_closes))]
    bear_brake_map: Dict[str, float] = {}
    for i in range(len(spy_dates)):
        dt = spy_dates[i]
        if i < 504:
            bear_brake_map[dt] = 1.0
            continue
        ret_24m = spy_closes[i] / spy_closes[i - 504] - 1.0
        vol_20d = statistics.stdev(spy_ret_d[i - 20 : i]) * math.sqrt(252.0)
        if ret_24m < 0.0 and vol_20d > 0.22:
            bear_brake_map[dt] = 0.0   # DM2016 熊市高波動動能崩盤禁區：暫停新倉
        elif ret_24m < 0.0 or vol_20d > 0.25:
            bear_brake_map[dt] = 0.5   # 減半防守
        else:
            bear_brake_map[dt] = 1.0

    # 2. Precompute Stage 0 Quality Proxy (No-Lookahead: 12M-1M positive trend + bottom 75% downside vol)
    stock_q_metrics: Dict[str, Dict[str, Tuple[float, float]]] = {}
    for sym, rows in raw_map.items():
        closes = [r["close"] for r in rows]
        rets = [0.0] + [(closes[i] / closes[i - 1] - 1.0) if closes[i - 1] > 0 else 0.0 for i in range(1, len(closes))]
        smap = {}
        for i in range(252, len(rows)):
            dt = rows[i]["date"]
            # Quality proxy: 12M-1M return stability (profitability momentum) & 60d downside semideviation (safety)
            ret_12_1 = (closes[i - 21] / closes[i - 252] - 1.0) if closes[i - 252] > 0 else 0.0
            win60 = rets[i - 60 : i]
            neg = [min(0.0, x) for x in win60]
            dvol = math.sqrt(sum(x * x for x in neg) / 60.0) * math.sqrt(252.0)
            smap[dt] = (ret_12_1, dvol)
        stock_q_metrics[sym] = smap

    quality_pass_map: Dict[str, Dict[str, bool]] = {}
    for dt in dates:
        dvols = [(stock_q_metrics[s][dt][1], s) for s in stock_q_metrics if dt in stock_q_metrics[s]]
        if not dvols:
            continue
        dvols.sort()
        cut_idx = max(1, int(len(dvols) * 0.75))  # Kick out worst 25% high downside-vol junk
        safe_syms = {s for _, s in dvols[:cut_idx]}
        quality_pass_map[dt] = {
            s: (s in safe_syms and stock_q_metrics[s][dt][0] > 0.0)
            for s in stock_q_metrics
            if dt in stock_q_metrics[s]
        }

    configs = [
        ("Gen32_Champion", False, False),
        ("Gen34_B1_DM2016_BearBrake", True, False),
        ("Gen34_B2_QualitySafety_Filter", False, True),
        ("Gen34_B3_Combined_DM_Quality", True, True),
    ]

    results = {}
    excess_matrix = []
    for name, use_dm, use_q in configs:
        d_net, d_rf = run_satellite_variant(
            dates, spy_ind, ind_map, irx_daily, bear_brake_map, quality_pass_map, use_dm, use_q
        )
        m = calc_metrics_from_daily(d_net, d_rf, n_trials=12)
        results[name] = m
        excess_matrix.append([r - rf for r, rf in zip(d_net, d_rf)])

    # Compute 252-combo CSCV PBO across the 4 satellite variants
    pbo_4 = compute_cscv_pbo(excess_matrix, s_blocks=10)
    results["CSCV_252_PBO_pct"] = pbo_4
    return results


# ==============================================================================
# 🅲 實驗 C：Pfau & Kitces (2014 JFP) 56→90 歲零遺產退休 10,000 次蒙地卡羅
# ==============================================================================
def run_experiment_c(dates, spy_close, gld_close, irx_daily):
    print("\n[實驗 C] 正在跑 10,000 次 56→90 歲零遺產退休蒙地卡羅 (Pfau & Kitces 2014 上升滑行軌道 + Bond Tent)...")
    # Build monthly real-return blocks from 20 years of actual history (subtract 2.5%/12 inflation)
    monthly_spy, monthly_gld, monthly_rf = [], [], []
    inf_m = 0.025 / 12.0
    m_dates = []
    prev_ym = ""
    for d in dates:
        if d in spy_close and d in gld_close:
            ym = d[:7]
            if ym != prev_ym:
                m_dates.append(d)
                prev_ym = ym

    for i in range(1, len(m_dates)):
        d0, d1 = m_dates[i - 1], m_dates[i]
        rs = (spy_close[d1] / spy_close[d0] - 1.0) - inf_m
        rg = (gld_close[d1] / gld_close[d0] - 1.0) - inf_m
        rrf = (irx_daily.get(d1, 0.0) * 21.0) - inf_m
        monthly_spy.append(rs)
        monthly_gld.append(rg)
        monthly_rf.append(rrf)

    n_m = len(monthly_spy)
    random.seed(20261201)
    n_sims = 10000
    block_size = 12  # 12-month block bootstrap to preserve crash serial correlation

    def simulate_glidepath(mode: str, monthly_withdraw_twd: float, init_cap_56: float = 1210000.0):
        success = 0
        end_wealths = []
        min_ruin_age = []
        for _ in range(n_sims):
            w = init_cap_56
            # Generate 34 years = 408 months (Age 56 -> 90)
            path_idx = []
            while len(path_idx) < 408:
                st = random.randint(0, n_m - block_size)
                path_idx.extend(range(st, st + block_size))
            path_idx = path_idx[:408]

            ruined = False
            for m in range(408):
                age = 56.0 + m / 12.0
                idx = path_idx[m]
                if mode == "Static_60_40":
                    w_eq, w_gld = 0.60, 0.15
                elif mode == "Declining_60_to_30":
                    if age < 65:
                        w_eq, w_gld = 0.60, 0.15
                    else:
                        prog = (age - 65.0) / 25.0
                        w_eq = 0.60 - 0.30 * prog
                        w_gld = 0.15
                else:  # Pfau_Kitces_Rising_BondTent
                    if age < 60:
                        w_eq, w_gld = 0.65, 0.15  # 56-60 累積期
                    elif age < 65:
                        # 60-65 建置 SGOV 債券帳篷：股比從 65% 平滑降到 35%
                        prog = (age - 60.0) / 5.0
                        w_eq = 0.65 - 0.30 * prog
                        w_gld = 0.15
                    else:
                        # 65-90 上升滑行軌道：隨提領 SGOV，股比從 35% 緩步升至 70%
                        prog = (age - 65.0) / 25.0
                        w_eq = 0.35 + 0.35 * prog
                        w_gld = 0.15

                w_cash = max(0.0, 1.0 - w_eq - w_gld)
                r = w_eq * monthly_spy[idx] + w_gld * monthly_gld[idx] + w_cash * monthly_rf[idx]
                w *= (1.0 + r)
                if age >= 65.0:
                    w -= monthly_withdraw_twd
                if w <= 0:
                    ruined = True
                    min_ruin_age.append(round(age, 1))
                    w = 0.0
                    break
            if not ruined:
                success += 1
            end_wealths.append(w)

        end_wealths.sort()
        return {
            "success_rate_to_90_pct": round(success / n_sims * 100.0, 2),
            "median_age90_wealth_万": round(statistics.median(end_wealths) / 10000.0, 1),
            "worst5_age90_wealth_万": round(end_wealths[int(n_sims * 0.05)] / 10000.0, 1),
            "avg_ruin_age_if_failed": round(sum(min_ruin_age) / len(min_ruin_age), 1) if min_ruin_age else None,
        }

    out = {}
    for label, wd in [("Scenario1_Withdraw_1万_per_month", 10000.0), ("Scenario2_Stress_Withdraw_2万_per_month", 20000.0)]:
        out[label] = {
            "Static_60_40": simulate_glidepath("Static_60_40", wd),
            "Declining_60_to_30": simulate_glidepath("Declining_60_to_30", wd),
            "Pfau_Kitces_Rising_BondTent": simulate_glidepath("Pfau_Kitces_Rising_BondTent", wd),
        }
    return out


def main():
    print("=" * 72)
    print("🧪 Gen 34 頂刊三大紅隊實驗室啟動 (A + B + C 全套實測)")
    print("=" * 72)

    # Fetch 20Y data using the exact same verified pipeline as Gen 32/33
    spy_raw = tu.fetch_yahoo_ohlcv("SPY", "20y")
    gld_raw = tu.fetch_yahoo_ohlcv("GLD", "20y")
    spy_ind = tu.precompute_indicators(spy_raw)
    dates = [x["date"] for x in spy_raw]

    irx_raw = dict(rt.fetch_yahoo_adjclose("^IRX", "20y"))
    irx_daily: Dict[str, float] = {}
    last_r = 4.5
    for d in dates:
        if d in irx_raw:
            last_r = max(0.0, min(10.0, irx_raw[d]))
        irx_daily[d] = (last_r / 100.0) / 252.0

    spy_close = {r["date"]: r["close"] for r in spy_raw}
    gld_close = {r["date"]: r["close"] for r in gld_raw}

    # Universe for satellite test (exact same as Gen 32/33: rt.UNIVERSE_20Y)
    raw_map: Dict[str, List[Dict[str, Any]]] = {}
    ind_map: Dict[str, Dict[str, Dict[str, float]]] = {}
    for sym in rt.UNIVERSE_20Y:
        if sym == "SPY":
            continue
        rows = tu.fetch_yahoo_ohlcv(sym, "20y")
        if len(rows) >= 2000:
            raw_map[sym] = rows
            ind_map[sym] = tu.precompute_indicators(rows)

    res_a = run_experiment_a(dates, spy_close, gld_close, irx_daily)
    res_b = run_experiment_b(dates, spy_raw, spy_ind, raw_map, ind_map, irx_daily)
    res_c = run_experiment_c(dates, spy_close, gld_close, irx_daily)

    final = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "experiment_A_vol_managed": res_a,
        "experiment_B_satellite_gen34": res_b,
        "experiment_C_retirement_glidepath": res_c,
    }
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(final, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 72)
    print(json.dumps(final, ensure_ascii=False, indent=2))
    print(f"\n[OK] 結果已存入 {OUTPUT_JSON}")


if __name__ == "__main__":
    main()
