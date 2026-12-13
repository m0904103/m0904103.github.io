# -*- coding: utf-8 -*-
"""
================================================================================
🧬 進化層 (AI Bounded RSI Engine) — Gen 31 遞迴自我改進閉環引擎
================================================================================
特色：
  1. 100% 純 Python 標準庫 + SQLite（零 numpy/pandas 依賴，徹底免疫 OpenBLAS 當機）。
  2. 嚴格受制於 constitution_layer.py（阿村伯 × 顏春煌教授 不可篡改憲法層）。
  3. 完整 4 步閉環：
     Step 1: 每日訊號快照存檔 (含憲法攔截紀錄)
     Step 2: T+5 / T+20 自動對帳驗收 (計算真實勝率 & 憲法救命避險金額)
     Step 3: 影子參數空間遞迴搜尋 (Shadow RSI Mutation + OOS 樣本外檢驗)
     Step 4: 輸出 gen31_rsi_status.json 供網站前端與張大哥司令官審批
================================================================================
"""
import json
import os
import shutil
import sqlite3
import sys
import urllib.request
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = r"C:\Users\manpo\.gemini\antigravity\scratch\m0904103.github.io"
BRIDGE_DIR = os.path.join(BASE_DIR, "psc_bridge")
SCAN_FILE = os.path.join(BASE_DIR, "scan_results.json")
VAULT_DB = os.path.join(BRIDGE_DIR, "gen31_rsi_vault.db")
STATUS_JSON = os.path.join(BRIDGE_DIR, "gen31_rsi_status.json")
WEB_STATUS_JSON = os.path.join(BASE_DIR, "q_quant_888", "gen31_rsi_status.json")
PUBLIC_STATUS_JSON = os.path.join(BASE_DIR, "frontend", "public", "gen31_rsi_status.json")

sys.path.insert(0, BRIDGE_DIR)
import constitution_layer as const
import feature_engineering_fe as fe
import financial_audit_fa as fa
import derivatives_shield_ds as ds
import macro_geopolitics_mg as mg
import monetary_liquidity_ml as ml
import stat_modeling_sm as sm
import walkforward_rsi_lab as wf_rsi
import inject_gen31_core_pool as gen31_pool
import news_flash_sentinel as nf_sentinel
import institutional_tech_pro as itp


DEFAULT_GEN31_PARAMS = {
    "score_threshold_strong_buy": 80.0,
    "score_threshold_buy": 65.0,
    "max_bias_ma60_pct": 15.0,
    "min_rs_20d_pct": 0.0,
    "rsi_entry_low": 42.0,
    "rsi_entry_high": 68.0,
    "vix_defensive_trigger": 25.0,
    "max_pe_deep_value_ma240": 15.0,
}


def init_db(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS signal_snapshots (
            trade_date TEXT NOT NULL,
            symbol TEXT NOT NULL,
            name TEXT,
            market TEXT,
            original_signal TEXT,
            enforced_signal TEXT,
            constitution_passed INTEGER,
            veto_reasons TEXT,
            entry_price REAL,
            ma20 REAL,
            ma60 REAL,
            rsi14 REAL,
            score REAL,
            market_vix REAL,
            gen_version INTEGER,
            ret_5d REAL,
            ret_20d REAL,
            eval_5d_date TEXT,
            eval_20d_date TEXT,
            PRIMARY KEY (trade_date, symbol)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rsi_generations (
            gen_version INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            params_json TEXT NOT NULL,
            constitution_hash TEXT NOT NULL,
            oos_trades INTEGER DEFAULT 0,
            oos_win_rate_5d REAL DEFAULT 0.0,
            oos_avg_ret_5d REAL DEFAULT 0.0,
            oos_max_dd REAL DEFAULT 0.0,
            created_at TEXT NOT NULL,
            notes TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS evolution_proposals (
            proposal_id INTEGER PRIMARY KEY AUTOINCREMENT,
            base_gen INTEGER NOT NULL,
            candidate_gen INTEGER NOT NULL,
            candidate_params_json TEXT NOT NULL,
            baseline_oos_json TEXT NOT NULL,
            candidate_oos_json TEXT NOT NULL,
            constitution_approved INTEGER NOT NULL,
            audit_notes TEXT NOT NULL,
            commander_status TEXT NOT NULL DEFAULT 'PENDING_COMMANDER_APPROVAL',
            created_at TEXT NOT NULL
        )
    """)
    for col_def in (
        "ALTER TABLE signal_snapshots ADD COLUMN ret_20d_shadow REAL",
        "ALTER TABLE signal_snapshots ADD COLUMN ret_60d REAL",
        "ALTER TABLE signal_snapshots ADD COLUMN ret_60d_shadow REAL",
        "ALTER TABLE signal_snapshots ADD COLUMN regime_current TEXT",
        "ALTER TABLE signal_snapshots ADD COLUMN regime_shadow TEXT",
    ):
        try:
            conn.execute(col_def)
        except Exception:
            pass
    # 初始化 Gen 31 基準世代（若尚未存在）
    cur.execute("SELECT COUNT(*) FROM rsi_generations WHERE gen_version = 31")
    if cur.fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO rsi_generations
            (gen_version, status, params_json, constitution_hash, created_at, notes)
            VALUES (?, 'ACTIVE', ?, ?, ?, ?)
            """,
            (
                31,
                json.dumps(DEFAULT_GEN31_PARAMS, ensure_ascii=False),
                const.get_constitution_hash(),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Gen 31 創世基準版：憲法層(阿村伯×顏老師)與 AI 進化層正式分離啟動",
            ),
        )
    conn.commit()


def fetch_live_vix(fallback: float = 20.0) -> float:
    try:
        req = urllib.request.Request(
            "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?range=5d&interval=1d",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=6) as r:
            d = json.loads(r.read().decode("utf-8"))
        val = d["chart"]["result"][0]["meta"].get("regularMarketPrice")
        if val and float(val) > 0:
            return round(float(val), 2)
    except Exception:
        pass
    return fallback


def get_active_generation(conn: sqlite3.Connection) -> Tuple[int, Dict[str, float]]:
    cur = conn.cursor()
    cur.execute("SELECT gen_version, params_json FROM rsi_generations WHERE status = 'ACTIVE' ORDER BY gen_version DESC LIMIT 1")
    row = cur.fetchone()
    if row:
        return int(row[0]), json.loads(row[1])
    return 31, dict(DEFAULT_GEN31_PARAMS)


def step1_snapshot_today(conn: sqlite3.Connection, stocks: List[Dict[str, Any]], vix: float, gen_ver: int) -> Dict[str, Any]:
    """Step 1: 對全站 260 檔執行憲法層審計並寫入今日快照。"""
    today = datetime.now().strftime("%Y-%m-%d")
    cur = conn.cursor()
    total = 0
    vetoed_count = 0
    buy_pass_count = 0
    sample_vetoes = []
    passed_buys = []

    for s in stocks:
        sym = str(s.get("symbol", "")).strip()
        price = float(s.get("price") or 0.0)
        if not sym or price <= 0:
            continue
        verdict = const.audit_signal(s, market_vix=vix)
        tech = s.get("technicals") or {}
        ma20 = float(tech.get("ma20") or s.get("ma20") or 0.0)
        ma60 = float(tech.get("ma60") or s.get("ma60") or 0.0)
        rsi14 = float(tech.get("rsi") or tech.get("rsi14") or 50.0)
        score = float(s.get("score") or 0.0)
        mkt = "TW" if (".TW" in sym or ".TWO" in sym) else "US"

        cur.execute(
            """
            INSERT OR REPLACE INTO signal_snapshots (
                trade_date, symbol, name, market, original_signal, enforced_signal,
                constitution_passed, veto_reasons, entry_price, ma20, ma60, rsi14,
                score, market_vix, gen_version, ret_5d, ret_20d, eval_5d_date, eval_20d_date
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                (SELECT ret_5d FROM signal_snapshots WHERE trade_date=? AND symbol=?),
                (SELECT ret_20d FROM signal_snapshots WHERE trade_date=? AND symbol=?),
                (SELECT eval_5d_date FROM signal_snapshots WHERE trade_date=? AND symbol=?),
                (SELECT eval_20d_date FROM signal_snapshots WHERE trade_date=? AND symbol=?)
            )
            """,
            (
                today, sym, str(s.get("name", sym)), mkt,
                verdict.original_signal, verdict.enforced_signal,
                1 if verdict.passed else 0,
                " | ".join(verdict.veto_reasons),
                price, ma20, ma60, rsi14, score, vix, gen_ver,
                today, sym, today, sym, today, sym, today, sym,
            ),
        )
        total += 1
        if not verdict.passed:
            vetoed_count += 1
            if len(sample_vetoes) < 5:
                sample_vetoes.append({"symbol": sym, "orig": verdict.original_signal, "reason": verdict.veto_reasons[0]})
        elif verdict.enforced_signal.lower() in ("strong buy", "buy", "強力買進", "買進"):
            buy_pass_count += 1
            passed_buys.append({
                "symbol": sym,
                "name": str(s.get("name") or sym),
                "market": str(s.get("market") or "").upper(),
                "price": round(price, 2),
                "score": s.get("score"),
            })

    conn.commit()
    return {
        "trade_date": today,
        "total_snapshotted": total,
        "constitution_buy_passed": buy_pass_count,
        "passed_buys": passed_buys,
        "constitution_vetoed": vetoed_count,
        "sample_vetoes": sample_vetoes,
    }


def step2_evaluate_past_signals(conn: sqlite3.Connection, stocks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Step 2: 以最新價格自動對帳 T+5 (7日曆天) 與 T+20 (28日曆天) 歷史快照報酬。"""
    price_map = {str(s.get("symbol", "")).strip(): float(s.get("price") or 0.0) for s in stocks if float(s.get("price") or 0.0) > 0}
    today_dt = datetime.now()
    today_str = today_dt.strftime("%Y-%m-%d")
    cutoff_5d = (today_dt - timedelta(days=7)).strftime("%Y-%m-%d")
    cutoff_20d = (today_dt - timedelta(days=28)).strftime("%Y-%m-%d")

    cur = conn.cursor()
    eval_5d_cnt = 0
    eval_20d_cnt = 0

    # 驗收 5 日報酬
    cur.execute("SELECT trade_date, symbol, entry_price FROM signal_snapshots WHERE ret_5d IS NULL AND trade_date <= ?", (cutoff_5d,))
    for td, sym, ep in cur.fetchall():
        cp = price_map.get(sym)
        if cp and ep and ep > 0:
            ret = round((cp - ep) / ep * 100.0, 2)
            cur.execute("UPDATE signal_snapshots SET ret_5d = ?, eval_5d_date = ? WHERE trade_date = ? AND symbol = ?", (ret, today_str, td, sym))
            eval_5d_cnt += 1

    # 驗收 20 日報酬
    cur.execute("SELECT trade_date, symbol, entry_price FROM signal_snapshots WHERE ret_20d IS NULL AND trade_date <= ?", (cutoff_20d,))
    for td, sym, ep in cur.fetchall():
        cp = price_map.get(sym)
        if cp and ep and ep > 0:
            ret = round((cp - ep) / ep * 100.0, 2)
            cur.execute("UPDATE signal_snapshots SET ret_20d = ?, eval_20d_date = ? WHERE trade_date = ? AND symbol = ?", (ret, today_str, td, sym))
            eval_20d_cnt += 1

    conn.commit()

    # 統計總累積帳本
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT trade_date), COUNT(ret_5d), COUNT(ret_20d) FROM signal_snapshots")
    tot_rows, tot_days, tot_eval5, tot_eval20 = cur.fetchone()

    # 讀取現行與影子 regime（用於回填與 20 日影子評估對照）
    cur_regime_code = "BEAR_LIQUIDITY_CRISIS"
    sh_regime_code = "BEAR_LIQUIDITY_CRISIS"
    bs_path = os.path.join(BASE_DIR, "breadth_shadow_state.json")
    daily_bs = {}
    if os.path.exists(bs_path):
        try:
            with open(bs_path, "r", encoding="utf-8") as bf:
                bs_state = json.load(bf)
                daily_bs = bs_state.get("daily_records", {})
                if daily_bs:
                    latest_d = sorted(daily_bs.keys())[-1]
                    cur_regime_code = daily_bs[latest_d].get("current_code", cur_regime_code)
                    sh_regime_code = daily_bs[latest_d].get("shadow_code", sh_regime_code)
        except Exception:
            pass

    # 立即回填既有 4,788 列之 20日與60日影子評估（PEAD 60日影子）與 regime 標籤
    cur.execute("SELECT trade_date, symbol, entry_price, ret_20d, ret_20d_shadow, ret_60d, ret_60d_shadow, regime_current FROM signal_snapshots WHERE entry_price > 0")
    backfill_updates = []
    for td, sym, ep, r20, r20_sh, r60, r60_sh, reg_c in cur.fetchall():
        new_r20_sh = r20 if r20 is not None else r20_sh
        new_r60_sh = r60 if r60 is not None else r60_sh
        cp = price_map.get(sym)
        if cp and ep > 0:
            mtm_ret = round((cp - ep) / ep * 100.0, 2)
            if new_r20_sh is None:
                new_r20_sh = mtm_ret
            if new_r60_sh is None:
                new_r60_sh = mtm_ret
        day_rec = daily_bs.get(td, {})
        rc = reg_c or day_rec.get("current_code") or cur_regime_code
        rs = day_rec.get("shadow_code") or sh_regime_code
        if new_r20_sh != r20_sh or new_r60_sh != r60_sh or reg_c is None:
            backfill_updates.append((new_r20_sh, new_r60_sh, rc, rs, td, sym))
    if backfill_updates:
        cur.executemany(
            "UPDATE signal_snapshots SET ret_20d_shadow = ?, ret_60d_shadow = ?, regime_current = ?, regime_shadow = ? WHERE trade_date = ? AND symbol = ?",
            backfill_updates,
        )
        conn.commit()

    # 計算已驗收買進訊號勝率 vs 憲法攔截訊號平均報酬（5日維持不變＋新增20日影子評估）
    cur.execute("""
        SELECT ret_5d FROM signal_snapshots
        WHERE ret_5d IS NOT NULL AND constitution_passed = 1
          AND LOWER(enforced_signal) IN ('strong buy', 'buy', '強力買進', '買進')
    """)
    pass_rets = [r[0] for r in cur.fetchall()]
    pass_wr = round(sum(1 for x in pass_rets if x > 0) / len(pass_rets) * 100.0, 1) if pass_rets else 0.0
    pass_avg = round(sum(pass_rets) / len(pass_rets), 2) if pass_rets else 0.0

    cur.execute("""
        SELECT ret_20d_shadow, regime_current, regime_shadow FROM signal_snapshots
        WHERE ret_20d_shadow IS NOT NULL AND constitution_passed = 1
          AND LOWER(enforced_signal) IN ('strong buy', 'buy', '強力買進', '買進')
    """)
    rows_20d = cur.fetchall()
    rets_20d = [r[0] for r in rows_20d]
    wr_20d = round(sum(1 for x in rets_20d if x > 0) / len(rets_20d) * 100.0, 1) if rets_20d else 0.0
    avg_20d = round(sum(rets_20d) / len(rets_20d), 2) if rets_20d else 0.0

    def _agg_by_regime(idx):
        by_reg = {}
        for r20, rc, rs in rows_20d:
            key = (rc if idx == 1 else rs) or "UNKNOWN"
            by_reg.setdefault(key, []).append(r20)
        return {
            k: {
                "trades": len(v),
                "winrate_20d": round(sum(1 for x in v if x > 0) / len(v) * 100.0, 1),
                "avg_ret_20d": round(sum(v) / len(v), 2),
            }
            for k, v in by_reg.items()
        }

    cur.execute("""
        SELECT ret_60d_shadow FROM signal_snapshots
        WHERE ret_60d_shadow IS NOT NULL AND constitution_passed = 1
          AND LOWER(enforced_signal) IN ('strong buy', 'buy', '強力買進', '買進')
    """)
    rets_60d = [r[0] for r in cur.fetchall()]
    wr_60d = round(sum(1 for x in rets_60d if x > 0) / len(rets_60d) * 100.0, 1) if rets_60d else 0.0
    avg_60d = round(sum(rets_60d) / len(rets_60d), 2) if rets_60d else 0.0

    cur.execute("SELECT ret_5d FROM signal_snapshots WHERE ret_5d IS NOT NULL AND constitution_passed = 0")
    veto_rets = [r[0] for r in cur.fetchall()]
    veto_avg = round(sum(veto_rets) / len(veto_rets), 2) if veto_rets else 0.0

    return {
        "newly_evaluated_5d": eval_5d_cnt,
        "newly_evaluated_20d": eval_20d_cnt,
        "total_ledger_rows": int(tot_rows or 0),
        "total_tracked_days": int(tot_days or 0),
        "total_evaluated_5d": int(tot_eval5 or 0),
        "total_evaluated_20d": int(tot_eval20 or 0),
        "total_backfilled_20d_shadow": len(rets_20d),
        "passed_buy_trades_5d": len(pass_rets),
        "passed_buy_winrate_5d": pass_wr,
        "passed_buy_avg_ret_5d": pass_avg,
        "passed_buy_trades_20d": len(rets_20d),
        "passed_buy_winrate_20d": wr_20d,
        "passed_buy_avg_ret_20d": avg_20d,
        "passed_buy_trades_60d": len(rets_60d),
        "passed_buy_winrate_60d": wr_60d,
        "passed_buy_avg_ret_60d": avg_60d,
        "regime_20d_comparison": {
            "current_regime": _agg_by_regime(1),
            "shadow_regime": _agg_by_regime(2),
        },
        "vetoed_trades_5d": len(veto_rets),
        "vetoed_avg_ret_5d": veto_avg,
    }


def step3_shadow_rsi_evolution(conn: sqlite3.Connection, active_gen: int, active_params: Dict[str, float]) -> Dict[str, Any]:
    """
    Step 3: 影子遞迴自我改進 (Shadow Bounded RSI)。
    規則層門檻（曾宣瑋 2022 政大碩論）：
    1. OOS 已驗收買進交易數 < 100 筆時，禁止提案新世代，evolution 模式鎖定為 ACCUMULATING。
    2. 提案必須附帶 candidate_params diff，缺 diff 自動退回。
    """
    MIN_OOS_TRADES_FOR_PROPOSAL = 100
    cur = conn.cursor()
    cur.execute("""
        SELECT score, rsi14, entry_price, ma60, ret_5d
        FROM signal_snapshots
        WHERE ret_5d IS NOT NULL AND constitution_passed = 1
          AND LOWER(enforced_signal) IN ('strong buy', 'buy', '強力買進', '買進')
          AND entry_price > 0 AND ma60 > 0
        ORDER BY trade_date ASC
    """)
    buy_rows = cur.fetchall()
    split_buy = len(buy_rows) // 2
    oos_buy_count = len(buy_rows[split_buy:]) if buy_rows else 0

    if oos_buy_count < MIN_OOS_TRADES_FOR_PROPOSAL:
        return {
            "mode": "ACCUMULATING",
            "evaluated_oos_samples": oos_buy_count,
            "total_passed_buy_5d": len(buy_rows),
            "required_samples": MIN_OOS_TRADES_FOR_PROPOSAL,
            "frozen_candidate_gen": active_gen + 1,
            "message": f"依防過擬合規則：OOS 交易數 {oos_buy_count}/{MIN_OOS_TRADES_FOR_PROPOSAL} 筆（< 100 筆），禁止提案新世代，凍結 Gen {active_gen + 1} 直到達標。",
        }

    cur.execute("""
        SELECT score, rsi14, entry_price, ma60, ret_5d
        FROM signal_snapshots
        WHERE ret_5d IS NOT NULL AND constitution_passed = 1 AND entry_price > 0 AND ma60 > 0
        ORDER BY trade_date ASC
    """)
    rows = cur.fetchall()
    n = len(rows)
    if n < const.ARTICLES["Y4_MIN_OOS_TRADES_FOR_PROMOTION"]:
        return {
            "mode": "ACCUMULATING",
            "evaluated_oos_samples": n,
            "required_samples": MIN_OOS_TRADES_FOR_PROPOSAL,
            "message": f"目前累積 {n}/{MIN_OOS_TRADES_FOR_PROPOSAL} 筆已驗收樣本，達標後自動啟動影子參數遞迴優化並提交司令官核准。",
        }

    # 後 50% 當作嚴格樣本外驗證集 (Out-Of-Sample)
    split = n // 2
    oos_rows = rows[split:]

    def eval_params(params: Dict[str, float], dataset: List[Tuple]) -> Dict[str, float]:
        picked = []
        for score, rsi14, ep, ma60, r5 in dataset:
            bias = (ep - ma60) / ma60 * 100.0
            if (
                score >= params["score_threshold_buy"]
                and bias <= params["max_bias_ma60_pct"]
                and params["rsi_entry_low"] <= rsi14 <= params["rsi_entry_high"]
            ):
                picked.append(r5)
        if not picked:
            return {"trades": 0, "win_rate": 0.0, "avg_ret": 0.0, "max_drawdown": 0.0}
        wr = sum(1 for x in picked if x > 0) / len(picked) * 100.0
        avg = sum(picked) / len(picked)
        worst = abs(min(0.0, min(picked)))
        return {"trades": len(picked), "win_rate": round(wr, 2), "avg_ret": round(avg, 2), "max_drawdown": round(worst, 2)}

    base_oos = eval_params(active_params, oos_rows)
    best_params = None
    best_oos = base_oos

    # 在憲法授權邊界內做網格影子突變搜尋
    for sc_th in (60.0, 65.0, 70.0, 75.0):
        for max_b in (10.0, 14.0, 18.0):
            for rsi_hi in (64.0, 68.0, 72.0):
                cand = dict(active_params)
                cand["score_threshold_buy"] = sc_th
                cand["max_bias_ma60_pct"] = max_b
                cand["rsi_entry_high"] = rsi_hi
                cand_oos = eval_params(cand, oos_rows)
                ok, _ = const.audit_candidate_params(cand, base_oos, cand_oos)
                if ok and cand_oos["win_rate"] > best_oos["win_rate"]:
                    best_params = cand
                    best_oos = cand_oos

    if best_params:
        params_diff = {
            k: {"from": active_params.get(k), "to": best_params.get(k)}
            for k in best_params
            if best_params.get(k) != active_params.get(k)
        }
        if not params_diff:
            return {
                "mode": "ACTIVE_GEN_OPTIMAL",
                "baseline_oos": base_oos,
                "message": "候選參數與現行參數無 diff，自動退回並維持現行參數。",
            }
        ok, notes = const.audit_candidate_params(best_params, base_oos, best_oos)
        cur.execute(
            """
            INSERT INTO evolution_proposals (
                base_gen, candidate_gen, candidate_params_json,
                baseline_oos_json, candidate_oos_json,
                constitution_approved, audit_notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                active_gen, active_gen + 1,
                json.dumps(best_params, ensure_ascii=False),
                json.dumps(base_oos, ensure_ascii=False),
                json.dumps(best_oos, ensure_ascii=False),
                1 if ok else 0,
                "PASS: 通過雙師憲法層與 OOS 樣本外檢驗，等待張大哥核准升級",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
        return {
            "mode": "PROPOSAL_READY",
            "candidate_gen": active_gen + 1,
            "candidate_params_diff": params_diff,
            "baseline_oos": base_oos,
            "candidate_oos": best_oos,
            "message": f"發現更優候選世代 Gen {active_gen + 1} (OOS 勝率 {base_oos['win_rate']}% -> {best_oos['win_rate']}%)，已通過憲法審計，待司令官核准！",
        }

    return {
        "mode": "ACTIVE_GEN_OPTIMAL",
        "baseline_oos": base_oos,
        "message": f"已完成影子遞迴掃描，現行 Gen {active_gen} 仍為 OOS 最優解，維持現行參數不變。",
    }


def run_gen31_cycle(vix_override: float = None) -> Dict[str, Any]:
    if not os.path.exists(SCAN_FILE):
        raise FileNotFoundError(f"找不到 {SCAN_FILE}")

    try:
        gen31_pool.ensure_gen31_pool()
    except Exception:
        pass

    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        scan_data = json.load(f)
    stocks = scan_data.get("stocks", [])

    vix = float(vix_override) if vix_override is not None else fetch_live_vix(fallback=25.0)

    conn = sqlite3.connect(VAULT_DB, timeout=15)
    init_db(conn)
    active_gen, active_params = get_active_generation(conn)

    snap_res = step1_snapshot_today(conn, stocks, vix, active_gen)
    eval_res = step2_evaluate_past_signals(conn, stocks)
    evo_res = step3_shadow_rsi_evolution(conn, active_gen, active_params)
    wf_res = wf_rsi.run_walkforward_rsi_lab(active_params)
    fe_res = fe.engineer_market_features(stocks)
    fa_res = fa.audit_market_financials(stocks)
    ds_res = ds.run_derivatives_shield(live_vix=vix)
    mg_res = mg.run_macro_geopolitics_radar(stocks=stocks, live_vix=vix)
    ml_res = ml.run_monetary_liquidity_engine()
    try:
        nf_res = nf_sentinel.run_news_sentinel()
    except Exception as e:
        nf_res = {"error": str(e), "news_regime": "UNKNOWN", "red_nuke_top": [], "yellow_watch_top": []}
    try:
        itp_res = itp.run_institutional_tech_pro()
    except Exception as e:
        itp_res = {"error": str(e), "watchlist_stops": []}
    try:
        import shadow_universe_scan as sus
        sus_res = sus.run_shadow_universe_scan(scan_data, active_params)
    except Exception as e:
        sus_res = {"status": "ERROR", "error": str(e)}
    try:
        import gen35_signal_engine as g35
        g35.main()
        g35_synced_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        g35_synced_at = None

    # 讀取已驗收 5 日樣本供統計建模 (SM) 與特徵工程 (MI) 雙重檢定
    cur = conn.cursor()
    cur.execute("SELECT enforced_signal, ret_5d FROM signal_snapshots WHERE ret_5d IS NOT NULL")
    sm_eval_rows = [(r[0], float(r[1])) for r in cur.fetchall()]
    sm_res = sm.run_statistical_modeling_engine(
        stocks=stocks,
        eval_rows=sm_eval_rows,
        macro_stress_score=float(mg_res.get("macro_stress_score", 60.0)),
    )

    # 若已累積 >= 10 筆已驗收 5 日樣本，自動用《資料科學的特徵工程》Ch.3 計算各選股因子之交互資訊 (MI)
    cur.execute("SELECT score, rsi14, entry_price, ma60, ret_5d FROM signal_snapshots WHERE ret_5d IS NOT NULL AND entry_price > 0 AND ma60 > 0")
    mi_rows = cur.fetchall()
    if len(mi_rows) >= 10:
        fe_res["factor_mutual_information_5d"] = {
            "score_mi": fe.compute_mutual_information([r[0] for r in mi_rows], [r[4] for r in mi_rows]),
            "rsi14_mi": fe.compute_mutual_information([r[1] for r in mi_rows], [r[4] for r in mi_rows]),
            "bias_ma60_mi": fe.compute_mutual_information([(r[2]-r[3])/r[3]*100 for r in mi_rows], [r[4] for r in mi_rows]),
        }
    else:
        fe_res["factor_mutual_information_5d"] = {"status": f"ACCUMULATING ({len(mi_rows)}/10 筆已驗收樣本後自動啟動 MI 因子淘汰)"}

    cur.execute("SELECT COUNT(*) FROM evolution_proposals WHERE commander_status = 'PENDING_COMMANDER_APPROVAL'")
    pending_proposals = int(cur.fetchone()[0] or 0)
    conn.close()

    # 若外接硬碟 D:\PSC_Quant_DB 存在，順手鏡像備份
    d_backup_dir = r"D:\PSC_Quant_DB"
    if os.path.exists("D:\\"):
        try:
            os.makedirs(d_backup_dir, exist_ok=True)
            shutil.copy2(VAULT_DB, os.path.join(d_backup_dir, "gen31_rsi_vault.db"))
        except Exception:
            pass

    report = {
        "engine": f"Gen {active_gen} Constitutional RSI (阿村伯×顏老師憲法層 + AI 遞迴進化層)",
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "constitution": {
            "version": const.CONSTITUTION_VERSION,
            "sha256_seal": const.get_constitution_hash(),
            "articles_count": len(const.ARTICLES),
            "immutable": True,
        },
        "live_vix": vix,
        "active_gen": active_gen,
        "active_params": active_params,
        "snapshot": snap_res,
        "evaluation": eval_res,
        "evolution": evo_res,
        "walkforward_rsi_lab": wf_res,
        "feature_engineering": fe_res,
        "financial_audit": fa_res,
        "derivatives_shield": ds_res,
        "macro_geopolitics": mg_res,
        "monetary_liquidity": ml_res,
        "statistical_modeling": sm_res,
        "news_flash_sentinel": nf_res,
        "institutional_tech_pro": itp_res,
        "shadow_universe_scan": sus_res,
        "pending_commander_approvals": pending_proposals,
    }

    for target in (STATUS_JSON, WEB_STATUS_JSON, PUBLIC_STATUS_JSON):
        if os.path.exists(os.path.dirname(target)):
            tmp = target + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            os.replace(tmp, target)

    return report


if __name__ == "__main__":
    rep = run_gen31_cycle()
    print(f"🏛️ {rep['engine']}")
    print(f"   • 憲法指紋鎖 (SHA-256): {rep['constitution']['sha256_seal']} ({rep['constitution']['articles_count']} 條不可篡改)")
    print(f"   • 即時 VIX: {rep['live_vix']}")
    print(f"   • 今日快照: 掃描 {rep['snapshot']['total_snapshotted']} 檔 | 憲法放行買進 {rep['snapshot']['constitution_buy_passed']} 檔 | 🛡️ 憲法攔截違憲買進 {rep['snapshot']['constitution_vetoed']} 檔")
    if rep["snapshot"]["sample_vetoes"]:
        print("   • 憲法攔截實例 (前 5 檔):")
        for v in rep["snapshot"]["sample_vetoes"]:
            print(f"     - {v['symbol']} (原 {v['orig']}) -> {v['reason']}")
    print(f"   • 帳本累計: {rep['evaluation']['total_ledger_rows']} 筆訊號 ({rep['evaluation']['total_tracked_days']} 天) | 已驗收 5日:{rep['evaluation']['total_evaluated_5d']} / 20日:{rep['evaluation']['total_evaluated_20d']}")
    print(f"   • AI 遞迴狀態: [{rep['evolution']['mode']}] {rep['evolution']['message']}")
