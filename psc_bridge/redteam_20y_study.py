# -*- coding: utf-8 -*-
"""
================================================================================
🧬 Gen 32 論文級 20 年跨世代紅隊壓力測試 (2006–2026)
(20-Year Multi-Crisis Dual-Source Adversarial Red-Team Study)
================================================================================
學術嚴謹度升級（回應張大哥「5年樣本太小」之專業質疑）：
  1. 時間跨度 20 年 (2006–2026)，涵蓋 6 大總經體制與 5 次史詩股災：
     - 2008 全球金融海嘯 (GFC)
     - 2011 歐債與美債降評危機
     - 2018 Q4 聯準會縮表急殺
     - 2020 COVID 史詩熔斷 (含隔夜跳空停損真實滑價)
     - 2022 暴力升息熊市
     - 2024–2026 AI 狂潮與信貸震盪 (純未知樣本外 OOS)
  2. 雙資料源交叉驗算 (Dual-Source Verification)：
     - 主資料源：Yahoo Finance 還原除權息收盤價 (adjclose, range=20y)
     - 交叉核對源：Stooq 免費公開歷史日線 CSV（核對 SPY/QQQ/GLD/JPM 日報酬相關係數）
  3. 消除「固定 4% 現金利率」前視偏差：
     - 即時抓取 20 年美國 13 週國庫券真實殖利率 (^IRX)，
       2009–2015 與 2020–2021 零利率時代現金收益歸零，絕不灌水！
  4. 強化紅隊地雷考官（徹底粉碎倖存者偏差）：
     - 強迫混入 2008 暴跌 95% 的花旗銀行 (C)、區域銀行 (KRE)、波音 (BA)、
       英特爾 (INTC)、韓股 (EWY)、甲骨文 (ORCL)！
  5. 真實 20 年投資組合淨值曲線（Portfolio Equity Curve）：
     - 每 20 個交易日無重疊滾動再平衡，單檔上限 10% (Half-Kelly)，
       強扣 -0.50% 複委託來回成本，計算真實 20 年 CAGR、Sharpe、組合最大回撤 (MDD) 與 Calmar！
================================================================================
"""
import csv
import io
import json
import math
import statistics
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import stat_modeling_sm as sm

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

# 20 年跨世代成熟池 (2006–2026)：12 檔核心代表 + 6 檔歷史重災/地雷考官
MATURE_CORE = [
    "SPY", "QQQ", "ITA", "PGR", "LLY", "JPM",
    "XLE", "GLD", "AAPL", "MSFT", "NVDA", "TSM",
]
HISTORICAL_LOSERS = [
    "C",     # 花旗銀行：2008 金融海嘯暴跌 95%
    "KRE",   # 美國區域銀行：2008、2023 SVB、2026 United Fidelity 連環爆
    "BA",    # 波音：2019–2024 雙重墜機與債務危機
    "INTC",  # 英特爾：半導體霸主掉隊腰斬
    "EWY",   # 韓國 ETF：出口景氣循環劇烈震盪
    "ORCL",  # 甲骨文：AI 債務與估值修正考官
]
UNIVERSE_20Y = MATURE_CORE + HISTORICAL_LOSERS
ROUND_TRIP_COST_PCT = 0.50  # 真實複委託來回摩擦成本 (%)

CRISIS_WINDOWS = [
    ("2008_GFC", "2008-01-01", "2009-06-30"),
    ("2011_EURO_DEBT", "2011-05-01", "2011-12-31"),
    ("2018_Q4_QT", "2018-09-01", "2019-01-31"),
    ("2020_COVID_CRASH", "2020-02-01", "2020-05-31"),
    ("2022_RATE_BEAR", "2022-01-01", "2022-12-31"),
    ("2024_2026_OOS", "2024-01-01", "2026-12-31"),
]


def fetch_yahoo_adjclose(ticker: str, range_str: str = "20y") -> List[Tuple[str, float]]:
    """抓取 Yahoo Finance 20 年還原除權息日線 (adjclose)。"""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(ticker)}"
        f"?interval=1d&range={range_str}"
    )
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        res = d.get("chart", {}).get("result", [])
        if not res:
            return []
        ts = res[0].get("timestamp", [])
        adj = res[0].get("indicators", {}).get("adjclose", [{}])
        closes = adj[0].get("adjclose") if adj and adj[0].get("adjclose") else None
        if not closes:
            closes = res[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
        out = []
        seen = set()
        for t, c in zip(ts, closes):
            if t is not None and c is not None and c > 0:
                dt = datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%d")
                if dt not in seen:
                    seen.add(dt)
                    out.append((dt, float(c)))
        return out
    except Exception:
        return []


def fetch_stooq_closes(stooq_symbol: str) -> Dict[str, float]:
    """抓取 Stooq 免費歷史日線 CSV 作為雙源交叉驗算。"""
    url = f"https://stooq.com/q/d/l/?s={stooq_symbol}&i=d"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        out: Dict[str, float] = {}
        for row in reader:
            dt = row.get("Date")
            cl = row.get("Close")
            if dt and cl:
                try:
                    val = float(cl)
                    if val > 0:
                        out[dt] = val
                except ValueError:
                    pass
        return out
    except Exception:
        return {}


def verify_dual_source(yahoo_data: Dict[str, List[Tuple[str, float]]]) -> Dict[str, Any]:
    """比對 Yahoo vs Stooq 日報酬率相關係數，確認資料無嚴重錯價。"""
    checks = {}
    for sym in ["SPY", "QQQ", "GLD", "JPM"]:
        y_list = yahoo_data.get(sym, [])
        s_map = fetch_stooq_closes(f"{sym.lower()}.us")
        if not y_list or not s_map:
            checks[sym] = {"status": "STOOQ_UNAVAILABLE", "overlap_days": 0}
            continue
        common = [(dt, y_c, s_map[dt]) for dt, y_c in y_list if dt in s_map]
        if len(common) < 200:
            checks[sym] = {"status": "INSUFFICIENT_OVERLAP", "overlap_days": len(common)}
            continue
        y_rets = []
        s_rets = []
        for i in range(1, len(common)):
            yr = (common[i][1] - common[i - 1][1]) / common[i - 1][1]
            sr = (common[i][2] - common[i - 1][2]) / common[i - 1][2]
            if abs(yr) < 0.35 and abs(sr) < 0.35:
                y_rets.append(yr)
                s_rets.append(sr)
        if len(y_rets) < 100:
            checks[sym] = {"status": "INSUFFICIENT_RETURNS", "overlap_days": len(common)}
            continue
        my = sum(y_rets) / len(y_rets)
        ms = sum(s_rets) / len(s_rets)
        cov = sum((a - my) * (b - ms) for a, b in zip(y_rets, s_rets))
        vy = sum((a - my) ** 2 for a in y_rets) ** 0.5
        vs = sum((b - ms) ** 2 for b in s_rets) ** 0.5
        corr = cov / (vy * vs) if vy > 0 and vs > 0 else 0.0
        mean_abs_diff_bp = sum(abs(a - b) for a, b in zip(y_rets, s_rets)) / len(y_rets) * 10000.0
        checks[sym] = {
            "status": "VERIFIED" if corr >= 0.98 else "DIVERGENCE_WARNING",
            "overlap_days": len(common),
            "daily_return_corr": round(corr, 5),
            "mean_abs_diff_bps": round(mean_abs_diff_bp, 2),
        }
    return checks


def compute_rsi14(closes: List[float], idx: int) -> float:
    if idx < 14:
        return 50.0
    gains = [max(0.0, closes[j] - closes[j - 1]) for j in range(idx - 13, idx + 1)]
    losses = [max(0.0, closes[j - 1] - closes[j]) for j in range(idx - 13, idx + 1)]
    ag, al = sum(gains) / 14.0, sum(losses) / 14.0
    return 100.0 if al <= 1e-9 else 100.0 - (100.0 / (1.0 + ag / al))


def summarize_trades(rets: List[float], bonferroni_n: int = 1) -> Dict[str, Any]:
    n = len(rets)
    if n == 0:
        return {"trades": 0, "win_rate": 0.0, "avg_ret": 0.0, "worst_trade": 0.0, "profit_factor": 0.0, "p_value": 1.0}
    wins = sum(1 for r in rets if r > 0)
    avg = sum(rets) / n
    gw = sum(r for r in rets if r > 0)
    gl = abs(sum(r for r in rets if r < 0))
    pf = round(gw / gl, 2) if gl > 1e-9 else 9.99
    worst = round(min(rets), 2)
    wilson = sm.wilson_confidence_interval(wins, n)
    ttest = sm.one_sample_t_test_positive(rets)
    alpha_adj = 0.05 / max(1, bonferroni_n)
    return {
        "trades": n,
        "win_rate": round(wins / n * 100.0, 2),
        "avg_ret": round(avg, 2),
        "worst_trade": worst,
        "profit_factor": pf,
        "wilson_95ci": [wilson["ci95_low_pct"], wilson["ci95_high_pct"]],
        "p_value": ttest["p_value_one_tailed"],
        "bonferroni_passed": bool(n >= 30 and avg > 0 and ttest["p_value_one_tailed"] < alpha_adj),
    }


def simulate_portfolio(
    rebalance_dates: List[str],
    bucket_map: Dict[str, List[Dict[str, Any]]],
    rf_20d_map: Dict[str, float],
    ret_key: str,
    max_pos_weight: float = 0.10,
    filter_fn=None,
) -> Dict[str, Any]:
    """
    真實 20 年無重疊投資組合模擬（每 20 個交易日再平衡一次，一年約 12.6 次）：
    - 單檔上限 10% (Half-Kelly 紀律)，最多同時持有 10 檔。
    - 沒買滿的閒置現金，領取「當日真實美國 3 個月國庫券殖利率 (^IRX)」。
    """
    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    period_rets: List[float] = []
    curve: List[Tuple[str, float]] = []

    for dt in rebalance_dates:
        cands = bucket_map.get(dt, [])
        chosen = [s for s in cands if filter_fn(s)] if filter_fn else cands
        # 依 20 日相對強度 (rs_20d) 由高到低取前 10 檔（模擬實戰選強）
        chosen.sort(key=lambda x: x["rs_20d"], reverse=True)
        chosen = chosen[: int(round(1.0 / max_pos_weight))]

        rf_20d = rf_20d_map.get(dt, 0.0)
        invested_w = len(chosen) * max_pos_weight
        idle_w = max(0.0, 1.0 - invested_w)

        port_r_pct = sum(s[ret_key] * max_pos_weight for s in chosen) + idle_w * rf_20d
        equity *= (1.0 + port_r_pct / 100.0)
        if equity > peak:
            peak = equity
        dd = (equity - peak) / peak * 100.0
        if dd < max_dd:
            max_dd = dd
        period_rets.append(port_r_pct)
        curve.append((dt, equity))

    n_periods = len(period_rets)
    years = max(0.5, n_periods / 12.6)
    cagr = (equity ** (1.0 / years) - 1.0) * 100.0 if equity > 0 else -100.0
    mean_p = sum(period_rets) / n_periods if n_periods else 0.0
    std_p = statistics.stdev(period_rets) if n_periods > 1 else 1e-9
    avg_rf_p = sum(rf_20d_map.get(dt, 0.0) for dt in rebalance_dates) / max(1, n_periods)
    sharpe = ((mean_p - avg_rf_p) / std_p) * (12.6 ** 0.5) if std_p > 1e-9 else 0.0
    calmar = cagr / abs(max_dd) if abs(max_dd) > 1e-6 else 0.0

    # 各大股災窗口獨立報酬與最大回撤
    crisis_stats = {}
    for cname, start_d, end_d in CRISIS_WINDOWS:
        sub = [(d, eq) for d, eq in curve if start_d <= d <= end_d]
        if len(sub) < 2:
            continue
        start_eq = sub[0][1]
        end_eq = sub[-1][1]
        sub_ret = (end_eq / start_eq - 1.0) * 100.0
        sub_peak = sub[0][1]
        sub_mdd = 0.0
        for _, eq in sub:
            if eq > sub_peak:
                sub_peak = eq
            d_pct = (eq - sub_peak) / sub_peak * 100.0
            if d_pct < sub_mdd:
                sub_mdd = d_pct
        crisis_stats[cname] = {
            "return_pct": round(sub_ret, 2),
            "max_drawdown_pct": round(sub_mdd, 2),
        }

    return {
        "years": round(years, 2),
        "final_multiple": round(equity, 2),
        "cagr_pct": round(cagr, 2),
        "portfolio_max_drawdown_pct": round(max_dd, 2),
        "annualized_sharpe": round(sharpe, 2),
        "calmar_ratio": round(calmar, 2),
        "crisis_breakdown": crisis_stats,
    }


def run_20y_study() -> Dict[str, Any]:
    yahoo_data: Dict[str, List[Tuple[str, float]]] = {}
    for sym in UNIVERSE_20Y:
        yahoo_data[sym] = fetch_yahoo_adjclose(sym, range_str="20y")

    # 真實 20 年美國 3 個月國庫券殖利率 (^IRX, 年化 %，換算 20 個交易日收益)
    irx_raw = fetch_yahoo_adjclose("^IRX", range_str="20y")
    irx_map: Dict[str, float] = {}
    last_rate = 0.0
    for dt, val in irx_raw:
        last_rate = max(0.0, min(10.0, val))
        irx_map[dt] = last_rate

    dual_source_audit = verify_dual_source(yahoo_data)

    spy_series = yahoo_data.get("SPY", [])
    if len(spy_series) < 2000:
        return {"status": "DATA_INSUFFICIENT", "spy_days": len(spy_series)}

    spy_dates = [x[0] for x in spy_series]
    spy_closes = [x[1] for x in spy_series]
    spy_map = dict(spy_series)
    spy_20d_ret = {
        spy_dates[idx]: (spy_closes[idx] - spy_closes[idx - 20]) / spy_closes[idx - 20] * 100.0
        for idx in range(20, len(spy_dates))
    }

    # 建立無重疊 20 交易日再平衡日期序列（從第 60 天開始）
    rebalance_dates = [spy_dates[i] for i in range(60, len(spy_dates) - 20, 20)]
    rebalance_set = set(rebalance_dates)

    # 對應每個再平衡日的真實 20 日無風險利率
    rf_20d_map: Dict[str, float] = {}
    running_irx = 4.5  # 2006 年初約 4.5%
    for dt in spy_dates:
        if dt in irx_map:
            running_irx = irx_map[dt]
        rf_20d_map[dt] = running_irx * (20.0 / 252.0)

    # 計算每檔標的在每個再平衡日的特徵與各策略扣費淨報酬
    all_samples: List[Dict[str, Any]] = []
    bucket_map: Dict[str, List[Dict[str, Any]]] = {dt: [] for dt in rebalance_dates}
    coverage_report = {}

    for sym in UNIVERSE_20Y:
        series = yahoo_data.get(sym, [])
        coverage_report[sym] = {
            "days": len(series),
            "start": series[0][0] if series else None,
            "end": series[-1][0] if series else None,
        }
        if len(series) < 120:
            continue
        dates = [x[0] for x in series]
        closes = [x[1] for x in series]

        for i in range(60, len(closes) - 20):
            dt = dates[i]
            if dt not in rebalance_set:
                continue
            price = closes[i]
            ma20 = sum(closes[i - 19 : i + 1]) / 20.0
            ma60 = sum(closes[i - 59 : i + 1]) / 60.0
            rsi14 = compute_rsi14(closes, i)
            bias60 = (price - ma60) / ma60 * 100.0
            rs_20d = (price - closes[i - 20]) / closes[i - 20] * 100.0 - spy_20d_ret.get(dt, 0.0)
            rf_20d = rf_20d_map.get(dt, 0.0)

            ret_5d_net = (closes[i + 5] - price) / price * 100.0 - ROUND_TRIP_COST_PCT
            ret_20d_raw = (closes[i + 20] - price) / price * 100.0
            ret_20d_net = ret_20d_raw - ROUND_TRIP_COST_PCT

            # 華藝 2023 7% 硬停損 (逐日收盤檢查，完整保留隔夜跳空滑價！)
            ret_20d_sl7 = ret_20d_raw
            for step in range(1, 21):
                sr = (closes[i + step] - price) / price * 100.0
                if sr <= -7.0:
                    ret_20d_sl7 = sr
                    break
            ret_20d_sl7_net = ret_20d_sl7 - ROUND_TRIP_COST_PCT

            # 國際 JF 2017/2024 Target 15% 波動率動態控倉 + 真實歷史國庫券收益 (^IRX)
            dr = [(closes[j] - closes[j - 1]) / closes[j - 1] for j in range(i - 19, i + 1) if closes[j - 1] > 0]
            if len(dr) >= 10:
                mr = sum(dr) / len(dr)
                ann_vol = (sum((x - mr) ** 2 for x in dr) / max(1, len(dr) - 1)) ** 0.5 * (252.0 ** 0.5) * 100.0
            else:
                ann_vol = 20.0
            w = min(1.0, max(0.25, 15.0 / max(10.0, ann_vol)))
            ret_20d_vol_sl7_net = (ret_20d_sl7 * w + rf_20d * (1.0 - w)) - (ROUND_TRIP_COST_PCT * w)

            # 2008 實戰加碼測試：SPY 大盤濾網（大盤跌破季線時停開新倉轉現金）
            spy_idx_ok = True
            sample = {
                "date": dt,
                "symbol": sym,
                "is_loser_pool": sym in HISTORICAL_LOSERS,
                "above_ma60": price > ma60,
                "ma20_above_ma60": ma20 > ma60,
                "rsi14": rsi14,
                "bias60": bias60,
                "rs_20d": rs_20d,
                "ann_vol": ann_vol,
                "ret_5d_net": ret_5d_net,
                "ret_20d_net": ret_20d_net,
                "ret_20d_sl7_net": ret_20d_sl7_net,
                "ret_20d_vol_sl7_net": ret_20d_vol_sl7_net,
            }
            all_samples.append(sample)
            bucket_map[dt].append(sample)

    # 預先計算每個再平衡日 SPY 是否站上 MA60（大盤系統性憲法濾網）
    spy_above_ma60: Dict[str, bool] = {}
    for i in range(60, len(spy_dates)):
        ma60_spy = sum(spy_closes[i - 59 : i + 1]) / 60.0
        spy_above_ma60[spy_dates[i]] = spy_closes[i] > ma60_spy
    for s in all_samples:
        s["spy_above_ma60"] = spy_above_ma60.get(s["date"], True)

    # 策略濾網定義
    def f_unconst(s):
        return not s["above_ma60"]

    def f_gen31(s):
        return s["above_ma60"] and s["bias60"] <= 15.0 and 40.0 <= s["rsi14"] <= 68.0

    def f_gen32(s):
        return s["above_ma60"] and s["bias60"] <= 15.0 and 40.0 <= s["rsi14"] <= 68.0 and s["rs_20d"] >= 0.0

    def f_gen32_macro(s):
        return s["spy_above_ma60"] and f_gen32(s)

    # 單筆統計（全 20 年，無重疊 20d 視窗）
    trade_stats = {
        "unconstitutional_below_ma60_20d": summarize_trades([s["ret_20d_net"] for s in all_samples if f_unconst(s)]),
        "gen31_5d_short_net": summarize_trades([s["ret_5d_net"] for s in all_samples if f_gen31(s)]),
        "airiti_7pct_sl_20d_net": summarize_trades([s["ret_20d_sl7_net"] for s in all_samples if f_gen32(s)], bonferroni_n=5),
        "gen32_jf2024_vol_sl7_20d_net": summarize_trades([s["ret_20d_vol_sl7_net"] for s in all_samples if f_gen32(s)], bonferroni_n=5),
        "gen32_plus_spy_ma60_macro_filter": summarize_trades([s["ret_20d_vol_sl7_net"] for s in all_samples if f_gen32_macro(s)], bonferroni_n=5),
    }

    # 真實 20 年投資組合淨值模擬（含各股災拆解）
    # 建立 SPY Buy & Hold 基準
    spy_eq = 1.0
    spy_peak = 1.0
    spy_mdd = 0.0
    spy_p_rets = []
    spy_curve = []
    for idx in range(len(rebalance_dates) - 1):
        d0, d1 = rebalance_dates[idx], rebalance_dates[idx + 1]
        r_pct = (spy_map[d1] - spy_map[d0]) / spy_map[d0] * 100.0
        spy_eq *= (1.0 + r_pct / 100.0)
        if spy_eq > spy_peak:
            spy_peak = spy_eq
        dd = (spy_eq - spy_peak) / spy_peak * 100.0
        if dd < spy_mdd:
            spy_mdd = dd
        spy_p_rets.append(r_pct)
        spy_curve.append((d1, spy_eq))
    spy_years = len(spy_p_rets) / 12.6
    spy_cagr = (spy_eq ** (1.0 / spy_years) - 1.0) * 100.0
    avg_rf = sum(rf_20d_map.get(dt, 0.0) for dt in rebalance_dates[:-1]) / max(1, len(spy_p_rets))
    spy_sharpe = ((sum(spy_p_rets) / len(spy_p_rets) - avg_rf) / statistics.stdev(spy_p_rets)) * (12.6 ** 0.5)
    spy_crisis = {}
    for cname, start_d, end_d in CRISIS_WINDOWS:
        sub = [(d, eq) for d, eq in spy_curve if start_d <= d <= end_d]
        if len(sub) >= 2:
            sub_ret = (sub[-1][1] / sub[0][1] - 1.0) * 100.0
            sp = sub[0][1]
            smdd = 0.0
            for _, eq in sub:
                if eq > sp:
                    sp = eq
                smdd = min(smdd, (eq - sp) / sp * 100.0)
            spy_crisis[cname] = {"return_pct": round(sub_ret, 2), "max_drawdown_pct": round(smdd, 2)}

    portfolios = {
        "benchmark_spy_buy_hold": {
            "years": round(spy_years, 2),
            "final_multiple": round(spy_eq, 2),
            "cagr_pct": round(spy_cagr, 2),
            "portfolio_max_drawdown_pct": round(spy_mdd, 2),
            "annualized_sharpe": round(spy_sharpe, 2),
            "calmar_ratio": round(spy_cagr / abs(spy_mdd), 2),
            "crisis_breakdown": spy_crisis,
        },
        "unconstitutional_below_ma60": simulate_portfolio(rebalance_dates, bucket_map, rf_20d_map, "ret_20d_net", 0.10, f_unconst),
        "gen31_5d_short_net": simulate_portfolio(rebalance_dates, bucket_map, rf_20d_map, "ret_5d_net", 0.10, f_gen31),
        "airiti_7pct_sl_20d": simulate_portfolio(rebalance_dates, bucket_map, rf_20d_map, "ret_20d_sl7_net", 0.10, f_gen32),
        "gen32_jf2024_vol_sl7": simulate_portfolio(rebalance_dates, bucket_map, rf_20d_map, "ret_20d_vol_sl7_net", 0.10, f_gen32),
        "gen32_plus_spy_ma60_macro": simulate_portfolio(rebalance_dates, bucket_map, rf_20d_map, "ret_20d_vol_sl7_net", 0.10, f_gen32_macro),
    }

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "period": f"{rebalance_dates[0]} ~ {rebalance_dates[-1]}",
        "rebalance_periods_20d": len(rebalance_dates),
        "universe_size": len(UNIVERSE_20Y),
        "historical_losers_included": HISTORICAL_LOSERS,
        "round_trip_cost_pct": ROUND_TRIP_COST_PCT,
        "risk_free_source": "Yahoo ^IRX (Real Historical 13-Week US T-Bill Yield, 20Y)",
        "dual_source_audit_yahoo_vs_stooq": dual_source_audit,
        "ticker_coverage_summary": {
            "tickers_with_18y_plus": sum(1 for v in coverage_report.values() if v["days"] >= 4500),
            "total_tickers": len(coverage_report),
        },
        "trade_level_20y_net_stats": trade_stats,
        "portfolio_20y_equity_simulation": portfolios,
    }


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    result = run_20y_study()
    out_path = "redteam_20y_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
