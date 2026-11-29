# -*- coding: utf-8 -*-
"""
================================================================================
🔬 20 年法人級技術面升級實證對決 (2007–2026, OHLCV 真實量價)
(Institutional Tech Upgrade Showdown: Weekly MTF + 60d AVWAP + ATR Trailing Stop)
================================================================================
原則：先實證、不盲改！
在完全相同的 18 檔 20 年跨世代紅隊池（含花旗 C、KRE、BA、INTC、EWY、ORCL）上，
扣除真實複委託手續費 (-0.25% 單邊 / -0.50% 來回)，以「趨勢續抱 4 檔衛星倉」架構，
正面對決：
  1. Baseline：日線 MA60 + RS>=0 + 固定 -7% 硬停損
  2. + Weekly MTF：加上 20 週線多週期大格局濾網 (MA100 上揚)
  3. + 60d AVWAP ：加上 60 日成交量加權成本線 (識破無量假反彈)
  4. + ATR Trail ：將固定 -7% 升級為 2.5x ATR(14) 吊燈移動停損/鎖利 (憲法封頂 -10%)
  5. FULL_PRO    ：三劍合璧 (Weekly MTF + 60d AVWAP + 2.5x ATR 移動停利)
================================================================================
"""
import json
import math
import statistics
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import redteam_20y_study as rt

ONE_WAY_FEE = 0.0025  # 單邊 0.25% (來回 0.50%)


def fetch_yahoo_ohlcv(ticker: str, range_str: str = "20y") -> List[Dict[str, Any]]:
    """抓取 Yahoo Finance 20 年完整 OHLCV（並以 adjclose 比例還原 H/L/C 確保 ATR 與 AVWAP 不受拆股影響）。"""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(ticker)}"
        f"?interval=1d&range={range_str}"
    )
    req = urllib.request.Request(url, headers=rt.HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        res = d.get("chart", {}).get("result", [])
        if not res:
            return []
        ts = res[0].get("timestamp", [])
        q = res[0].get("indicators", {}).get("quote", [{}])[0]
        adj_blk = res[0].get("indicators", {}).get("adjclose", [{}])
        adj_list = adj_blk[0].get("adjclose") if adj_blk and adj_blk[0].get("adjclose") else q.get("close", [])
        highs = q.get("high", [])
        lows = q.get("low", [])
        closes = q.get("close", [])
        vols = q.get("volume", [])
        out = []
        seen = set()
        for t, h, l, c, a, v in zip(ts, highs, lows, closes, adj_list, vols):
            if t is None or c is None or a is None or c <= 0 or a <= 0:
                continue
            dt = datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%d")
            if dt in seen:
                continue
            seen.add(dt)
            ratio = float(a) / float(c)
            hh = float(h) * ratio if (h is not None and h > 0) else float(a)
            ll = float(l) * ratio if (l is not None and l > 0) else float(a)
            vv = float(v) if (v is not None and v >= 0) else 0.0
            out.append({"date": dt, "high": hh, "low": ll, "close": float(a), "volume": vv})
        return out
    except Exception:
        return []


def precompute_indicators(series: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    """預先計算每日 Close, MA60, MA100(20週線), MA100_prev5, 60d AVWAP, ATR14。"""
    out: Dict[str, Dict[str, float]] = {}
    n = len(series)
    closes = [x["close"] for x in series]
    highs = [x["high"] for x in series]
    lows = [x["low"] for x in series]
    vols = [x["volume"] for x in series]

    trs = [0.0] * n
    for i in range(1, n):
        trs[i] = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )

    for i in range(105, n):
        c = closes[i]
        ma60 = sum(closes[i - 59 : i + 1]) / 60.0
        ma100 = sum(closes[i - 99 : i + 1]) / 100.0
        ma100_prev5 = sum(closes[i - 104 : i - 4]) / 100.0
        atr14 = sum(trs[i - 13 : i + 1]) / 14.0

        # 60 日錨定成交量加權成本線 (60d AVWAP)
        pv_sum = 0.0
        v_sum = 0.0
        for j in range(i - 59, i + 1):
            tp = (highs[j] + lows[j] + closes[j]) / 3.0
            pv_sum += tp * vols[j]
            v_sum += vols[j]
        avwap60 = (pv_sum / v_sum) if v_sum > 0 else ma60

        ret20 = (c / closes[i - 20] - 1.0) if closes[i - 20] > 0 else 0.0
        out[series[i]["date"]] = {
            "close": c,
            "ma60": ma60,
            "ma100": ma100,
            "ma100_up": 1.0 if ma100 > ma100_prev5 else 0.0,
            "avwap60": avwap60,
            "atr14": atr14,
            "ret20": ret20,
        }
    return out


def run_satellite_sim(
    dates: List[str],
    spy_ind: Dict[str, Dict[str, float]],
    ind_map: Dict[str, Dict[str, Dict[str, float]]],
    irx_daily_map: Dict[str, float],
    use_weekly_mtf: bool = False,
    use_avwap: bool = False,
    use_atr_trail: bool = False,
    atr_mult: float = 2.5,
) -> Dict[str, Any]:
    """20 年衛星 4 檔趨勢續抱真實模擬（含換手次數、扣費淨報酬、CAGR、Sharpe、MDD、Calmar）。"""
    max_slots = 4
    slot_w = 1.0 / max_slots
    # holdings[sym] = {"entry": float, "peak": float, "prev_close": float}
    holdings: Dict[str, Dict[str, float]] = {}

    equity = 1.0
    peak_eq = 1.0
    max_dd = 0.0
    daily_rets: List[float] = []
    trades_closed = 0
    trades_won = 0
    trade_returns: List[float] = []

    for idx in range(1, len(dates)):
        dt = dates[idx]
        if dt not in spy_ind:
            continue
        rf_d = irx_daily_map.get(dt, 0.0)
        invested = len(holdings)
        port_r = (1.0 - invested * slot_w) * rf_d
        fee_today = 0.0

        to_exit = []
        for sym, h in list(holdings.items()):
            rec = ind_map.get(sym, {}).get(dt)
            if not rec:
                continue
            p_now = rec["close"]
            p_prev = h["prev_close"]
            if p_prev > 0:
                port_r += slot_w * (p_now / p_prev - 1.0)
            h["prev_close"] = p_now
            if p_now > h["peak"]:
                h["peak"] = p_now

            cum_r = p_now / h["entry"] - 1.0
            hit_exit = False
            if use_atr_trail:
                # 法人級 2.5x ATR 吊燈移動停損/鎖利（兼守憲法硬上限 -10%）
                trail_stop = h["peak"] - atr_mult * rec["atr14"]
                if p_now <= trail_stop or cum_r <= -0.10:
                    hit_exit = True
            else:
                # 舊版固定 -7% 硬停損 + 每 5 日檢查跌破日線 MA60
                if cum_r <= -0.07:
                    hit_exit = True
                elif idx % 5 == 0 and p_now < rec["ma60"]:
                    hit_exit = True

            if hit_exit:
                to_exit.append((sym, cum_r - 2 * ONE_WAY_FEE))

        for sym, net_tr in to_exit:
            del holdings[sym]
            fee_today += slot_w * ONE_WAY_FEE
            trades_closed += 1
            if net_tr > 0:
                trades_won += 1
            trade_returns.append(net_tr * 100.0)

        # 每 20 個交易日檢查是否有空位補進新的合格強勢股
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
                fee_today += slot_w * ONE_WAY_FEE

        day_net = (1.0 - fee_today) * (1.0 + port_r) - 1.0
        equity *= (1.0 + day_net)
        if equity > peak_eq:
            peak_eq = equity
        dd = (equity - peak_eq) / peak_eq
        if dd < max_dd:
            max_dd = dd
        daily_rets.append(day_net)

    years = len(daily_rets) / 252.0
    cagr = (equity ** (1.0 / years) - 1.0) * 100.0 if years > 0 else 0.0
    mean_d = sum(daily_rets) / len(daily_rets)
    std_d = statistics.stdev(daily_rets) if len(daily_rets) > 1 else 1e-9
    avg_rf_d = sum(irx_daily_map.get(d, 0.0) for d in dates if d in spy_ind) / max(1, len(daily_rets))
    sharpe = ((mean_d - avg_rf_d) / std_d) * (252.0 ** 0.5) if std_d > 1e-9 else 0.0
    calmar = cagr / abs(max_dd * 100.0) if abs(max_dd) > 1e-6 else 0.0
    gw = sum(r for r in trade_returns if r > 0)
    gl = abs(sum(r for r in trade_returns if r < 0))
    pf = round(gw / gl, 2) if gl > 1e-9 else 9.99

    return {
        "years": round(years, 2),
        "final_multiple": round(equity, 2),
        "cagr_pct": round(cagr, 2),
        "max_drawdown_pct": round(max_dd * 100.0, 2),
        "sharpe": round(sharpe, 2),
        "calmar": round(calmar, 2),
        "trades_closed": trades_closed,
        "trade_win_rate_pct": round(trades_won / max(1, trades_closed) * 100.0, 1),
        "profit_factor": pf,
        "avg_trade_net_pct": round(sum(trade_returns) / max(1, len(trade_returns)), 2),
    }


def main():
    spy_raw = fetch_yahoo_ohlcv("SPY", "20y")
    spy_ind = precompute_indicators(spy_raw)
    dates = [x["date"] for x in spy_raw]

    # 真實 20 年美國 3 個月國庫券日息 (^IRX)
    irx_raw = rt.fetch_yahoo_adjclose("^IRX", "20y")
    irx_raw_map = dict(irx_raw)
    irx_daily_map: Dict[str, float] = {}
    last_r = 4.5
    for d in dates:
        if d in irx_raw_map:
            last_r = max(0.0, min(10.0, irx_raw_map[d]))
        irx_daily_map[d] = (last_r / 100.0) / 252.0

    ind_map: Dict[str, Dict[str, Dict[str, float]]] = {}
    for sym in rt.UNIVERSE_20Y:
        if sym == "SPY":
            continue
        raw = fetch_yahoo_ohlcv(sym, "20y")
        if len(raw) >= 2000:
            ind_map[sym] = precompute_indicators(raw)

    results = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "universe_loaded": len(ind_map),
        "1_baseline_fixed_7pct_sl": run_satellite_sim(dates, spy_ind, ind_map, irx_daily_map, False, False, False),
        "2_plus_weekly_mtf": run_satellite_sim(dates, spy_ind, ind_map, irx_daily_map, True, False, False),
        "3_plus_60d_avwap": run_satellite_sim(dates, spy_ind, ind_map, irx_daily_map, False, True, False),
        "4_plus_2.5x_atr_trailing": run_satellite_sim(dates, spy_ind, ind_map, irx_daily_map, False, False, True, 2.5),
        "5_full_pro_all_three": run_satellite_sim(dates, spy_ind, ind_map, irx_daily_map, True, True, True, 2.5),
        "6_full_pro_3.0x_atr": run_satellite_sim(dates, spy_ind, ind_map, irx_daily_map, True, True, True, 3.0),
    }
    with open("tech_upgrade_20y_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
