# -*- coding: utf-8 -*-
"""
任務二：衛星出場三軌對照回測（唯讀回測，不改正式出場規則）
文獻：連俊銘等 (2023) +7%停損、劉宜霖 (108碩論) MA30移動停損、高惠娟/羅仙法 (2014) 只限衛星倉
以既有 gen31_rsi_vault.db 內 passed_buy 樣本搭配 market_history.db 日K回測：
- Track A: 現行雙軌 (50% 跌破買進日低點 / 50% 收盤破 60MA)
- Track B: 固定 7% 停損
- Track C: MA30 移動停損
"""
import os
import sqlite3
from datetime import datetime

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
VAULT_DB = os.path.join(BRIDGE_DIR, "gen31_rsi_vault.db")
MARKET_DB = r"D:\PSC_Quant_DB\market_history.db"
MUSE_DIR = r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\exit_shadow_20261213"
OUT_MD = os.path.join(MUSE_DIR, "00_衛星出場三軌對照回測.md")


def run_exit_shadow_backtest():
    if not os.path.exists(VAULT_DB) or not os.path.exists(MARKET_DB):
        return {"status": "SKIPPED_MISSING_DB"}

    vconn = sqlite3.connect(VAULT_DB, timeout=10)
    passed_rows = vconn.execute("""
        SELECT trade_date, symbol, entry_price, ma60
        FROM signal_snapshots
        WHERE constitution_passed = 1
          AND LOWER(enforced_signal) IN ('strong buy', 'buy', '強力買進', '買進')
          AND entry_price > 0
        ORDER BY trade_date ASC
    """).fetchall()
    vconn.close()

    mconn = sqlite3.connect(MARKET_DB, timeout=10)
    bars_cache = {}
    for sym in {r[1] for r in passed_rows}:
        rows = mconn.execute("""
            SELECT date, low, close, ma60
            FROM daily_bars
            WHERE symbol = ?
            ORDER BY date ASC
        """, (sym,)).fetchall()
        # 計算 MA30
        enriched = []
        closes = []
        for dt, lo, cl, m60 in rows:
            closes.append(float(cl or 0.0))
            ma30 = sum(closes[-30:]) / len(closes[-30:]) if closes else 0.0
            enriched.append((dt, float(lo or cl or 0.0), float(cl or 0.0), float(m60 or 0.0), ma30))
        bars_cache[sym] = enriched
    mconn.close()

    tracks = {
        "A_現行雙軌": [],
        "B_固定7%停損": [],
        "C_MA30移動停損": [],
        "D_移動停損10%": [],
        "E_時間停損20日": [],
    }
    matched_samples = 0

    for td, sym, ep, _ in passed_rows:
        bars = bars_cache.get(sym, [])
        idx = next((i for i, b in enumerate(bars) if b[0] >= td), None)
        if idx is None or idx >= len(bars) - 1:
            continue
        matched_samples += 1
        entry_low = bars[idx][1]
        fwd = bars[idx + 1:]

        # Track A: 50% 破買進日低點 / 50% 收盤破 60MA
        exit_a1_ret, exit_a1_days = None, len(fwd)
        exit_a2_ret, exit_a2_days = None, len(fwd)
        for d_i, (_, _, cl, m60, _) in enumerate(fwd, 1):
            if exit_a1_ret is None and cl < entry_low:
                exit_a1_ret = (cl - ep) / ep * 100.0
                exit_a1_days = d_i
            if exit_a2_ret is None and m60 > 0 and cl < m60:
                exit_a2_ret = (cl - ep) / ep * 100.0
                exit_a2_days = d_i
        last_cl = fwd[-1][2]
        last_ret = (last_cl - ep) / ep * 100.0
        if exit_a1_ret is None:
            exit_a1_ret = last_ret
        if exit_a2_ret is None:
            exit_a2_ret = last_ret
        tracks["A_現行雙軌"].append((round(0.5 * exit_a1_ret + 0.5 * exit_a2_ret, 2), round(0.5 * exit_a1_days + 0.5 * exit_a2_days, 1)))

        # Track B: 固定 7% 停損
        exit_b_ret, exit_b_days = last_ret, len(fwd)
        for d_i, (_, _, cl, _, _) in enumerate(fwd, 1):
            if cl <= ep * 0.93:
                exit_b_ret = (cl - ep) / ep * 100.0
                exit_b_days = d_i
                break
        tracks["B_固定7%停損"].append((round(exit_b_ret, 2), exit_b_days))

        # Track C: MA30 移動停損
        exit_c_ret, exit_c_days = last_ret, len(fwd)
        for d_i, (_, _, cl, _, ma30) in enumerate(fwd, 1):
            if ma30 > 0 and cl < ma30:
                exit_c_ret = (cl - ep) / ep * 100.0
                exit_c_days = d_i
                break
        tracks["C_MA30移動停損"].append((round(exit_c_ret, 2), exit_c_days))

        # Track D: 10% 移動停損 (Trailing Stop from Peak)
        exit_d_ret, exit_d_days = last_ret, len(fwd)
        peak_p = ep
        for d_i, (_, _, cl, _, _) in enumerate(fwd, 1):
            if cl > peak_p:
                peak_p = cl
            if cl <= peak_p * 0.90:
                exit_d_ret = (cl - ep) / ep * 100.0
                exit_d_days = d_i
                break
        tracks["D_移動停損10%"].append((round(exit_d_ret, 2), exit_d_days))

        # Track E: 20 日時間停損
        if len(fwd) >= 20:
            cl_20 = fwd[19][2]
            exit_e_ret, exit_e_days = (cl_20 - ep) / ep * 100.0, 20
        else:
            exit_e_ret, exit_e_days = last_ret, len(fwd)
        tracks["E_時間停損20日"].append((round(exit_e_ret, 2), exit_e_days))

    summary = {}
    for name, items in tracks.items():
        if not items:
            summary[name] = {"trades": 0, "win_rate_pct": 0.0, "avg_ret_pct": 0.0, "max_drawdown_pct": 0.0, "avg_hold_days": 0.0}
            continue
        rets = [x[0] for x in items]
        days = [x[1] for x in items]
        wr = round(sum(1 for r in rets if r > 0) / len(rets) * 100.0, 1)
        avg = round(sum(rets) / len(rets), 2)
        mdd = round(abs(min(0.0, min(rets))), 2)
        avg_d = round(sum(days) / len(days), 1)
        summary[name] = {"trades": len(items), "win_rate_pct": wr, "avg_ret_pct": avg, "max_drawdown_pct": mdd, "avg_hold_days": avg_d}

    os.makedirs(MUSE_DIR, exist_ok=True)
    lines = [
        "# 衛星出場五臂對照回測報告（Shadow Backtest Only）",
        "",
        f"- **更新時間**：`{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
        f"- **回測樣本**：`gen31_rsi_vault.db` 內所有 `passed_buy` 訊號（共 `{len(passed_rows)}` 筆，成功對齊 `market_history.db` 日K線 **`{matched_samples}` 筆**）。",
        "- **紅線聲明**：僅做回測對照，**完全不更動正式雙軌出場規則**。",
        "",
        "| 出場軌道 | 樣本數 | 勝率% | 平均報酬% | 單筆最大回撤% | 平均持有天數 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for name, st in summary.items():
        lines.append(f"| **{name}** | `{st['trades']}` | `{st['win_rate_pct']}%` | `{st['avg_ret_pct']:+.2f}%` | `-{st['max_drawdown_pct']:.2f}%` | `{st['avg_hold_days']} 天` |")

    lines.append("")
    lines.append("> *註：樣本區間涵蓋 2026-11-26 至今（空頭高波動環境）。依 2026-12-15 預註冊規範，新樣本 **N < 30 僅作平行紀錄，待 N >= 30 再做統計結論**。*")
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return {"matched_samples": matched_samples, "tracks": summary}


if __name__ == "__main__":
    print(run_exit_shadow_backtest())
