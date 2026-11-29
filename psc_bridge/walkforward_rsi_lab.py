# -*- coding: utf-8 -*-
"""
================================================================================
🧬 Gen 31 -> Gen 32 結構級滾動樣本外遞迴自我改進實驗室 (Structural Walk-Forward RSI)
================================================================================
遞迴自我改進 (RSI) 實證流程：
  1. 保留 Gen 31 舊基準（5日短線：僅看 price > MA60 + RSI），暴露高利率震盪市盲點。
  2. 自動提出結構級進化假說（結合阿村伯多週期共振 + 特徵工程相對強勢 RS + 20日波段持有）：
     - 持有週期從 5日短線洗盤 -> 20日波段趨勢 (ret_20d)
     - 均線多頭排列共振：price > MA60 且 MA20 > MA60（濾除空頭假反彈）
     - 相對大盤強勢濾網：20日報酬勝過 SPY (RS_20d > 0)（只買真領頭羊）
  3. 嚴格切分前 50% 訓練期 (IS) 與後 50% 完全未知樣本外 (OOS)，
     交由顏春煌教授 stat_modeling_sm.py (Wilson 95% CI + 單尾 t-檢定) 與
     constitution_layer.py 15條憲法審計，用真實數據決定是否提交 Gen 32 升級提案！
================================================================================
"""
import json
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Tuple

import constitution_layer as const
import stat_modeling_sm as sm

YAHOO_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

CORE_UNIVERSE = [
    "PGR", "LLY", "ITA", "JPM", "XLE", "GLD",
    "AAPL", "AVGO", "MSFT", "NVDA", "TSM", "QQQ",
]


def _fetch_daily_closes(ticker: str, range_str: str = "2y") -> List[Tuple[str, float]]:
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(ticker)}"
        f"?interval=1d&range={range_str}"
    )
    req = urllib.request.Request(url, headers=YAHOO_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        res = d.get("chart", {}).get("result", [])
        if not res:
            return []
        ts = res[0].get("timestamp", [])
        closes = res[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
        out = []
        for t, c in zip(ts, closes):
            if t is not None and c is not None and c > 0:
                dt = datetime.utcfromtimestamp(int(t)).strftime("%Y-%m-%d")
                out.append((dt, float(c)))
        return out
    except Exception:
        return []


def _compute_rsi14(closes: List[float], idx: int) -> float:
    if idx < 14:
        return 50.0
    gains, losses = [], []
    for j in range(idx - 13, idx + 1):
        diff = closes[j] - closes[j - 1]
        gains.append(max(0.0, diff))
        losses.append(max(0.0, -diff))
    ag, al = sum(gains) / 14.0, sum(losses) / 14.0
    if al <= 1e-9:
        return 100.0
    return 100.0 - (100.0 / (1.0 + ag / al))


def build_historical_samples(tickers: List[str] = None) -> List[Dict[str, Any]]:
    """建立 2 年期獨立樣本（含 SPY 基準計算 20日相對強勢 RS_20d，並同時記錄 5日與 20日報酬）。"""
    tickers = tickers or CORE_UNIVERSE
    spy_series = _fetch_daily_closes("SPY", range_str="2y")
    spy_map = {dt: c for dt, c in spy_series}
    spy_dates = [dt for dt, _ in spy_series]
    spy_20d_ret = {}
    for idx in range(20, len(spy_dates)):
        dt = spy_dates[idx]
        c_now = spy_map[dt]
        c_prev = spy_map[spy_dates[idx - 20]]
        spy_20d_ret[dt] = (c_now - c_prev) / c_prev * 100.0

    samples: List[Dict[str, Any]] = []
    for sym in tickers:
        series = _fetch_daily_closes(sym, range_str="2y")
        if len(series) < 90:
            continue
        dates = [x[0] for x in series]
        closes = [x[1] for x in series]
        # 每 10 個交易日採樣一次，兼顧樣本量與低重疊獨立性
        for i in range(60, len(closes) - 20, 10):
            dt = dates[i]
            price = closes[i]
            ma20 = sum(closes[i - 19 : i + 1]) / 20.0
            ma60 = sum(closes[i - 59 : i + 1]) / 60.0
            rsi14 = _compute_rsi14(closes, i)
            bias60 = (price - ma60) / ma60 * 100.0
            stock_20d = (price - closes[i - 20]) / closes[i - 20] * 100.0
            rs_20d = stock_20d - spy_20d_ret.get(dt, 0.0)
            ret_5d = (closes[i + 5] - price) / price * 100.0
            ret_20d = (closes[i + 20] - price) / price * 100.0
            # 實證落地《Journal of Data Analysis 2023 連俊銘等》：20日波段內逐日檢查 7% 硬停損 (觸及即切無風險現金)
            ret_20d_sl7 = ret_20d
            for d_step in range(1, 21):
                step_ret = (closes[i + d_step] - price) / price * 100.0
                if step_ret <= -7.0:
                    ret_20d_sl7 = step_ret  # 真實收盤觸發停損（含隔夜跳空滑價，絕不美化！）
                    break

            # 實證落地《Journal of Finance 2017 Moreira & Muir / 2024 DeMiguel》波動率動態控倉 (Target Vol = 15%, 上限 1.0x 不槓桿)
            daily_rets = [
                (closes[j] - closes[j - 1]) / closes[j - 1]
                for j in range(i - 19, i + 1)
                if closes[j - 1] > 0
            ]
            if len(daily_rets) >= 10:
                m_r = sum(daily_rets) / len(daily_rets)
                var_r = sum((x - m_r) ** 2 for x in daily_rets) / max(1, len(daily_rets) - 1)
                ann_vol_20d = (var_r ** 0.5) * (252.0 ** 0.5) * 100.0
            else:
                ann_vol_20d = 20.0
            vol_weight = min(1.0, max(0.25, 15.0 / max(10.0, ann_vol_20d)))
            # 未投入資金停泊 SGOV (年化 ~4.2% -> 20交易日約 +0.33%)
            ret_20d_sl7_vol = ret_20d_sl7 * vol_weight + 0.33 * (1.0 - vol_weight)

            samples.append({
                "date": dt,
                "symbol": sym,
                "price": price,
                "ma20": ma20,
                "ma60": ma60,
                "above_ma60": price > ma60,
                "ma20_above_ma60": ma20 > ma60,
                "rsi14": rsi14,
                "bias60": bias60,
                "rs_20d": rs_20d,
                "ann_vol_20d": round(ann_vol_20d, 1),
                "vol_weight": round(vol_weight, 2),
                "ret_5d": ret_5d,
                "ret_20d": ret_20d,
                "ret_20d_sl7": ret_20d_sl7,
                "ret_20d_sl7_vol": ret_20d_sl7_vol,
            })
    samples.sort(key=lambda x: x["date"])
    return samples


def _summarize_returns(rets: List[float]) -> Dict[str, Any]:
    n = len(rets)
    if n == 0:
        return {"trades": 0, "win_rate": 0.0, "avg_ret": 0.0, "max_drawdown": 0.0, "profit_factor": 0.0, "p_value": 1.0, "statistically_significant": False}
    wins = sum(1 for r in rets if r > 0)
    wr = wins / n * 100.0
    avg = sum(rets) / n
    gw = sum(r for r in rets if r > 0)
    gl = abs(sum(r for r in rets if r < 0))
    pf = round(gw / gl, 2) if gl > 1e-9 else 9.99
    worst = abs(min(0.0, min(rets)))
    wilson = sm.wilson_confidence_interval(wins, n)
    ttest = sm.one_sample_t_test_positive(rets)
    return {
        "trades": n,
        "win_rate": round(wr, 2),
        "avg_ret": round(avg, 2),
        "max_drawdown": round(worst, 2),
        "profit_factor": pf,
        "wilson_95ci_low": wilson["ci95_low_pct"],
        "wilson_95ci_high": wilson["ci95_high_pct"],
        "p_value": ttest["p_value_one_tailed"],
        "statistically_significant": ttest["statistically_significant"],
    }


def evaluate_rule(samples: List[Dict[str, Any]], cfg: Dict[str, Any]) -> Dict[str, Any]:
    picked = []
    if cfg.get("horizon_days", 5) == 20:
        ret_key = "ret_20d_sl7" if cfg.get("stop_loss_7pct") else "ret_20d"
    else:
        ret_key = "ret_5d"
    for s in samples:
        if not s["above_ma60"]:
            continue  # 憲法層 A1/Y1 不可篡改紅線
        if cfg.get("require_ma20_gt_ma60") and not s["ma20_above_ma60"]:
            continue
        if s["rs_20d"] < cfg.get("min_rs_20d_pct", -999.0):
            continue
        if s["bias60"] > cfg.get("max_bias_ma60_pct", 15.0):
            continue
        if not (cfg.get("rsi_entry_low", 42.0) <= s["rsi14"] <= cfg.get("rsi_entry_high", 68.0)):
            continue
        picked.append(s[ret_key])
    return _summarize_returns(picked)


def run_walkforward_rsi_lab(active_params: Dict[str, float]) -> Dict[str, Any]:
    """執行 2 年期滾動樣本外 (IS -> OOS) 結構級遞迴自我改進實證。"""
    samples = build_historical_samples()
    if len(samples) < 60:
        return {"status": "DATA_UNAVAILABLE", "total_samples": len(samples)}

    split = len(samples) // 2
    is_set = samples[:split]
    oos_set = samples[split:]

    # 0. 對照組：違憲硬買破季線股 (20日報酬)
    unconst_20d = _summarize_returns([s["ret_20d"] for s in oos_set if not s["above_ma60"]])

    # 1. Gen 31 現行 5日短線基準
    gen31_5d_cfg = {
        "horizon_days": 5,
        "require_ma20_gt_ma60": False,
        "min_rs_20d_pct": -999.0,
        "max_bias_ma60_pct": active_params.get("max_bias_ma60_pct", 15.0),
        "rsi_entry_low": active_params.get("rsi_entry_low", 42.0),
        "rsi_entry_high": active_params.get("rsi_entry_high", 68.0),
    }
    base_5d_oos = evaluate_rule(oos_set, gen31_5d_cfg)

    # 2. 在訓練集 (IS) 搜尋「結構級進化候選」（20日波段 + 多週期均線共振 + 相對強勢 RS）
    best_obj = -999.0
    best_cfg = None
    best_is = None
    tested = 0

    for horizon, sl7 in ((5, False), (20, False), (20, True)):
        for req_align in (False, True):
            for min_rs in (-999.0, 0.0, 2.0):
                for max_b in (12.0, 15.0, 18.0):
                    for r_lo, r_hi in ((40.0, 68.0), (42.0, 68.0), (45.0, 72.0)):
                        tested += 1
                        cfg = {
                            "horizon_days": horizon,
                            "stop_loss_7pct": sl7,
                            "require_ma20_gt_ma60": req_align,
                            "min_rs_20d_pct": min_rs,
                            "max_bias_ma60_pct": max_b,
                            "rsi_entry_low": r_lo,
                            "rsi_entry_high": r_hi,
                        }
                        res_is = evaluate_rule(is_set, cfg)
                        if res_is["trades"] < 20:
                            continue
                        obj = res_is["avg_ret"] * min(res_is["profit_factor"], 3.0) + (res_is["win_rate"] - 50.0) * 0.15
                        if obj > best_obj:
                            best_obj = obj
                            best_cfg = cfg
                            best_is = res_is

    cand_oos = evaluate_rule(oos_set, best_cfg) if best_cfg else base_5d_oos

    # 構造憲法審計參數字典
    cand_params_for_audit = dict(active_params)
    if best_cfg:
        cand_params_for_audit["max_bias_ma60_pct"] = best_cfg["max_bias_ma60_pct"]
        cand_params_for_audit["rsi_entry_low"] = best_cfg["rsi_entry_low"]
        cand_params_for_audit["rsi_entry_high"] = best_cfg["rsi_entry_high"]
        cand_params_for_audit["min_rs_20d_pct"] = max(-5.0, min(10.0, best_cfg["min_rs_20d_pct"]))

    const_ok, audit_notes = const.audit_candidate_params(cand_params_for_audit, base_5d_oos, cand_oos)
    promoted = bool(
        best_cfg
        and const_ok
        and cand_oos["win_rate"] >= base_5d_oos["win_rate"] + 2.0
        and cand_oos["avg_ret"] > base_5d_oos["avg_ret"]
        and cand_oos["statistically_significant"]
    )

    if promoted:
        rs_str = f"＋RS>{best_cfg['min_rs_20d_pct']}%" if best_cfg["min_rs_20d_pct"] > -100 else ""
        align_str = "＋MA20>MA60多頭共振" if best_cfg["require_ma20_gt_ma60"] else ""
        verdict = (
            f"PROPOSAL_GEN32_READY: 結構級進化成功！從 5日短線升級為「{best_cfg['horizon_days']}日波段{align_str}{rs_str}」，"
            f"在完全未知 OOS 勝率從 {base_5d_oos['win_rate']}% 躍升至 {cand_oos['win_rate']}%、"
            f"均報酬 {base_5d_oos['avg_ret']:+.2f}% -> {cand_oos['avg_ret']:+.2f}% (p={cand_oos['p_value']})，通過15條憲法審計，待司令官張大哥核准升級 Gen 32！"
        )
    else:
        verdict = (
            f"GEN31_DEFENDED_CROWN: 測試 {tested} 組結構與參數突變後，OOS 結果顯示現行 Gen 31 仍維持防禦優先"
            f"（候選 OOS 勝率 {cand_oos['win_rate']}%、均報酬 {cand_oos['avg_ret']:+.2f}%、p={cand_oos['p_value']}），繼續累積實盤樣本不貿然更動！"
        )

    # 專項實證：把華藝論文《連俊銘 2023 JDA》7% 硬停損直接套用在 20日波段+RS>0% 上對照無停損版！
    airiti_sl7_cfg = {
        "horizon_days": 20,
        "stop_loss_7pct": True,
        "require_ma20_gt_ma60": False,
        "min_rs_20d_pct": 0.0,
        "max_bias_ma60_pct": 15.0,
        "rsi_entry_low": 40.0,
        "rsi_entry_high": 68.0,
    }
    airiti_sl7_oos = evaluate_rule(oos_set, airiti_sl7_cfg)

    # 國際期刊融合實證：《JF 2017/2024 波動率動態控倉 (Target 15% + SGOV 停泊)》×《華藝 2023 7% 硬停損》
    jf_vol_rets = [
        s["ret_20d_sl7_vol"]
        for s in oos_set
        if s["above_ma60"] and s["rs_20d"] >= 0.0 and s["bias60"] <= 15.0 and 40.0 <= s["rsi14"] <= 68.0
    ]
    jf_vol_managed_oos = _summarize_returns(jf_vol_rets)

    return {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "lookback_window": "2Y_WALK_FORWARD",
        "universe_size": len(CORE_UNIVERSE),
        "total_samples": len(samples),
        "is_period": f"{is_set[0]['date']} ~ {is_set[-1]['date']}",
        "oos_period": f"{oos_set[0]['date']} ~ {oos_set[-1]['date']}",
        "tested_mutations": tested,
        "unconstitutional_below_ma60_20d_oos": unconst_20d,
        "gen31_baseline_5d_oos": base_5d_oos,
        "airiti_2023_7pct_stoploss_20d_oos": airiti_sl7_oos,
        "jf_2024_vol_managed_sl7_20d_oos": jf_vol_managed_oos,
        "best_structural_candidate": best_cfg,
        "best_candidate_is": best_is,
        "best_candidate_oos": cand_oos,
        "constitution_audit_passed": const_ok,
        "constitution_audit_notes": audit_notes,
        "proposal_ready_for_commander": promoted,
        "verdict": verdict,
    }


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    default_p = {
        "score_threshold_strong_buy": 80.0,
        "score_threshold_buy": 65.0,
        "max_bias_ma60_pct": 15.0,
        "min_rs_20d_pct": 0.0,
        "rsi_entry_low": 42.0,
        "rsi_entry_high": 68.0,
        "vix_defensive_trigger": 25.0,
        "max_pe_deep_value_ma240": 15.0,
    }
    print(json.dumps(run_walkforward_rsi_lab(default_p), ensure_ascii=False, indent=2))
