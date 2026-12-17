# -*- coding: utf-8 -*-
"""
================================================================================
🎮 Gen 36 每日虛擬下單實戰競技場 (Daily Paper-Trading RSI Arena)
================================================================================
全面對齊已封箱之 Gen 36 憲法規格：
  1. 80% 核心鐵三角：VTI (40%) + DIA (15%) + GLD (15%) + SGOV (10%, 每日滾 4% 息)
  2. 20% 衛星 M3 PEAD 精選（最多 3 檔）：
     - 大盤斷路器：RED_ALERT / V4_Yen_TW_Macro 鎖槍 / 外資期貨淨空單超標（<= -50,000 口）時強制禁買。
     - 進場濾網：只讀 gen35_signals.json -> m3_pead_satellite.strict_hits，排除注意力陷阱與 BOTTOM_50_FILTER。
     - 排序依據：Meta 分數 / 1/4 Kelly 權重由高至低。
     - 出場紀律：全面移除 2.5×ATR，改採「收盤價確認雙軌制」（50% 守買進日低點 / 50% 守收盤破 60MA，或特設清倉線）。
     - 股數規範：台股一律使用整數股（int 捨去小數點），杜絕碎股。
  3. 帳戶 B：100% VTI 純大盤基準對照組。
================================================================================
"""
import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import institutional_tech_pro as itp

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER_PATH = os.path.join(BASE_DIR, "data", "paper_trading_ledger.json")
WEB_LEDGER_PATH = os.path.join(BASE_DIR, "q_quant_888", "paper_trading_ledger.json")
GEN35_PATH = os.path.join(BASE_DIR, "q_quant_888", "gen35_signals.json")
SCAN_PATH = os.path.join(BASE_DIR, "q_quant_888", "scan_results.json")
RSI_STATUS_PATH = os.path.join(BASE_DIR, "q_quant_888", "gen31_rsi_status.json")
MD_LOG_PATH = os.path.join(BASE_DIR, "docs", "紙上實戰RSI進化日誌.md")

INIT_CAPITAL_TWD = 1_200_000.0
FX_USD_TWD = 32.5
US_ONE_WAY_FEE = 0.0010      # 群益複委託實測單邊 0.10% (無低消)
TW_BUY_FEE = 0.001425 * 0.6  # 台股買進手續費 6 折 (0.0855%)
TW_SELL_FEE = 0.001425 * 0.6 + 0.003  # 台股賣出手續費 6 折 + 證交稅 (0.3855%)
ONE_WAY_FEE = US_ONE_WAY_FEE
SGOV_DAILY_YIELD = 0.04 / 252.0
FOREIGN_OI_YELLOW_THRESHOLD = -50_000   # 方案 C (2026-12-17 實證升級)：季線之上 -50k ~ -70k 黃燈限半倉
FOREIGN_OI_RED_THRESHOLD = -70_000      # 方案 C：<= -70k 紅燈全鎖；季線之下亦一律全鎖
FOREIGN_OI_CIRCUIT_THRESHOLD = FOREIGN_OI_RED_THRESHOLD  # 向後相容別名


def _get_fee_rate(symbol: str, side: str = "BUY") -> float:
    if _is_tw_symbol(symbol):
        return TW_BUY_FEE if side == "BUY" else TW_SELL_FEE
    return US_ONE_WAY_FEE


def _is_tw_symbol(symbol: str) -> bool:
    return symbol.endswith(".TW") or symbol.endswith(".TWO")


def _to_twd(symbol: str, price: float) -> float:
    return price if _is_tw_symbol(symbol) else price * FX_USD_TWD


def _load_json(path: str) -> Dict[str, Any]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return {}


def _init_ledger() -> Dict[str, Any]:
    return {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "initial_capital_twd": INIT_CAPITAL_TWD,
        "fx_reference_usd_twd": FX_USD_TWD,
        "one_way_fee_pct": ONE_WAY_FEE * 100.0,
        "account_A_gen32": {
            "cash_twd": INIT_CAPITAL_TWD,
            "core_positions": {},
            "satellite_positions": {},
            "total_fees_paid_twd": 0.0,
            "closed_trades": [],
            "daily_equity_curve": [],
        },
        "account_B_benchmark_vti": {
            "cash_twd": INIT_CAPITAL_TWD,
            "vti_shares": 0.0,
            "entry_price": 0.0,
            "daily_equity_curve": [],
        },
        "trade_log": [],
    }


def _extract_foreign_oi(scan_data: Dict[str, Any], rsi_status: Dict[str, Any]) -> Optional[float]:
    indices = scan_data.get("indices") or {}
    oi_raw = (
        (indices.get("外資台指淨未平倉 (口)") or {}).get("close")
        or (indices.get("外資台指淨未平倉") or {}).get("close")
        or (indices.get("外資台指期未平倉") or {}).get("close")
        or scan_data.get("taifex_oi")
    )
    if oi_raw is None:
        ds = rsi_status.get("derivatives_shield") or {}
        oi_raw = (ds.get("taifex_foreign_txf") or {}).get("foreign_txf_net_oi")
        if oi_raw is None:
            oi_raw = ds.get("foreign_txf_net_oi") or ds.get("foreign_tx_net_oi")
    return float(oi_raw) if oi_raw is not None else None


def _check_macro_circuit_breaker(
    gen35: Dict[str, Any], scan_data: Dict[str, Any], rsi_status: Dict[str, Any]
) -> Tuple[bool, List[str]]:
    """Gen 36 大盤斷路器（方案 C）：季線之下或外資淨空 <= -70,000 口或 RED_ALERT 一律禁止新買單。"""
    reasons: List[str] = []

    tail_alert = (gen35.get("tail_risk_radar") or {}).get("alert_level", "")
    if tail_alert == "RED_ALERT":
        reasons.append("Kelly-Jiang 尾部風險達 RED_ALERT 跌停飽和警戒")

    indices = scan_data.get("indices") or {}
    v4_tw = indices.get("V4_Yen_TW_Macro") or {}
    mr = scan_data.get("market_regime") or {}
    if v4_tw.get("market_ok") is False or mr.get("taiex_above_ma60") is False:
        reasons.append("大盤跌破 60MA 季線鎖槍 (方案C：季線之下全鎖)")

    oi_val = _extract_foreign_oi(scan_data, rsi_status)
    if oi_val is not None:
        if oi_val <= FOREIGN_OI_RED_THRESHOLD:
            reasons.append(f"外資台指期淨空單達 {int(oi_val):,} 口 (<= {FOREIGN_OI_RED_THRESHOLD:,}，方案C紅燈全鎖)")

    return (len(reasons) > 0), reasons


def run_daily_paper_session() -> Dict[str, Any]:
    os.makedirs(os.path.dirname(LEDGER_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(MD_LOG_PATH), exist_ok=True)

    ledger = _load_json(LEDGER_PATH) or _init_ledger()
    gen35 = _load_json(GEN35_PATH)
    scan_data = _load_json(SCAN_PATH)
    rsi_status = _load_json(RSI_STATUS_PATH)

    today_str = datetime.now().strftime("%Y-%m-%d")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    tech_rep = itp.run_institutional_tech_pro()
    quote_map: Dict[str, Dict[str, Any]] = {
        row["symbol"]: row for row in tech_rep.get("watchlist_stops", [])
    }
    scan_map: Dict[str, Dict[str, Any]] = {
        s["symbol"]: s for s in scan_data.get("stocks", []) if s.get("symbol")
    }

    def _get_live_price(sym: str) -> float:
        if sym in quote_map and quote_map[sym].get("price"):
            return float(quote_map[sym]["price"])
        if sym in scan_map and scan_map[sym].get("close"):
            return float(scan_map[sym]["close"])
        return 0.0

    def _get_ma60(sym: str, fallback: float = 0.0) -> float:
        if sym in scan_map and scan_map[sym].get("ma60"):
            return float(scan_map[sym]["ma60"])
        return fallback

    acc_a = ledger["account_A_gen32"]
    acc_b = ledger["account_B_benchmark_vti"]
    today_actions: List[str] = []

    # ------------------------------------------------------------------
    # 1. 帳戶 B（100% VTI 純大盤基準）首次建倉
    # ------------------------------------------------------------------
    if acc_b["vti_shares"] <= 0 and "VTI" in quote_map:
        vti_p = float(quote_map["VTI"]["price"])
        vti_twd = _to_twd("VTI", vti_p)
        fee = acc_b["cash_twd"] * ONE_WAY_FEE
        investable = acc_b["cash_twd"] - fee
        acc_b["vti_shares"] = round(investable / vti_twd, 4)
        acc_b["entry_price"] = vti_p
        acc_b["cash_twd"] = 0.0

    # ------------------------------------------------------------------
    # 2. 帳戶 A：80% 核心鐵三角首次建倉 (40% VTI + 15% DIA + 15% GLD + 10% SGOV)
    # ------------------------------------------------------------------
    core_targets = [("VTI", 0.40), ("DIA", 0.15), ("GLD", 0.15), ("SGOV", 0.10)]
    if not acc_a["core_positions"]:
        for sym, w in core_targets:
            p = _get_live_price(sym)
            if p <= 0:
                continue
            p_twd = _to_twd(sym, p)
            budget = INIT_CAPITAL_TWD * w
            fee = budget * _get_fee_rate(sym, "BUY")
            shares = round((budget - fee) / p_twd, 4)
            acc_a["cash_twd"] -= budget
            acc_a["total_fees_paid_twd"] += fee
            acc_a["core_positions"][sym] = {
                "shares": shares,
                "entry_price": p,
                "entry_date": today_str,
                "price_source": quote_map.get(sym, {}).get("price_source", "Yahoo"),
            }
            msg = f"🟢 [核心建倉] 買進 {sym} @ {p} (權重 {int(w*100)}%, 手續費 {fee:.0f} 元)"
            today_actions.append(msg)
            ledger["trade_log"].append({"date": today_str, "action": "BUY_CORE", "symbol": sym, "price": p, "fee_twd": round(fee, 1), "note": msg})

    already_logged_today = any(x["date"] == today_str for x in acc_a["daily_equity_curve"])
    if not already_logged_today and acc_a["cash_twd"] > 0:
        acc_a["cash_twd"] += acc_a["cash_twd"] * SGOV_DAILY_YIELD

    # ------------------------------------------------------------------
    # 3. 帳戶 A：20% 衛星倉 — Gen 36 收盤雙軌出場（永久移除 2.5×ATR！）
    #    - 半倉 (50%)：達 TP1 分批停利，或收盤跌破買進日低點/緊縮防線出場
    #    - 剩餘部位：抱波段至收盤跌破 60MA 季線（或特設清倉線 / -10% 硬停損）全出
    # ------------------------------------------------------------------
    sat_pos = acc_a["satellite_positions"]
    for sym in list(sat_pos.keys()):
        p_now = _get_live_price(sym)
        if p_now <= 0:
            continue
        pos = sat_pos[sym]
        if p_now > pos.get("peak_price", 0):
            pos["peak_price"] = p_now

        live_ma60 = _get_ma60(sym, float(pos.get("stop_half_ma60") or 0.0))
        if live_ma60 > 0:
            pos["stop_half_ma60"] = round(live_ma60, 2)

        entry_p = float(pos["entry_price"])
        cum_ret_pct = (p_now / entry_p - 1.0) * 100.0
        half1_done = bool(pos.get("half1_exited", False))
        tp1_p = float(pos.get("tp1_price") or 0.0)
        low_stop = float(pos.get("stop_half_entry_low") or pos.get("stop_price") or 0.0)
        hard_clear = float(pos.get("hard_clear_price") or 0.0)
        ma60_stop = float(pos.get("stop_half_ma60") or 0.0)

        # (A) 全清防線：觸及無條件清倉價、收盤跌破 60MA 季線、或憲法 -10% 硬停損
        full_exit_reason = ""
        if hard_clear > 0 and p_now < hard_clear:
            full_exit_reason = f"收盤跌破無條件清倉線 ({hard_clear})"
        elif ma60_stop > 0 and p_now < ma60_stop:
            full_exit_reason = f"收盤跌破 60MA 季線生命線 ({ma60_stop})"
        elif cum_ret_pct <= -10.0:
            full_exit_reason = "觸及憲法 -10% 硬停損"

        if full_exit_reason:
            sh_sell = float(pos["shares"])
            gross_twd = sh_sell * _to_twd(sym, p_now)
            fee = gross_twd * _get_fee_rate(sym, "SELL")
            net_twd = gross_twd - fee
            cost_twd = sh_sell * _to_twd(sym, entry_p)
            pnl_twd = net_twd - cost_twd
            acc_a["cash_twd"] += net_twd
            acc_a["total_fees_paid_twd"] += fee
            acc_a["closed_trades"].append({
                "symbol": sym,
                "entry_date": pos["entry_date"],
                "exit_date": today_str,
                "entry_price": entry_p,
                "exit_price": p_now,
                "net_return_pct": round((pnl_twd / max(1.0, cost_twd)) * 100.0, 2),
                "pnl_twd": round(pnl_twd, 0),
                "reason": full_exit_reason,
            })
            del sat_pos[sym]
            msg = f"🔴 [衛星雙軌全出] 賣出 {sym} @ {p_now} ({full_exit_reason}, 損益 {pnl_twd:+,.0f} 元)"
            today_actions.append(msg)
            ledger["trade_log"].append({"date": today_str, "action": "SELL_FULL", "symbol": sym, "price": p_now, "pnl_twd": round(pnl_twd, 0), "note": msg})
            continue

        # (B) 雙軌半倉 (50%)：達 TP1 停利鎖利，或跌破第一道防守線減半
        half_action_reason = ""
        if not half1_done:
            if tp1_p > 0 and p_now >= tp1_p:
                half_action_reason = f"達雙軌停利目標 TP1 ({tp1_p})"
            elif low_stop > 0 and p_now < low_stop:
                half_action_reason = f"跌破收緊防守/買進日低點 ({low_stop})"

        if half_action_reason:
            total_sh = float(pos["shares"])
            sh_sell = int(total_sh // 2) if _is_tw_symbol(sym) else round(total_sh * 0.5, 4)
            if sh_sell > 0 and total_sh - sh_sell > 0:
                gross_twd = sh_sell * _to_twd(sym, p_now)
                fee = gross_twd * _get_fee_rate(sym, "SELL")
                net_twd = gross_twd - fee
                cost_twd = sh_sell * _to_twd(sym, entry_p)
                pnl_twd = net_twd - cost_twd
                acc_a["cash_twd"] += net_twd
                acc_a["total_fees_paid_twd"] += fee
                pos["shares"] = int(total_sh - sh_sell) if _is_tw_symbol(sym) else round(total_sh - sh_sell, 4)
                pos["half1_exited"] = True
                acc_a["closed_trades"].append({
                    "symbol": sym,
                    "entry_date": pos["entry_date"],
                    "exit_date": today_str,
                    "entry_price": entry_p,
                    "exit_price": p_now,
                    "net_return_pct": round((pnl_twd / max(1.0, cost_twd)) * 100.0, 2),
                    "pnl_twd": round(pnl_twd, 0),
                    "reason": f"半倉出場: {half_action_reason}",
                })
                msg = f"💰 [衛星雙軌出半] 賣出 50% {sym} ({sh_sell} 股) @ {p_now} ({half_action_reason}, 已實現 {pnl_twd:+,.0f} 元)"
                today_actions.append(msg)
                ledger["trade_log"].append({"date": today_str, "action": "SELL_HALF", "symbol": sym, "price": p_now, "pnl_twd": round(pnl_twd, 0), "note": msg})

    # ------------------------------------------------------------------
    # 4. 帳戶 A：20% 衛星倉 — 大盤斷路器 + Gen 36 M3 PEAD 精選進場 (最多 3 檔)
    # ------------------------------------------------------------------
    max_sat_slots = 3
    slot_budget = (INIT_CAPITAL_TWD * 0.20) / max_sat_slots
    blocked, block_reasons = _check_macro_circuit_breaker(gen35, scan_data, rsi_status)
    cur_oi = _extract_foreign_oi(scan_data, rsi_status)
    if (not blocked) and (cur_oi is not None) and (FOREIGN_OI_RED_THRESHOLD < cur_oi <= FOREIGN_OI_YELLOW_THRESHOLD):
        slot_budget *= 0.5
        today_actions.append(
            f"🟡 [方案C黃燈限半倉] 大盤在季線上且外資淨空 {int(cur_oi):,} 口（-50k～-70k），衛星單筆預算降半為 {slot_budget:,.0f} 元"
        )

    if blocked:
        today_actions.append(f"🛡️ [大盤斷路器鎖槍] 禁止新開衛星買單：{'；'.join(block_reasons)}")
    elif len(sat_pos) < max_sat_slots and acc_a["cash_twd"] >= slot_budget * 0.85:
        m3 = gen35.get("m3_pead_satellite") or {}
        if m3.get("is_window_active"):
            cands = [
                c for c in (m3.get("strict_hits") or [])
                if c.get("symbol")
                and c["symbol"] not in sat_pos
                and not c.get("is_attention_trap", False)
                and c.get("meta_tier") != "BOTTOM_50_FILTER"
                and float(c.get("kelly_quarter_pct") or 0.0) > 0.0
            ]
            # 依 Meta 分數與 1/4 Kelly 權重由高至低排序
            cands.sort(
                key=lambda x: (float(x.get("meta_score") or 0.0), float(x.get("kelly_quarter_pct") or 0.0)),
                reverse=True,
            )
            for c in cands:
                if len(sat_pos) >= max_sat_slots or acc_a["cash_twd"] < slot_budget * 0.85:
                    break
                sym = c["symbol"]
                p = _get_live_price(sym) or float(c.get("close") or 0.0)
                if p <= 0:
                    continue
                p_twd = _to_twd(sym, p)
                max_spend = min(slot_budget, acc_a["cash_twd"])
                if _is_tw_symbol(sym):
                    buy_rate = _get_fee_rate(sym, "BUY")
                    shares = int((max_spend / (1.0 + buy_rate)) // p_twd)
                    if shares <= 0:
                        continue
                    gross_twd = shares * p_twd
                    fee = gross_twd * buy_rate
                    spend = gross_twd + fee
                else:
                    spend = max_spend
                    fee = spend * _get_fee_rate(sym, "BUY")
                    shares = round((spend - fee) / p_twd, 4)

                acc_a["cash_twd"] -= spend
                acc_a["total_fees_paid_twd"] += fee
                low_stop = round(float(c.get("stop_half_entry_low") or p * 0.93), 2)
                ma60_stop = round(float(c.get("stop_half_ma60") or _get_ma60(sym, p * 0.90)), 2)
                tp1_p = round(float(c.get("prof_yen_tp1") or p * 1.10), 2)
                sat_pos[sym] = {
                    "shares": shares,
                    "entry_price": p,
                    "peak_price": p,
                    "stop_price": low_stop,
                    "stop_half_entry_low": low_stop,
                    "stop_half_ma60": ma60_stop,
                    "tp1_price": tp1_p,
                    "half1_exited": False,
                    "exit_mode": "GEN36_CLOSING_DUAL_TRACK",
                    "entry_date": today_str,
                    "price_source": "Gen36-M3-PEAD",
                }
                msg = (
                    f"⚔️ [M3 PEAD 買進] 買進 {sym} ({c.get('name', sym)}) {shares} 股 @ {p} "
                    f"| Meta:{c.get('meta_score')} Kelly:{c.get('kelly_quarter_pct')}% "
                    f"| 雙軌防線 低點{low_stop}/60MA {ma60_stop} | 手續費 {fee:.0f} 元"
                )
                today_actions.append(msg)
                ledger["trade_log"].append({"date": today_str, "action": "BUY_SATELLITE", "symbol": sym, "price": p, "stop_price": low_stop, "fee_twd": round(fee, 1), "note": msg})

    # ------------------------------------------------------------------
    # 5. 每日淨值結算 (Mark-to-Market) 與對照大盤 Alpha
    # ------------------------------------------------------------------
    core_val = sum(
        pos["shares"] * _to_twd(sym, _get_live_price(sym) or float(pos["entry_price"]))
        for sym, pos in acc_a["core_positions"].items()
    )
    sat_val = sum(
        pos["shares"] * _to_twd(sym, _get_live_price(sym) or float(pos["entry_price"]))
        for sym, pos in acc_a["satellite_positions"].items()
    )
    eq_a = round(acc_a["cash_twd"] + core_val + sat_val, 0)
    ret_a_pct = round((eq_a / INIT_CAPITAL_TWD - 1.0) * 100.0, 2)

    vti_live = _get_live_price("VTI") or float(acc_b["entry_price"])
    eq_b = round(acc_b["cash_twd"] + acc_b["vti_shares"] * _to_twd("VTI", vti_live), 0)
    ret_b_pct = round((eq_b / INIT_CAPITAL_TWD - 1.0) * 100.0, 2)
    alpha_pct = round(ret_a_pct - ret_b_pct, 2)

    snap_a = {"date": today_str, "equity_twd": eq_a, "return_pct": ret_a_pct, "cash_twd": round(acc_a["cash_twd"], 0)}
    snap_b = {"date": today_str, "equity_twd": eq_b, "return_pct": ret_b_pct}

    acc_a["daily_equity_curve"] = [x for x in acc_a["daily_equity_curve"] if x["date"] != today_str] + [snap_a]
    acc_b["daily_equity_curve"] = [x for x in acc_b["daily_equity_curve"] if x["date"] != today_str] + [snap_b]

    ledger["updated_at"] = now_str
    ledger["latest_summary"] = {
        "date": today_str,
        "account_A_equity_twd": eq_a,
        "account_A_return_pct": ret_a_pct,
        "account_B_vti_equity_twd": eq_b,
        "account_B_vti_return_pct": ret_b_pct,
        "alpha_vs_vti_pct": alpha_pct,
        "active_satellite_positions": len(sat_pos),
        "closed_satellite_trades": len(acc_a["closed_trades"]),
        "total_fees_paid_twd": round(acc_a["total_fees_paid_twd"], 0),
        "today_actions": today_actions if today_actions else ["⏸️ 今日無觸發出場或 M3 買進訊號，續抱領息觀察"],
    }

    for path in (LEDGER_PATH, WEB_LEDGER_PATH):
        if os.path.exists(os.path.dirname(path)):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(ledger, f, ensure_ascii=False, indent=2)

    if not os.path.exists(MD_LOG_PATH):
        with open(MD_LOG_PATH, "w", encoding="utf-8") as f:
            f.write("# 🎮 Gen 36 每日虛擬下單 Try & Error 實戰進化日誌\n\n")
            f.write("> **起始本金**：`1,200,000 台幣`（帳戶 A：80% 核心鐵三角 + 20% M3 PEAD 衛星 vs 帳戶 B：100% VTI 大盤）  \n")
            f.write("> **交易成本**：每筆買賣嚴格強扣 `-0.25%` 單邊複委託手續費（來回 `-0.50%`）  \n\n")
            f.write("| 日期 | 帳戶 A (Gen 36) 淨值 | 帳戶 A 報酬 | 帳戶 B (VTI) 報酬 | 超額 Alpha | 今日虛擬交易與檢討 |\n")
            f.write("| :--- | :---: | :---: | :---: | :---: | :--- |\n")

    with open(MD_LOG_PATH, "r", encoding="utf-8") as f:
        existing_lines = f.readlines()

    today_log_notes = [x["note"] for x in ledger.get("trade_log", []) if x.get("date") == today_str and x.get("note")]
    if not today_log_notes:
        today_log_notes = ledger["latest_summary"]["today_actions"]
    seen_notes = set()
    uniq_notes = []
    for n in today_log_notes:
        if n not in seen_notes:
            seen_notes.add(n)
            uniq_notes.append(n)
    act_str = " ; ".join(uniq_notes)
    new_row = f"| {today_str} | `{eq_a:,.0f}` | `{ret_a_pct:+.2f}%` | `{ret_b_pct:+.2f}%` | `{alpha_pct:+.2f}%` | {act_str} |\n"

    replaced = False
    for idx_l, l in enumerate(existing_lines):
        if l.startswith(f"| {today_str} |"):
            existing_lines[idx_l] = new_row
            replaced = True
            break
    if not replaced:
        existing_lines.append(new_row)

    with open(MD_LOG_PATH, "w", encoding="utf-8") as f:
        f.writelines(existing_lines)

    return ledger["latest_summary"]


if __name__ == "__main__":
    import sys
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    summary = run_daily_paper_session()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
