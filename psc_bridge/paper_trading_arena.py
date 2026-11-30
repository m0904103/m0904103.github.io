# -*- coding: utf-8 -*-
"""
================================================================================
🎮 Gen 32 每日虛擬下單實戰競技場 (Daily Paper-Trading RSI Arena)
================================================================================
回應張大哥「沒有 Try & Error 就不是真正的 RSI！」：
  - 零真錢風險、零券商下單介接，100% 真實市場價格 (優先讀取統一金贏島即時報價)！
  - 每日自動執行兩大虛擬帳戶 (起始本金各 1,200,000 台幣)：
      【帳戶 A：Gen 32 Best Choice 80/20 實戰組】
         - 80% 核心鐵三角：VTI (40%) + DIA (15%) + GLD (15%) + SGOV (10%, 每日滾 4% 息)
         - 20% 法人三劍客衛星：僅買進 ALL_3_PASS (20週線+60日AVWAP+MA60) 標的，
           逐日追蹤 2.5×ATR 吊燈移動停損價，觸及即虛擬平倉並自動寫入檢討日誌！
      【帳戶 B：100% VTI 純大盤基準組】
         - 同日建倉長抱不動，作為最誠實的勝負對照尺！
  - 每筆虛擬買賣皆嚴格扣除 -0.25% 單邊複委託手續費 (-0.50% 來回)。
  - 自動更新：
      1. data/paper_trading_ledger.json (完整帳本＋淨值曲線＋持股＋停損價)
      2. docs/紙上實戰RSI進化日誌.md (每日自動追加 Try & Error 進化日誌)
================================================================================
"""
import json
import os
from datetime import datetime
from typing import Any, Dict, List

import institutional_tech_pro as itp

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER_PATH = os.path.join(BASE_DIR, "data", "paper_trading_ledger.json")
WEB_LEDGER_PATH = os.path.join(BASE_DIR, "q_quant_888", "paper_trading_ledger.json")
MD_LOG_PATH = os.path.join(BASE_DIR, "docs", "紙上實戰RSI進化日誌.md")

INIT_CAPITAL_TWD = 1_200_000.0
FX_USD_TWD = 32.5  # 基準匯率換算（僅供台美股合併計價參考）
ONE_WAY_FEE = 0.0025  # 單邊 0.25% 手續費 (來回 0.50%)
SGOV_DAILY_YIELD = 0.04 / 252.0


def _to_twd(symbol: str, price: float) -> float:
    return price if symbol.endswith(".TW") else price * FX_USD_TWD


def _init_ledger() -> Dict[str, Any]:
    return {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "initial_capital_twd": INIT_CAPITAL_TWD,
        "fx_reference_usd_twd": FX_USD_TWD,
        "one_way_fee_pct": ONE_WAY_FEE * 100.0,
        "account_A_gen32": {
            "cash_twd": INIT_CAPITAL_TWD,
            "core_positions": {},       # sym -> {shares, avg_price, price_twd, role}
            "satellite_positions": {},  # sym -> {shares, entry_price, peak_price, stop_price, entry_date}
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


def run_daily_paper_session() -> Dict[str, Any]:
    os.makedirs(os.path.dirname(LEDGER_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(MD_LOG_PATH), exist_ok=True)

    if os.path.exists(LEDGER_PATH):
        with open(LEDGER_PATH, "r", encoding="utf-8") as f:
            ledger = json.load(f)
    else:
        ledger = _init_ledger()

    today_str = datetime.now().strftime("%Y-%m-%d")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 讀取最新法人三劍客報價（優先統一金贏島即時價）
    tech_rep = itp.run_institutional_tech_pro()
    quote_map: Dict[str, Dict[str, Any]] = {
        row["symbol"]: row for row in tech_rep.get("watchlist_stops", [])
    }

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
            if sym not in quote_map:
                continue
            p = float(quote_map[sym]["price"])
            p_twd = _to_twd(sym, p)
            budget = INIT_CAPITAL_TWD * w
            fee = budget * ONE_WAY_FEE
            shares = round((budget - fee) / p_twd, 4)
            acc_a["cash_twd"] -= budget
            acc_a["total_fees_paid_twd"] += fee
            acc_a["core_positions"][sym] = {
                "shares": shares,
                "entry_price": p,
                "entry_date": today_str,
                "price_source": quote_map[sym].get("price_source", "Yahoo"),
            }
            msg = f"🟢 [核心建倉] 買進 {sym} @ {p} (權重 {int(w*100)}%, 手續費 {fee:.0f} 元)"
            today_actions.append(msg)
            ledger["trade_log"].append({"date": today_str, "action": "BUY_CORE", "symbol": sym, "price": p, "fee_twd": round(fee, 1), "note": msg})

    # SGOV 核心與剩餘美元現金每日計息（模擬約 4% 年化短債息，每天只計一次）
    already_logged_today = any(x["date"] == today_str for x in acc_a["daily_equity_curve"])
    if not already_logged_today and acc_a["cash_twd"] > 0:
        daily_int = acc_a["cash_twd"] * SGOV_DAILY_YIELD
        acc_a["cash_twd"] += daily_int

    # ------------------------------------------------------------------
    # 3. 帳戶 A：20% 衛星倉 — 逐日檢查 2.5×ATR 吊燈移動停損與出場！
    # ------------------------------------------------------------------
    sat_pos = acc_a["satellite_positions"]
    for sym in list(sat_pos.keys()):
        if sym not in quote_map:
            continue
        q = quote_map[sym]
        p_now = float(q["price"])
        pos = sat_pos[sym]
        if p_now > pos["peak_price"]:
            pos["peak_price"] = p_now
        # 更新吊燈停損價（只能往上移，絕不往下放寬！）
        old_stop = float(pos["stop_price"])
        new_stop = round(max(old_stop, float(q["chandelier_stop_2_5x"])), 2)
        if new_stop > old_stop:
            pos["stop_price"] = new_stop
            up_msg = f"📈 [移動停損上移] {sym} 現價 {p_now}｜停損 {old_stop} → {new_stop}"
            today_actions.append(up_msg)
            ledger["trade_log"].append({"date": today_str, "action": "RAISE_STOP", "symbol": sym, "price": p_now, "stop_price": new_stop, "note": up_msg})

        cum_ret_pct = (p_now / pos["entry_price"] - 1.0) * 100.0
        if p_now <= pos["stop_price"] or cum_ret_pct <= -10.0:
            gross_twd = pos["shares"] * _to_twd(sym, p_now)
            fee = gross_twd * ONE_WAY_FEE
            net_twd = gross_twd - fee
            cost_twd = pos["shares"] * _to_twd(sym, pos["entry_price"])
            pnl_twd = net_twd - cost_twd
            acc_a["cash_twd"] += net_twd
            acc_a["total_fees_paid_twd"] += fee
            reason = f"觸及 2.5×ATR 移動停損 ({pos['stop_price']})" if p_now <= pos["stop_price"] else "觸及憲法 -10% 硬停損"
            acc_a["closed_trades"].append({
                "symbol": sym,
                "entry_date": pos["entry_date"],
                "exit_date": today_str,
                "entry_price": pos["entry_price"],
                "exit_price": p_now,
                "net_return_pct": round((pnl_twd / max(1.0, cost_twd)) * 100.0, 2),
                "pnl_twd": round(pnl_twd, 0),
                "reason": reason,
            })
            del sat_pos[sym]
            msg = f"🔴 [衛星停損出場] 賣出 {sym} @ {p_now} ({reason}, 損益 {pnl_twd:+,.0f} 元)"
            today_actions.append(msg)
            ledger["trade_log"].append({"date": today_str, "action": "SELL_STOP", "symbol": sym, "price": p_now, "pnl_twd": round(pnl_twd, 0), "note": msg})

    # ------------------------------------------------------------------
    # 4. 帳戶 A：20% 衛星倉 — 嚴格挑選 ALL_3_PASS (法人三劍客共振) 進場 (最多 3 檔)
    # ------------------------------------------------------------------
    max_sat_slots = 3
    slot_budget = (INIT_CAPITAL_TWD * 0.20) / max_sat_slots  # 每檔約 80,000 台幣
    if len(sat_pos) < max_sat_slots and acc_a["cash_twd"] >= slot_budget * 0.85:
        cands = [
            q for q in tech_rep.get("watchlist_stops", [])
            if q.get("role") == "SATELLITE"
            and q.get("verdict") == "ALL_3_PASS"
            and q["symbol"] not in sat_pos
        ]
        # 依停損距離較緊且強勢排序（低波動優先，符合 Baker 2011 FAJ）
        cands.sort(key=lambda x: abs(float(x.get("stop_distance_pct", -10.0))))
        for q in cands:
            if len(sat_pos) >= max_sat_slots or acc_a["cash_twd"] < slot_budget * 0.85:
                break
            sym = q["symbol"]
            p = float(q["price"])
            p_twd = _to_twd(sym, p)
            spend = min(slot_budget, acc_a["cash_twd"])
            fee = spend * ONE_WAY_FEE
            shares = round((spend - fee) / p_twd, 4)
            acc_a["cash_twd"] -= spend
            acc_a["total_fees_paid_twd"] += fee
            stop_p = float(q["chandelier_stop_2_5x"])
            sat_pos[sym] = {
                "shares": shares,
                "entry_price": p,
                "peak_price": p,
                "stop_price": stop_p,
                "entry_date": today_str,
                "price_source": q.get("price_source", "Yahoo"),
            }
            msg = f"⚔️ [衛星三劍共振買進] 買進 {sym} ({q['label']}) @ {p} | 掛 2.5×ATR 雲端停損 {stop_p} | 手續費 {fee:.0f} 元"
            today_actions.append(msg)
            ledger["trade_log"].append({"date": today_str, "action": "BUY_SATELLITE", "symbol": sym, "price": p, "stop_price": stop_p, "fee_twd": round(fee, 1), "note": msg})

    # ------------------------------------------------------------------
    # 5. 每日淨值結算 (Mark-to-Market) 與對照大盤 Alpha
    # ------------------------------------------------------------------
    core_val = sum(
        pos["shares"] * _to_twd(sym, float(quote_map[sym]["price"]))
        for sym, pos in acc_a["core_positions"].items()
        if sym in quote_map
    )
    sat_val = sum(
        pos["shares"] * _to_twd(sym, float(quote_map[sym]["price"]))
        for sym, pos in acc_a["satellite_positions"].items()
        if sym in quote_map
    )
    eq_a = round(acc_a["cash_twd"] + core_val + sat_val, 0)
    ret_a_pct = round((eq_a / INIT_CAPITAL_TWD - 1.0) * 100.0, 2)

    eq_b = round(acc_b["cash_twd"] + acc_b["vti_shares"] * _to_twd("VTI", float(quote_map["VTI"]["price"])), 0) if "VTI" in quote_map else INIT_CAPITAL_TWD
    ret_b_pct = round((eq_b / INIT_CAPITAL_TWD - 1.0) * 100.0, 2)
    alpha_pct = round(ret_a_pct - ret_b_pct, 2)

    snap_a = {"date": today_str, "equity_twd": eq_a, "return_pct": ret_a_pct, "cash_twd": round(acc_a["cash_twd"], 0)}
    snap_b = {"date": today_str, "equity_twd": eq_b, "return_pct": ret_b_pct}

    # 若今日已有紀錄則覆蓋最新值，否則新增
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
        "today_actions": today_actions if today_actions else ["⏸️ 今日無觸發停損或新三劍訊號，續抱領息觀察"],
    }

    for path in (LEDGER_PATH, WEB_LEDGER_PATH):
        if os.path.exists(os.path.dirname(path)):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(ledger, f, ensure_ascii=False, indent=2)

    # 同步寫入 Markdown 每日實戰 RSI 進化日誌
    if not os.path.exists(MD_LOG_PATH):
        with open(MD_LOG_PATH, "w", encoding="utf-8") as f:
            f.write("# 🎮 Gen 32 每日虛擬下單 Try & Error 實戰進化日誌\n\n")
            f.write("> **起始本金**：`1,200,000 台幣`（帳戶 A：80% 核心鐵三角 + 20% 法人三劍客衛星 vs 帳戶 B：100% VTI 大盤）  \n")
            f.write("> **交易成本**：每筆買賣嚴格強扣 `-0.25%` 單邊複委託手續費（來回 `-0.50%`）  \n\n")
            f.write("| 日期 | 帳戶 A (Gen 32) 淨值 | 帳戶 A 報酬 | 帳戶 B (VTI) 報酬 | 超額 Alpha | 今日虛擬交易與檢討 |\n")
            f.write("| :--- | :---: | :---: | :---: | :---: | :--- |\n")

    with open(MD_LOG_PATH, "r", encoding="utf-8") as f:
        existing_lines = f.readlines()

    # 彙整今日所有已發生的交易與停損上移紀錄（保留當日全部事件不遺失）
    today_log_notes = [x["note"] for x in ledger.get("trade_log", []) if x.get("date") == today_str and x.get("note")]
    if not today_log_notes:
        today_log_notes = ledger["latest_summary"]["today_actions"]
    # 去重保序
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
