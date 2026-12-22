# -*- coding: utf-8 -*-
"""
買進風險閘門拆台美版（影子版，不動任何正式買進規則與參數）
1. 美股防禦股名單制半倉：免台指期外資淨空連坐（僅看美股自身季線與美股大盤條件）。
2. 台股三段緩衝影子記錄（一個月）：季線下 3% 內半倉，含手續費非重疊月度統計。
3. -70,000 口保留，加 252 日滾動 Z-score 平行記錄。
4. RSI 遞迴自我優化護欄登錄：每輪一假設、OOS 判定、連輸兩輪停、最多五輪、全影子不動正式參數。
"""

import json
import math
import sqlite3
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(r"C:\Users\manpo\.gemini\antigravity\scratch\m0904103.github.io")
SCAN_PATH = BASE_DIR / "q_quant_888" / "scan_results.json"
MUSE_DIR = Path(r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\shadow_opt_20261215")
MUSE_DIR.mkdir(parents=True, exist_ok=True)
LONG_DB = Path(r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\gate_long_20261218\long_sample_twii_tx.db")
OUT_STATE = BASE_DIR / "psc_bridge" / "split_gate_shadow_state.json"
OUT_MD = MUSE_DIR / "split_gate_shadow.md"
REG_PATH = MUSE_DIR / "experiment_registry.json"

US_DEFENSE_LIST = ["PGR", "ITA", "LLY", "COST", "V", "MA", "SGOV"]
TW_ROUND_TRIP_COST = 0.00471  # 0.471% (買 0.0855% + 賣 0.3855%)


def run_split_gate_shadow():
    scan = json.loads(SCAN_PATH.read_text(encoding="utf-8-sig"))
    mr = scan.get("market_regime", {})
    stocks = scan.get("stocks", [])
    stock_map = {s.get("symbol"): s for s in stocks}
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today_str = datetime.now().strftime("%Y-%m-%d")

    # 1. 美股防禦名單制半倉影子（免台指期連坐）
    spy_node = (scan.get("indices") or {}).get("標普500") or {}
    us_breadth = float(mr.get("us_breadth_60ma") or 0.0)
    us_items = []
    for sym in US_DEFENSE_LIST:
        s = stock_map.get(sym, {})
        p = float(s.get("price") or s.get("close") or 0.0)
        ma60 = float(s.get("ma60") or 0.0)
        above60 = (p > ma60 > 0) if sym != "SGOV" else True
        us_items.append({
            "symbol": sym,
            "price": round(p, 2),
            "ma60": round(ma60, 2),
            "above_ma60": above60,
            "shadow_alloc": "HALF_POS_SHADOW (半倉觀察)" if above60 and sym != "SGOV" else ("CASH_SHIELD" if sym == "SGOV" else "GRAY_BELOW_MA60"),
        })

    # 2. 台股三段緩衝影子（季線上正常 / 季線下 3% 內半倉 / 破季線>3% 全鎖）+ 3. Z-score 平行記錄
    z_score_val = None
    oi_latest = mr.get("foreign_oi")
    tw_3band_summary = {}
    if LONG_DB.exists():
        conn = sqlite3.connect(LONG_DB)
        tw_df = pd.read_sql("SELECT date, close FROM twii_daily ORDER BY date ASC", conn)
        oi_df = pd.read_sql("SELECT date, net_oi FROM taifex_foreign_tx_oi ORDER BY date ASC", conn)
        conn.close()

        tw_df["date"] = pd.to_datetime(tw_df["date"])
        tw_df = tw_df.set_index("date").sort_index()
        tw_df["ma60"] = tw_df["close"].rolling(60).mean()
        tw_df["bias60"] = (tw_df["close"] - tw_df["ma60"]) / tw_df["ma60"]
        tw_df["fwd20"] = tw_df["close"].shift(-21) / tw_df["close"].shift(-1) - 1.0

        # 非重疊月度三段緩衝統計（含手續費 0.471% 扣減當有部位時）
        m_idx = tw_df.groupby([tw_df.index.year, tw_df.index.month]).tail(1).index
        m_df = tw_df.loc[m_idx].dropna(subset=["bias60", "fwd20"]).copy()
        for band_name, cond in [
            ("帶一：站上季線 (bias >= 0%)", m_df["bias60"] >= 0.0),
            ("帶二：季線下 3% 內半倉 (-3% <= bias < 0%)", (m_df["bias60"] >= -0.03) & (m_df["bias60"] < 0.0)),
            ("帶三：跌破季線逾 3% 全鎖 (bias < -3%)", m_df["bias60"] < -0.03),
        ]:
            sub = m_df.loc[cond, "fwd20"].values
            net_sub = (sub - TW_ROUND_TRIP_COST) * 100.0
            tw_3band_summary[band_name] = {
                "n_months": int(len(net_sub)),
                "avg_net_ret_20d_pct": round(float(np.mean(net_sub)), 2) if len(net_sub) else None,
                "win_rate_pct": round(float(np.mean(net_sub > 0) * 100.0), 1) if len(net_sub) else None,
                "q05_pct": round(float(np.percentile(net_sub, 5)), 2) if len(net_sub) else None,
            }

        oi_df["date"] = pd.to_datetime(oi_df["date"])
        oi_df = oi_df.set_index("date").sort_index()
        if oi_latest is not None and today_str not in oi_df.index.strftime("%Y-%m-%d"):
            oi_df.loc[pd.to_datetime(today_str), "net_oi"] = float(oi_latest)
            oi_df = oi_df.sort_index()
        roll_mean = oi_df["net_oi"].rolling(252, min_periods=60).mean()
        roll_std = oi_df["net_oi"].rolling(252, min_periods=60).std()
        z_series = (oi_df["net_oi"] - roll_mean) / roll_std.replace(0, np.nan)
        if z_series.notna().any():
            z_score_val = round(float(z_series.dropna().iloc[-1]), 2)
            oi_latest = int(oi_df["net_oi"].iloc[-1])

    # 4. 核准版 RSI 遞迴自我優化護欄紀錄
    rsi_rules = {
        "rule_version": "APPROVED_20261219",
        "one_hypothesis_per_round": True,
        "judge_metric": "OOS",
        "stop_on_consecutive_losses": 2,
        "max_rounds": 5,
        "shadow_only_no_formal_param_change": True,
    }

    state = {
        "updated_at": now_str,
        "as_of": scan.get("quote_as_of") or today_str,
        "us_defense_shadow": {
            "exempt_from_taifex_oi": True,
            "us_breadth_60ma_pct": us_breadth,
            "candidates": us_items,
        },
        "tw_3band_buffer_shadow": {
            "tracking_window_days": 30,
            "round_trip_cost_pct": round(TW_ROUND_TRIP_COST * 100, 3),
            "monthly_non_overlapping_stats": tw_3band_summary,
        },
        "foreign_oi_zscore_parallel": {
            "formal_red_threshold": -70000,
            "latest_oi": oi_latest,
            "z_score_252d": z_score_val,
        },
        "rsi_recursive_guardrails": rsi_rules,
    }
    OUT_STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # 寫入影子報告 MD
    md_lines = [
        f"# 買進風險閘門拆台美版（影子紀錄）({now_str})",
        "",
        "- **紅線聲明**：全影子僅記錄，正式買進規則（方案 C、憲法 `cash_pct`、Gen 32/33/35）完全不變。",
        "",
        "## 一、美股防禦名單制半倉（免台指期外資淨空連坐）",
        f"- **美股 60MA 廣度**：`{us_breadth}%`（美股卡片僅依美股自身 `60MA` 與美股條件判斷灰化）",
        "| 代碼 | 現價 | 60MA | 站上季線 | 影子狀態 |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for it in us_items:
        md_lines.append(f"| `{it['symbol']}` | {it['price']} | {it['ma60']} | {'✅' if it['above_ma60'] else '❌'} | {it['shadow_alloc']} |")

    md_lines += [
        "",
        "## 二、台股三段緩衝影子（季線下 3% 內半倉，非重疊月度含手續費 0.471%）",
        "| 緩衝帶 | 非重疊月數 | 扣費後20日均報酬 | 勝率 | 5% VaR |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    for k, v in tw_3band_summary.items():
        md_lines.append(f"| {k} | {v['n_months']} | `{v['avg_net_ret_20d_pct']}%` | {v['win_rate_pct']}% | `{v['q05_pct']}%` |")

    md_lines += [
        "",
        "## 三、外資淨空 -70,000 保留 ＋ 252 日 Z-score 平行記錄",
        f"- **最新外資淨未平倉**：`{oi_latest}` 口（`-70,000` 保留）｜ **252 日滾動 Z-score**：`{z_score_val}`",
        "",
        "## 四、RSI 遞迴自我優化護欄（已核准鎖定）",
        "- 每輪單一假設｜嚴格 OOS 判定｜連輸 2 輪停止｜最多 5 輪｜全影子不動正式參數。",
    ]
    OUT_MD.write_text("\n".join(md_lines), encoding="utf-8")

    # 更新 experiment_registry.json
    if REG_PATH.exists():
        reg = json.loads(REG_PATH.read_text(encoding="utf-8"))
        exps = reg if isinstance(reg, list) else reg.get("experiments", [])
        if not any(e.get("id") == "EXP_20261223_SPLIT_GATE_SHADOW" for e in exps):
            exps.append({
                "id": "EXP_20261223_SPLIT_GATE_SHADOW",
                "registered_at": now_str,
                "status": "SHADOW_RUNNING_30D",
                "hypothesis": "美股防禦免台指連坐半倉 + 台股季線下3%內半倉三段緩衝 + 外資OI 252d Z-score",
                "rsi_guardrails": rsi_rules,
            })
            if isinstance(reg, list):
                REG_PATH.write_text(json.dumps(exps, ensure_ascii=False, indent=2), encoding="utf-8")
            else:
                reg["experiments"] = exps
                REG_PATH.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"SHADOW_SPLIT_OK | z_score={z_score_val} | us_items={len(us_items)} | tw_bands={len(tw_3band_summary)}")


if __name__ == "__main__":
    run_split_gate_shadow()
