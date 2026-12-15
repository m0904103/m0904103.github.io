# -*- coding: utf-8 -*-
"""
影子優化模組 (2026-12-15 核准 B 級影子實作)
================================================================================
紅線（絕對不動）：
- 憲法 Gen31-Constitution-v1.1、Gen32 active_params、Gen33 凍結狀態
- 外資期貨正式門檻 (-30,000 / RED_ALERT / 60MA 寬度)、cash_pct 邏輯
- Gen35 DM2/DM4 正式權重、既有 3 日寬度影子欄位
本模組僅負責「只記錄、不動作」的平行影子觀測與實驗登錄。
"""

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

BRIDGE_DIR = Path(__file__).resolve().parent
VAULT_DB = BRIDGE_DIR / "gen31_rsi_vault.db"
FOI_STATE_PATH = BRIDGE_DIR / "foreign_oi_5d_shadow_state.json"
SHADOW_MUSE_DIR = Path(
    r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\shadow_opt_20261215"
)


def _load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def evaluate_foreign_oi_5d_surge_shadow(
    foreign_oi: Optional[float],
    trade_date: str,
) -> Dict[str, Any]:
    """
    項目 1：外資台指期 5 日暴衝影子紀錄 (近 5 個交易日變化 <= -10,000 口)。
    不修改正式 -30,000 門檻，僅平行記錄與預註冊追蹤。
    """
    state = _load_json(
        FOI_STATE_PATH,
        {
            "pre_registration": {
                "min_window_trading_days": 60,
                "min_trigger_events": 10,
                "metrics": [
                    "taiex_5d_fwd_ret_pct",
                    "taiex_20d_fwd_ret_pct",
                    "max_drawdown_pct",
                    "lead_days_vs_formal_neg30k",
                ],
                "rule": "oi_5d_change <= -10000",
            },
            "history": {},
            "events": [],
        },
    )

    history: Dict[str, int] = state.setdefault("history", {})

    # 嘗試從 gen31_rsi_vault.db 補齊歷史 foreign_oi（若 state 尚少）
    if len(history) < 10 and VAULT_DB.exists():
        try:
            conn = sqlite3.connect(str(VAULT_DB), timeout=5)
            rows = conn.execute(
                "SELECT DISTINCT trade_date, foreign_oi FROM regime_history "
                "WHERE foreign_oi IS NOT NULL ORDER BY trade_date ASC"
            ).fetchall()
            conn.close()
            for dt_r, oi_r in rows:
                if dt_r and oi_r is not None and dt_r not in history:
                    history[str(dt_r)] = int(float(oi_r))
        except Exception:
            pass

    if foreign_oi is not None and trade_date:
        history[trade_date] = int(float(foreign_oi))

    sorted_dates = sorted(history.keys())
    oi_5d_change: Optional[int] = None
    prev_5d_date: Optional[str] = None
    prev_5d_oi: Optional[int] = None

    if trade_date in history and len(sorted_dates) >= 6:
        idx = sorted_dates.index(trade_date)
        if idx >= 5:
            prev_5d_date = sorted_dates[idx - 5]
            prev_5d_oi = int(history[prev_5d_date])
            oi_5d_change = int(history[trade_date]) - prev_5d_oi

    surge_triggered = bool(oi_5d_change is not None and oi_5d_change <= -10000)
    formal_triggered = bool(foreign_oi is not None and float(foreign_oi) <= -30000)

    events: List[Dict[str, Any]] = state.setdefault("events", [])
    if surge_triggered and trade_date:
        existing = next((e for e in events if e.get("date") == trade_date), None)
        ev_payload = {
            "date": trade_date,
            "oi_5d_change": oi_5d_change,
            "foreign_oi": int(float(foreign_oi)),
            "prev_5d_date": prev_5d_date,
            "prev_5d_oi": prev_5d_oi,
            "shadow_alert": True,
            "formal_threshold_triggered": formal_triggered,
            "reason": existing.get("reason", "") if existing else "",
        }
        if existing is not None:
            existing.update(ev_payload)
        else:
            events.append(ev_payload)

    _save_json(FOI_STATE_PATH, state)

    # 寫入 LocalKnowledge 影子紀錄檔
    try:
        SHADOW_MUSE_DIR.mkdir(parents=True, exist_ok=True)
        lines = [
            "# 外資台指期 5 日暴衝影子紀錄（Shadow Only）",
            "",
            f"- **更新時間**：`{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
            f"- **當日日期**：`{trade_date}` ｜ **外資淨口數**：`{foreign_oi}` ｜ **近5日變化**：`{oi_5d_change}`",
            f"- **影子警示觸發 (<= -10,000)**：`{surge_triggered}` ｜ **正式門檻 (<= -30,000)**：`{formal_triggered}`",
            "",
            "## 預註冊檢驗規格（Pre-Registration）",
            "- **最低檢驗窗口**：`60` 個交易日、且至少 `10` 次觸發事件（目前累積歷史天數：`{}`、觸發事件數：`{}`）".format(
                len(sorted_dates), len(events)
            ),
            "- **評估指標**：觸發後 5 日 / 20 日加權指數報酬、最大回撤（MDD）、相較正式 `-30,000` 之提前警示天數。",
            "",
            "## 觸發事件明細",
            "| 日期 | 5日變化 | 當日淨口數 | 5日前口數 | 正式-30k已觸發 | 備註 (reason) |",
            "| :--- | :---: | :---: | :---: | :---: | :--- |",
        ]
        if events:
            for e in events[-30:]:
                lines.append(
                    f"| `{e['date']}` | `{e['oi_5d_change']:+d}` | `{e['foreign_oi']}` | "
                    f"`{e['prev_5d_oi']}` | `{e['formal_threshold_triggered']}` | {e.get('reason') or '（待補）'} |"
                )
        else:
            lines.append("| （尚無觸發事件） | - | - | - | - | - |")
        (SHADOW_MUSE_DIR / "foreign_oi_5d_shadow.md").write_text(
            "\n".join(lines), encoding="utf-8"
        )
    except Exception:
        pass

    return {
        "status": "SHADOW_ONLY_NO_EXECUTION",
        "trade_date": trade_date,
        "foreign_oi": int(float(foreign_oi)) if foreign_oi is not None else None,
        "oi_5d_change": oi_5d_change,
        "surge_threshold": -10000,
        "surge_triggered": surge_triggered,
        "formal_threshold_triggered": formal_triggered,
        "history_days": len(sorted_dates),
        "event_count": len(events),
        "pre_registration": state["pre_registration"],
    }


def compute_satellite_chase_shadow(
    close: float,
    closes: List[float],
    vols: Optional[List[float]] = None,
    highs: Optional[List[float]] = None,
    ma20: Optional[float] = None,
    days_since_earnings: Optional[int] = None,
) -> Dict[str, Any]:
    """
    項目 3：衛星策略進場追高與爆量濾網（只記錄，不攔截）。
    缺值一律標 null，絕不補假值。
    """
    pre_3d_ret = (
        round((close / closes[-4] - 1.0) * 100.0, 2)
        if len(closes) >= 4 and closes[-4] > 0
        else None
    )

    vol_ratio_20d = None
    if vols and len(vols) >= 20:
        avg_v20 = sum(vols[-20:]) / 20.0
        if avg_v20 > 0:
            vol_ratio_20d = round(vols[-1] / avg_v20, 2)

    ma20_val = ma20
    if ma20_val is None and len(closes) >= 20:
        ma20_val = sum(closes[-20:]) / 20.0
    bias_20ma = (
        round((close / ma20_val - 1.0) * 100.0, 2)
        if ma20_val is not None and ma20_val > 0
        else None
    )

    dist_from_52w_high = None
    ref_highs = highs if (highs and len(highs) >= 20) else closes
    if ref_highs:
        high_250 = max(ref_highs[-min(len(ref_highs), 250):])
        if high_250 > 0:
            dist_from_52w_high = round((close / high_250 - 1.0) * 100.0, 2)

    chase_warning = bool(
        pre_3d_ret is not None
        and pre_3d_ret > 3.0
        and vol_ratio_20d is not None
        and vol_ratio_20d >= 1.5
    )

    return {
        "pre_3d_ret": pre_3d_ret,
        "vol_ratio_20d": vol_ratio_20d,
        "bias_20ma": bias_20ma,
        "dist_from_52w_high": dist_from_52w_high,
        "days_since_earnings": days_since_earnings,  # 缺財報發布日即保留 null
        "chase_warning": chase_warning,
    }
