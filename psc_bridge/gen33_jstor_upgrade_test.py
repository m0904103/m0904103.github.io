# -*- coding: utf-8 -*-
"""
================================================================================
🚀 Gen 32 vs Gen 33（空大 JSTOR 頂刊三大升級）20 年真實量價實證對決 (2007–2026)
================================================================================
老規矩：先實證、不盲改！全數扣除真實複委託手續費 (-0.25% 單邊 / -0.50% 來回) ＋ 真實 ^IRX 日息：
  1. Gen32_Champion         ：現行冠軍 (20週線 + 60日AVWAP + 2.5×ATR, 固定等權 1/4)
  2. Gen33_A_InvVol_RP      ：Kirby & Ostdiek (2012 JFQA) + Asness (2012 FAJ) 波動率反比權重 (w ∝ 1/σ)
  3. Gen33_B_Momentum_Gap   ：Simon Huang (2022 RFS) 動能斷層閘門 (>80百分位停開新倉防動能崩盤)
  4. Gen33_C_Amihud_Illiq   ：Avramov et al. (2016 JFQA) 全市場 Amihud 流動性枯竭閘門 (>80百分位停開新倉)
  5. Gen33_D_All_Combined   ：三大 JSTOR 頂刊武器合體 (波動率反比 + 動能斷層 + Amihud 流動性)
================================================================================
"""
import json
import math
import statistics
from datetime import datetime
from typing import Any, Dict, List

import overfitting_audit_dsr_pbo as oa
import redteam_20y_study as rt
import tech_upgrade_20y_test as tu

ONE_WAY_FEE = 0.0025


def precompute_gen33_features(
    dates: List[str],
    raw_map: Dict[str, List[Dict[str, Any]]],
    ind_map: Dict[str, Dict[str, Dict[str, float]]],
) -> Tuple_Any if False else Dict[str, Any]:
    """預先計算每日：各股 20日波動率 (vol20)、全市場動能斷層 (mom_gap)、全市場 Amihud 非流動性。"""
    vol20_map: Dict[str, Dict[str, float]] = {}
    amihud_stock: Dict[str, Dict[str, float]] = {}

    for sym, rows in raw_map.items():
        vmap: Dict[str, float] = {}
        amap: Dict[str, float] = {}
        closes = [r["close"] for r in rows]
        vols = [r["volume"] for r in rows]
        daily_r = [0.0] + [
            (closes[i] / closes[i - 1] - 1.0) if closes[i - 1] > 0 else 0.0
            for i in range(1, len(closes))
        ]
        amihud_d = [
            (abs(daily_r[i]) / max(1.0, closes[i] * vols[i])) * 1e9
            for i in range(len(closes))
        ]
        for i in range(25, len(rows)):
            dt = rows[i]["date"]
            win_r = daily_r[i - 19 : i + 1]
            sd = statistics.stdev(win_r) * math.sqrt(252.0) if len(win_r) > 1 else 0.20
            vmap[dt] = max(0.08, sd)
            amap[dt] = sum(amihud_d[i - 19 : i + 1]) / 20.0
        vol20_map[sym] = vmap
        amihud_stock[sym] = amap

    # 計算每日橫斷面 Momentum Gap (前3強平均20日報酬 - 後3弱平均20日報酬) 與全市場平均 Amihud
    mom_gap_by_date: Dict[str, float] = {}
    illiq_by_date: Dict[str, float] = {}
    mom_gap_hist: List[float] = []
    illiq_hist: List[float] = []
    mom_gap_high_flag: Dict[str, bool] = {}
    illiq_high_flag: Dict[str, bool] = {}

    for dt in dates:
        r20s = [ind_map[s][dt]["ret20"] for s in ind_map if dt in ind_map[s]]
        if len(r20s) >= 6:
            r20s.sort()
            gap = (sum(r20s[-3:]) / 3.0) - (sum(r20s[:3]) / 3.0)
            mom_gap_by_date[dt] = gap
            if len(mom_gap_hist) >= 120:
                s_hist = sorted(mom_gap_hist)
                p80 = s_hist[int(len(s_hist) * 0.80)]
                mom_gap_high_flag[dt] = gap > p80
            else:
                mom_gap_high_flag[dt] = False
            mom_gap_hist.append(gap)
        else:
            mom_gap_high_flag[dt] = False

        ams = [amihud_stock[s][dt] for s in amihud_stock if dt in amihud_stock[s]]
        if len(ams) >= 6:
            # 用中位數避免單一極端值扭曲
            med_am = statistics.median(ams)
            illiq_by_date[dt] = med_am
            if len(illiq_hist) >= 120:
                s_ih = sorted(illiq_hist)
                p80_i = s_ih[int(len(s_ih) * 0.80)]
                illiq_high_flag[dt] = med_am > p80_i
            else:
                illiq_high_flag[dt] = False
            illiq_hist.append(med_am)
        else:
            illiq_high_flag[dt] = False

    return {
        "vol20_map": vol20_map,
        "mom_gap_high_flag": mom_gap_high_flag,
        "illiq_high_flag": illiq_high_flag,
    }


def run_gen33_variant(
    dates: List[str],
    spy_ind: Dict[str, Dict[str, float]],
    ind_map: Dict[str, Dict[str, Dict[str, float]]],
    irx_daily_map: Dict[str, float],
    feats: Dict[str, Any],
    use_inv_vol: bool = False,
    use_mom_gap: bool = False,
    use_amihud: bool = False,
) -> Dict[str, Any]:
    max_slots = 4
    # holdings[sym] = {"entry": p, "peak": p, "prev_close": p, "weight": w}
    holdings: Dict[str, Dict[str, float]] = {}

    equity = 1.0
    peak_eq = 1.0
    max_dd = 0.0
    daily_rets: List[float] = []
    excess_rets: List[float] = []
    trades_closed = 0
    trades_won = 0
    trade_returns: List[float] = []

    vol20_map = feats["vol20_map"]
    mg_flag = feats["mom_gap_high_flag"]
    il_flag = feats["illiq_high_flag"]

    for idx in range(1, len(dates)):
        dt = dates[idx]
        if dt not in spy_ind:
            continue
        rf_d = irx_daily_map.get(dt, 0.0)
        used_w = sum(h["weight"] for h in holdings.values())
        port_r = max(0.0, 1.0 - used_w) * rf_d
        fee_today = 0.0

        to_exit = []
        for sym, h in list(holdings.items()):
            rec = ind_map.get(sym, {}).get(dt)
            if not rec:
                continue
            p_now = rec["close"]
            if h["prev_close"] > 0:
                port_r += h["weight"] * (p_now / h["prev_close"] - 1.0)
            h["prev_close"] = p_now
            if p_now > h["peak"]:
                h["peak"] = p_now
            cum_r = p_now / h["entry"] - 1.0
            if p_now <= (h["peak"] - 2.5 * rec["atr14"]) or cum_r <= -0.10:
                to_exit.append((sym, cum_r - 2 * ONE_WAY_FEE, h["weight"]))

        for sym, net_tr, w_ex in to_exit:
            del holdings[sym]
            fee_today += w_ex * ONE_WAY_FEE
            trades_closed += 1
            if net_tr > 0:
                trades_won += 1
            trade_returns.append(net_tr * 100.0)

        # 每 20 個交易日檢查進場（若觸發 2022 RFS 動能斷層或 2016 JFQA 流動性枯竭，停開新倉！）
        blocked_by_regime = (use_mom_gap and mg_flag.get(dt, False)) or (use_amihud and il_flag.get(dt, False))
        if idx % 20 == 0 and len(holdings) < max_slots and not blocked_by_regime:
            spy_r20 = spy_ind[dt]["ret20"]
            cands = []
            for sym, mp in ind_map.items():
                if sym in holdings or dt not in mp:
                    continue
                rec = mp[dt]
                p_now = rec["close"]
                bias = (p_now - rec["ma60"]) / rec["ma60"]
                rs = rec["ret20"] - spy_r20
                if (
                    p_now > rec["ma60"]
                    and bias <= 0.15
                    and rs >= 0.0
                    and p_now > rec["ma100"]
                    and rec["ma100_up"] > 0.5
                    and p_now > rec["avwap60"]
                ):
                    vol = vol20_map.get(sym, {}).get(dt, 0.25)
                    cands.append((rs, sym, p_now, vol))
            cands.sort(reverse=True)
            need = max_slots - len(holdings)
            picked = cands[:need]
            if picked:
                rem_w = max(0.0, 1.0 - sum(h["weight"] for h in holdings.values()))
                if use_inv_vol:
                    # Kirby & Ostdiek (2012) / Asness (2012): 波動率反比權重 (單檔上限 35%)
                    inv_vols = [1.0 / max(0.08, x[3]) for x in picked]
                    s_iv = sum(inv_vols)
                    raw_ws = [min(0.35, rem_w * (iv / s_iv)) for iv in inv_vols]
                else:
                    raw_ws = [min(0.25, rem_w / len(picked)) for _ in picked]
                for (_, sym, p_now, _), w_new in zip(picked, raw_ws):
                    if w_new > 0.02:
                        holdings[sym] = {"entry": p_now, "peak": p_now, "prev_close": p_now, "weight": w_new}
                        fee_today += w_new * ONE_WAY_FEE

        day_net = (1.0 - fee_today) * (1.0 + port_r) - 1.0
        equity *= (1.0 + day_net)
        if equity > peak_eq:
            peak_eq = equity
        dd = (equity - peak_eq) / peak_eq
        if dd < max_dd:
            max_dd = dd
        daily_rets.append(day_net)
        excess_rets.append(day_net - rf_d)

    years = len(daily_rets) / 252.0
    cagr = (equity ** (1.0 / years) - 1.0) * 100.0
    sr_d = oa.daily_sharpe(excess_rets)
    sharpe = sr_d * math.sqrt(252.0)
    calmar = cagr / abs(max_dd * 100.0) if abs(max_dd) > 1e-6 else 0.0
    gw = sum(r for r in trade_returns if r > 0)
    gl = abs(sum(r for r in trade_returns if r < 0))
    pf = round(gw / gl, 2) if gl > 1e-9 else 9.99

    return {
        "stats": {
            "years": round(years, 2),
            "final_multiple": round(equity, 2),
            "cagr_pct": round(cagr, 2),
            "max_drawdown_pct": round(max_dd * 100.0, 2),
            "sharpe": round(sharpe, 3),
            "calmar": round(calmar, 3),
            "trades_closed": trades_closed,
            "win_rate_pct": round(trades_won / max(1, trades_closed) * 100.0, 1),
            "profit_factor": pf,
        },
        "excess_rets": excess_rets,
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

    raw_map: Dict[str, List[Dict[str, Any]]] = {}
    ind_map: Dict[str, Dict[str, Dict[str, float]]] = {}
    for sym in rt.UNIVERSE_20Y:
        if sym == "SPY":
            continue
        raw = tu.fetch_yahoo_ohlcv(sym, "20y")
        if len(raw) >= 2000:
            raw_map[sym] = raw
            ind_map[sym] = tu.precompute_indicators(raw)

    feats = precompute_gen33_features(dates, raw_map, ind_map)

    variants = {
        "1_Gen32_Champion_EqualWt": (False, False, False),
        "2_Gen33_InvVol_RiskParity": (True, False, False),
        "3_Gen33_MomentumGap_2022RFS": (False, True, False),
        "4_Gen33_Amihud_Illiq_2016JFQA": (False, False, True),
        "5_Gen33_All_Three_Combined": (True, True, True),
    }

    runs = {
        nm: run_gen33_variant(dates, spy_ind, ind_map, irx_daily_map, feats, iv, mg, am)
        for nm, (iv, mg, am) in variants.items()
    }
    all_sr = [oa.daily_sharpe(r["excess_rets"]) for r in runs.values()]
    best_name = max(runs.keys(), key=lambda k: runs[k]["stats"]["sharpe"])
    dsr_best = oa.compute_dsr(runs[best_name]["excess_rets"], all_sr)

    out = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "winner_by_sharpe": best_name,
        "variants_20y_net_results": {k: v["stats"] for k, v in runs.items()},
        "winner_DSR_audit": dsr_best,
    }
    with open("gen33_jstor_results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
