# -*- coding: utf-8 -*-
"""
影子閘門 v2（A級影子驗證：不動正式規則、不動 cash_pct、不動 Gen35 參數）
1. 趨勢：大盤對 60MA 加 ±1% 緩衝帶（帶內維持原狀態）。
2. 外資：不用絕對口數門檻，改淨部位 5 日變化 ＋ 60 日 Z-score，對照現貨買賣超方向；
   現貨買超 ＋ 期貨淨空視為避險不鎖。
3. 部位：紅燈 1/4 倉 (25%)、黃燈半倉 (50%)、綠燈全倉 (100%)；21 日波動高 (>20%) 再縮一半。
4. 台美拆版：美股防禦名單 (PGR/ITA/COST/V/MA) 獨立判斷站穩季線兩天，不受台指期連坐。
5. 每日記錄：現行燈號、影子燈號、差異原因；數據缺失標缺失不補值；衝突以正式為準。
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yfinance as yf

BASE_DIR = Path(r"C:\Users\manpo\.gemini\antigravity\scratch\m0904103.github.io")
BRIDGE_DIR = BASE_DIR / "psc_bridge"
LONG_DB = Path(r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\gate_long_20261218\long_sample_twii_tx.db")
LOG_JSON = BRIDGE_DIR / "shadow_gate_v2_daily_log.json"
LOG_MD = Path(r"C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\shadow_gate_v2_daily.md")

US_DEFENSE_SYMS = ["PGR", "ITA", "COST", "V", "MA"]
HEADERS = {"User-Agent": "Mozilla/5.0"}


def _fetch_twii_series():
    try:
        df = yf.Ticker("^TWII").history(period="6mo", auto_adjust=False).dropna(subset=["Close"])
        if len(df) >= 60:
            s = df["Close"].astype(float)
            s.index = pd.to_datetime(s.index).tz_localize(None)
            return s.sort_index()
    except Exception:
        pass
    return None


def _fetch_foreign_oi_series(latest_oi_fallback=None, latest_oi_date=None):
    frames = []
    if LONG_DB.exists():
        try:
            conn = sqlite3.connect(LONG_DB)
            db_df = pd.read_sql("SELECT date, net_oi FROM taifex_foreign_tx_oi ORDER BY date ASC", conn)
            conn.close()
            db_df["date"] = pd.to_datetime(db_df["date"])
            frames.append(db_df.set_index("date")["net_oi"].astype(float))
        except Exception:
            pass
    try:
        r = requests.get(
            "https://api.finmindtrade.com/api/v4/data",
            params={"dataset": "TaiwanFuturesInstitutionalInvestors", "data_id": "TX", "start_date": "2026-10-01"},
            timeout=10,
            headers=HEADERS,
        )
        if r.status_code == 200:
            j = r.json()
            rows = [x for x in j.get("data", []) if "外資" in str(x.get("institutional_investors", ""))]
            if rows:
                fdf = pd.DataFrame(rows)
                fdf["date"] = pd.to_datetime(fdf["date"])
                fdf["net_oi"] = pd.to_numeric(fdf["long_open_interest_balance_volume"], errors="coerce") - pd.to_numeric(fdf["short_open_interest_balance_volume"], errors="coerce")
                frames.append(fdf.groupby("date")["net_oi"].sum())
    except Exception:
        pass

    if not frames:
        return None
    s = pd.concat(frames).sort_index()
    s = s[~s.index.duplicated(keep="last")].dropna()
    if latest_oi_fallback is not None and latest_oi_date:
        try:
            dt = pd.to_datetime(latest_oi_date)
            if dt >= s.index[-1]:
                s.loc[dt] = float(latest_oi_fallback)
                s = s.sort_index()
        except Exception:
            pass
    return s


def _fetch_foreign_spot_net():
    """抓取證交所 BFI82U 最新外資現貨買賣超合計（元）"""
    try:
        r = requests.get("https://www.twse.com.tw/rwd/zh/fund/BFI82U?response=json", timeout=8, headers=HEADERS)
        if r.status_code == 200:
            j = r.json()
            if j.get("stat") == "OK" and "data" in j:
                total = 0.0
                found = False
                for row in j["data"]:
                    name = str(row[0])
                    if "外資" in name or "外陸資" in name:
                        total += float(str(row[3]).replace(",", ""))
                        found = True
                if found:
                    return j.get("date"), total
    except Exception:
        pass
    return None, None


def evaluate_and_attach(scan_data: dict) -> dict:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today_str = datetime.now().strftime("%Y-%m-%d")

    # 讀取歷史日誌
    log_data = {"records": []}
    if LOG_JSON.exists():
        try:
            log_data = json.loads(LOG_JSON.read_text(encoding="utf-8"))
        except Exception:
            log_data = {"records": []}
    records = log_data.get("records", [])
    prev_trend = "BEAR"
    for rec in reversed(records):
        if rec.get("trend_state") in ("BULL", "BEAR"):
            prev_trend = rec["trend_state"]
            break

    # 1. 趨勢：大盤對 60MA ±1% 緩衝帶 + 21日波動率
    twii_s = _fetch_twii_series()
    twii_close = twii_ma60 = twii_bias_pct = vol_21d = None
    trend_state = None
    vol_high = None
    if twii_s is not None and len(twii_s) >= 60:
        twii_close = round(float(twii_s.iloc[-1]), 2)
        twii_ma60 = round(float(twii_s.rolling(60).mean().iloc[-1]), 2)
        twii_bias_pct = round((twii_close - twii_ma60) / twii_ma60 * 100.0, 2)
        if twii_bias_pct > 1.0:
            trend_state = "BULL"
        elif twii_bias_pct < -1.0:
            trend_state = "BEAR"
        else:
            trend_state = prev_trend
        rets = twii_s.pct_change().dropna()
        if len(rets) >= 21:
            vol_21d = round(float(rets.iloc[-21:].std() * np.sqrt(252) * 100.0), 2)
            vol_high = bool(vol_21d > 20.0)

    # 2. 外資：5日變化 + 60日Z-score + 現貨買賣超對照
    oi_s = _fetch_foreign_oi_series(scan_data.get("taifex_oi"), scan_data.get("taifex_oi_as_of"))
    oi_latest = oi_5d_chg = oi_z60 = oi_as_of = None
    if oi_s is not None and len(oi_s) >= 60:
        oi_latest = int(round(float(oi_s.iloc[-1])))
        oi_as_of = oi_s.index[-1].strftime("%Y-%m-%d")
        if len(oi_s) >= 6:
            oi_5d_chg = int(round(float(oi_s.iloc[-1] - oi_s.iloc[-6])))
        m60 = float(oi_s.iloc[-60:].mean())
        s60 = float(oi_s.iloc[-60:].std())
        if s60 > 0:
            oi_z60 = round((oi_latest - m60) / s60, 2)

    spot_date, spot_net_twd = _fetch_foreign_spot_net()
    spot_net_yi = round(spot_net_twd / 1e8, 2) if spot_net_twd is not None else None

    foreign_state = None
    foreign_note = "數據缺失（不補值）"
    if oi_latest is not None and oi_z60 is not None and oi_5d_chg is not None:
        if spot_net_yi is not None and spot_net_yi > 0 and oi_latest < 0:
            foreign_state = "HEDGE_NO_LOCK"
            foreign_note = f"現貨買超 {spot_net_yi:+.2f} 億＋期貨淨空 {oi_latest:,} 口 → 視為避險不鎖"
        elif oi_z60 <= -1.5 and oi_5d_chg < 0:
            foreign_state = "FOREIGN_BEAR"
            foreign_note = f"60日Z={oi_z60:+.2f} 且 5日淨變化 {oi_5d_chg:+,} 口 → 外資偏空加劇"
        elif oi_z60 >= -0.5 or oi_5d_chg > 0:
            foreign_state = "FOREIGN_OK"
            foreign_note = f"60日Z={oi_z60:+.2f} / 5日變化 {oi_5d_chg:+,} 口 → 籌碼未惡化"
        else:
            foreign_state = "FOREIGN_CAUTION"
            foreign_note = f"60日Z={oi_z60:+.2f} / 5日變化 {oi_5d_chg:+,} 口 → 中性警戒"

    # 3. 影子燈號與部位（紅1/4、黃1/2、綠全倉；21日波動高再縮半）
    if trend_state is None or foreign_state is None or vol_high is None:
        shadow_light = "MISSING"
        shadow_label = "⚪ 數據缺失（不補值）"
        base_pos_pct = None
        final_pos_pct = None
    else:
        if trend_state == "BULL" and foreign_state != "FOREIGN_BEAR":
            shadow_light = "GREEN"
            shadow_label = "🟢 綠燈（影子全倉基準）"
            base_pos_pct = 100.0
        elif trend_state == "BEAR" and foreign_state == "FOREIGN_BEAR":
            shadow_light = "RED"
            shadow_label = "🔴 紅燈（影子 1/4 倉基準）"
            base_pos_pct = 25.0
        else:
            shadow_light = "YELLOW"
            shadow_label = "🟡 黃燈（影子半倉基準）"
            base_pos_pct = 50.0
        final_pos_pct = round(base_pos_pct * (0.5 if vol_high else 1.0), 1)

    # 4. 現行方案C燈號對照與差異原因
    mr = scan_data.get("market_regime", {})
    formal_code = str(mr.get("code") or "")
    formal_light = "RED_LOCKED (0%)" if "CRISIS" in formal_code or "0%" in str(mr.get("orb_mode", "")) else formal_code
    diff_reasons = []
    if shadow_light == "MISSING":
        diff_reasons.append("部分指標缺失不補值")
    else:
        if foreign_state == "HEDGE_NO_LOCK":
            diff_reasons.append("外資現貨買超＋期貨淨空視為避險不鎖")
        elif foreign_state != "FOREIGN_BEAR" and (oi_latest is not None and oi_latest <= -70000):
            diff_reasons.append("廢除 -70,000 絕對口數門檻，60日Z值/5日變化未達雙重惡化")
        if trend_state == "BEAR":
            if shadow_light == "RED":
                diff_reasons.append(f"大盤季線乖離 {twii_bias_pct:+.2f}% 處 ±1% 緩衝帶外偏空，影子紅燈保留 1/4 倉（25%，非 0%）")
            else:
                diff_reasons.append(f"大盤季線乖離 {twii_bias_pct:+.2f}% 處 ±1% 緩衝帶外偏空，外資未雙重惡化故為影子黃燈半倉（50%）")
        if vol_high:
            diff_reasons.append(f"21日波動率 {vol_21d:.1f}% > 20%，部位再縮半至 {final_pos_pct}%")
    diff_reason_str = "；".join(diff_reasons) if diff_reasons else "與現行方案 C 一致"

    # 5. 美股防禦名單（PGR/ITA/COST/V/MA）獨立站穩季線兩天，不受台指期連坐
    stock_map = {str(s.get("symbol")): s for s in scan_data.get("stocks", [])}
    us_defense = []
    for sym in US_DEFENSE_SYMS:
        s = stock_map.get(sym, {})
        c = s.get("close") or s.get("price")
        ma60 = s.get("ma60")
        d_above = (s.get("technicals") or {}).get("days_above_ma60")
        if c is None or ma60 is None or d_above is None:
            us_defense.append({"symbol": sym, "status": "MISSING", "close": c, "ma60": ma60, "days_above_ma60": d_above})
        else:
            ok_2d = (float(c) > float(ma60) > 0) and (int(d_above) >= 2)
            us_defense.append({
                "symbol": sym,
                "close": round(float(c), 2),
                "ma60": round(float(ma60), 2),
                "days_above_ma60": int(d_above),
                "status": "PASS_2D" if ok_2d else "WAIT",
            })

    # 6. 每日記錄寫入（同日更新，跨日新增）
    daily_entry = {
        "date": today_str,
        "updated_at": now_str,
        "formal_light": formal_light,
        "shadow_light": shadow_light,
        "shadow_pos_pct": final_pos_pct,
        "trend_state": trend_state,
        "twii_close": twii_close,
        "twii_ma60": twii_ma60,
        "twii_bias_pct": twii_bias_pct,
        "vol_21d_pct": vol_21d,
        "vol_high": vol_high,
        "oi_latest": oi_latest,
        "oi_5d_chg": oi_5d_chg,
        "oi_z60": oi_z60,
        "spot_net_yi": spot_net_yi,
        "foreign_state": foreign_state,
        "diff_reason": diff_reason_str,
    }
    if records and records[-1].get("date") == today_str:
        records[-1] = daily_entry
    else:
        records.append(daily_entry)

    # 1 個月成效統計（開幾次、躲掉跌幅、錯過漲幅）
    open_days = sum(1 for r in records if (r.get("shadow_pos_pct") or 0) > 0 and "RED_LOCKED" in str(r.get("formal_light", "")))
    tw_closes = [r["twii_close"] for r in records if r.get("twii_close") is not None]
    cum_tw_chg = round((tw_closes[-1] / tw_closes[0] - 1) * 100.0, 2) if len(tw_closes) >= 2 else 0.0

    log_data["records"] = records[-45:]
    log_data["summary_1m"] = {
        "tracked_days": len(records),
        "shadow_open_while_formal_locked": open_days,
        "period_twii_chg_pct": cum_tw_chg,
        "note": "滿 1 個月自動結算：開幾次、躲掉跌幅、錯過漲幅",
    }
    LOG_JSON.write_text(json.dumps(log_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 同步產出 Markdown 日報
    md_lines = [
        "# 影子閘門 v2 每日平行對照紀錄（影子驗證、非正式規則）",
        f"- **更新時間**：`{now_str}`｜**追蹤天數**：`{len(records)}` 天｜**正式與影子衝突時**：以正式方案 C 為準",
        "",
        "| 日期 | 現行方案C燈號 | 影子v2燈號 | 影子部位 | 大盤 / 60MA (乖離) | 21日波動 | 外資期貨 / 5日變化 / 60日Z | 外資現貨(億) | 差異原因 |",
        "|---|---|---|---:|---|---:|---|---:|---|",
    ]
    for r in reversed(records[-30:]):
        md_lines.append(
            f"| {r['date']} | {r['formal_light']} | {r['shadow_light']} | "
            f"{r['shadow_pos_pct'] if r['shadow_pos_pct'] is not None else '缺失'}% | "
            f"{r['twii_close']} / {r['twii_ma60']} ({r['twii_bias_pct']}%) | "
            f"{r['vol_21d_pct']}% | {r['oi_latest']} / {r['oi_5d_chg']} / {r['oi_z60']} | "
            f"{r['spot_net_yi'] if r['spot_net_yi'] is not None else '缺失'} | {r['diff_reason']} |"
        )
    LOG_MD.parent.mkdir(parents=True, exist_ok=True)
    LOG_MD.write_text("\n".join(md_lines), encoding="utf-8")

    payload = {
        "badge": "影子驗證、非正式規則",
        "conflict_policy": "衝突時以正式方案 C 為準顯示",
        "updated_at": now_str,
        "formal_light": formal_light,
        "shadow_light": shadow_light,
        "shadow_label": shadow_label,
        "base_pos_pct": base_pos_pct,
        "final_pos_pct": final_pos_pct,
        "trend": {
            "state": trend_state,
            "close": twii_close,
            "ma60": twii_ma60,
            "bias_pct": twii_bias_pct,
            "buffer_pct": 1.0,
        },
        "volatility": {
            "vol_21d_pct": vol_21d,
            "vol_high": vol_high,
            "threshold_pct": 20.0,
        },
        "foreign": {
            "state": foreign_state,
            "oi_latest": oi_latest,
            "oi_as_of": oi_as_of,
            "oi_5d_chg": oi_5d_chg,
            "oi_z60": oi_z60,
            "spot_date": spot_date,
            "spot_net_yi": spot_net_yi,
            "note": foreign_note,
        },
        "us_defense_2d": us_defense,
        "diff_reason": diff_reason_str,
        "summary_1m": log_data["summary_1m"],
        "recent_log": records[-5:],
    }
    scan_data["shadow_gate_v2"] = payload
    return payload


if __name__ == "__main__":
    p = BASE_DIR / "live_portfolio.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    res = evaluate_and_attach(d)
    print(json.dumps(res, ensure_ascii=False, indent=2))
