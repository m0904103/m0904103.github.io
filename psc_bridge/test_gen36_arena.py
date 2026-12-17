# -*- coding: utf-8 -*-
"""
Gen 36 虛擬競技場與系統憲法自動化測試套件 (pytest)
涵蓋 4 大核心驗證：
  (a) 宏觀斷路器：RED_ALERT 或 foreign_txf_net_oi <= -30,000 時，衛星買單 100% 擋下。
  (b) M3 進場濾網：注意力陷阱股 (is_attention_trap=True) 與 BOTTOM_50_FILTER 100% 過濾。
  (c) 台股整數股數 & 雙軌出場：TW 股數必為整數；LLY / PGR / 2355.TW 雙軌欄位完整不報錯。
  (d) Dry-run 結算至 2026-12-04 最新收盤價，驗證 JSON 產出與 SGOV 免駁回憲法。
"""
import copy
import json
import os
import sys
import tempfile
from unittest.mock import patch

import pytest

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(BRIDGE_DIR)
if BRIDGE_DIR not in sys.path:
    sys.path.insert(0, BRIDGE_DIR)

import constitution_layer as const  # noqa: E402
import paper_trading_arena as arena  # noqa: E402


def _make_mock_quote_map():
    return {
        "VTI": {"symbol": "VTI", "price": 364.51, "price_source": "Mock"},
        "DIA": {"symbol": "DIA", "price": 512.61, "price_source": "Mock"},
        "GLD": {"symbol": "GLD", "price": 335.41, "price_source": "Mock"},
        "SGOV": {"symbol": "SGOV", "price": 100.42, "price_source": "Mock"},
        "LLY": {"symbol": "LLY", "price": 1424.07, "price_source": "Mock"},
        "PGR": {"symbol": "PGR", "price": 229.16, "price_source": "Mock"},
        "2355.TW": {"symbol": "2355.TW", "price": 73.60, "price_source": "Mock"},
        "3029.TW": {"symbol": "3029.TW", "price": 151.50, "price_source": "Mock"},
        "2480.TW": {"symbol": "2480.TW", "price": 207.00, "price_source": "Mock"},
        "9933.TW": {"symbol": "9933.TW", "price": 59.10, "price_source": "Mock"},
    }


def _make_mock_gen35(alert_level="NORMAL"):
    return {
        "tail_risk_radar": {"alert_level": alert_level},
        "m3_pead_satellite": {
            "is_window_active": True,
            "strict_hits": [
                {
                    "symbol": "2480.TW",
                    "name": "敦陽科",
                    "close": 207.0,
                    "meta_score": 92.0,
                    "meta_tier": "TOP_30_ALPHA",
                    "kelly_quarter_pct": 5.7,
                    "is_attention_trap": True,
                    "stop_half_entry_low": 195.0,
                    "stop_half_ma60": 173.0,
                    "prof_yen_tp1": 227.7,
                },
                {
                    "symbol": "9933.TW",
                    "name": "中鼎",
                    "close": 59.1,
                    "meta_score": 40.0,
                    "meta_tier": "BOTTOM_50_FILTER",
                    "kelly_quarter_pct": 0.0,
                    "is_attention_trap": False,
                    "stop_half_entry_low": 55.0,
                    "stop_half_ma60": 52.0,
                    "prof_yen_tp1": 65.0,
                },
                {
                    "symbol": "3029.TW",
                    "name": "零壹",
                    "close": 151.5,
                    "meta_score": 75.0,
                    "meta_tier": "TOP_30_ALPHA",
                    "kelly_quarter_pct": 7.0,
                    "is_attention_trap": False,
                    "stop_half_entry_low": 146.0,
                    "stop_half_ma60": 122.0,
                    "prof_yen_tp1": 166.65,
                },
            ],
        },
    }


def test_a_macro_circuit_breaker_blocks_buys():
    """(a) 方案 C：RED_ALERT、大盤破 60MA 季線、或 foreign_txf_net_oi <= -70,000 時，斷路器 100% 擋下新買單。"""
    # 1. RED_ALERT 測試
    blocked, reasons = arena._check_macro_circuit_breaker(
        {"tail_risk_radar": {"alert_level": "RED_ALERT"}},
        {"indices": {"V4_Yen_TW_Macro": {"market_ok": True}, "外資台指淨未平倉": {"close": -10000}}},
        {},
    )
    assert blocked is True
    assert any("RED_ALERT" in r for r in reasons)

    # 2. 方案 C 紅燈測試：僅靠 gen31_rsi_status.json nested foreign_txf_net_oi <= -70,000
    blocked2, reasons2 = arena._check_macro_circuit_breaker(
        {"tail_risk_radar": {"alert_level": "NORMAL"}},
        {"indices": {"V4_Yen_TW_Macro": {"market_ok": True}}},
        {"derivatives_shield": {"taifex_foreign_txf": {"foreign_txf_net_oi": -70001}}},
    )
    assert blocked2 is True
    assert any("-70,001" in r for r in reasons2)

    # 3. 方案 C 季線下全鎖測試：就算外資空單僅 -20,000，大盤破季線一樣鎖槍
    blocked_ma60, reasons_ma60 = arena._check_macro_circuit_breaker(
        {"tail_risk_radar": {"alert_level": "NORMAL"}},
        {"indices": {"V4_Yen_TW_Macro": {"market_ok": False}, "外資台指淨未平倉": {"close": -20000}}},
        {},
    )
    assert blocked_ma60 is True
    assert any("60MA" in r for r in reasons_ma60)

    # 4. 方案 C 綠燈放行測試：季線上且 -45,000（舊版 -30k 誤鎖區，新版放行）
    blocked3, reasons3 = arena._check_macro_circuit_breaker(
        {"tail_risk_radar": {"alert_level": "NORMAL"}},
        {"indices": {"V4_Yen_TW_Macro": {"market_ok": True}, "外資台指淨未平倉": {"close": -45000}}},
        {},
    )
    assert blocked3 is False
    assert reasons3 == []

    # 5. 方案 C 黃燈放行（限半倉由主流程控管）：季線上且 -55,000
    blocked4, reasons4 = arena._check_macro_circuit_breaker(
        {"tail_risk_radar": {"alert_level": "NORMAL"}},
        {"indices": {"V4_Yen_TW_Macro": {"market_ok": True}, "外資台指淨未平倉": {"close": -55000}}},
        {},
    )
    assert blocked4 is False
    assert reasons4 == []


def test_b_and_c_m3_filters_integer_shares_and_dual_track_exit(tmp_path):
    """(b) 過濾注意力陷阱與 BOTTOM_50_FILTER；(c) 台股整數股數 & 雙軌出場無報錯。"""
    ledger = arena._init_ledger()
    ledger["account_A_gen32"]["cash_twd"] = 240_000.0
    ledger["account_A_gen32"]["core_positions"] = {
        "VTI": {"shares": 40.0, "entry_price": 360.0, "entry_date": "2026-11-30"}
    }
    # 預置 LLY, PGR, 2355.TW 以驗證雙軌欄位處理完全無報錯
    ledger["account_A_gen32"]["satellite_positions"] = {
        "LLY": {
            "shares": 1.7634, "entry_price": 1392.38, "peak_price": 1424.07,
            "stop_price": 1322.76, "stop_half_entry_low": 1322.76, "stop_half_ma60": 1268.15,
            "tp1_price": 1531.62, "half1_exited": False, "exit_mode": "GEN36_CLOSING_DUAL_TRACK",
            "entry_date": "2026-11-30",
        },
        "PGR": {
            "shares": 10.2215, "entry_price": 226.57, "peak_price": 229.16,
            "stop_price": 217.51, "stop_half_entry_low": 217.51, "stop_half_ma60": 223.08,
            "tp1_price": 249.23, "half1_exited": False, "exit_mode": "GEN36_CLOSING_DUAL_TRACK",
            "entry_date": "2026-12-02",
        },
    }
    ledger_fp = tmp_path / "ledger.json"
    web_fp = tmp_path / "web_ledger.json"
    md_fp = tmp_path / "log.md"
    gen35_fp = tmp_path / "gen35.json"
    scan_fp = tmp_path / "scan.json"
    rsi_fp = tmp_path / "rsi.json"

    gen35_fp.write_text(json.dumps(_make_mock_gen35("NORMAL"), ensure_ascii=False), encoding="utf-8")
    scan_fp.write_text(json.dumps({
        "indices": {"V4_Yen_TW_Macro": {"market_ok": True}, "外資台指淨未平倉": {"close": -10000}},
        "stocks": [
            {"symbol": s, "close": q["price"], "ma60": q["price"] * 0.9}
            for s, q in _make_mock_quote_map().items()
        ],
    }, ensure_ascii=False), encoding="utf-8")
    rsi_fp.write_text(json.dumps({}, ensure_ascii=False), encoding="utf-8")
    ledger_fp.write_text(json.dumps(ledger, ensure_ascii=False), encoding="utf-8")

    mock_tech = {"watchlist_stops": list(_make_mock_quote_map().values())}

    with patch.object(arena, "LEDGER_PATH", str(ledger_fp)), \
         patch.object(arena, "WEB_LEDGER_PATH", str(web_fp)), \
         patch.object(arena, "MD_LOG_PATH", str(md_fp)), \
         patch.object(arena, "GEN35_PATH", str(gen35_fp)), \
         patch.object(arena, "SCAN_PATH", str(scan_fp)), \
         patch.object(arena, "RSI_STATUS_PATH", str(rsi_fp)), \
         patch.object(arena.itp, "run_institutional_tech_pro", return_value=mock_tech):
        arena.run_daily_paper_session()

    res_ledger = json.loads(ledger_fp.read_text(encoding="utf-8"))
    sat = res_ledger["account_A_gen32"]["satellite_positions"]

    # (b) 2480 注意力陷阱與 9933 BOTTOM_50_FILTER 必須被 100% 過濾；僅 3029.TW 買進
    assert "2480.TW" not in sat
    assert "9933.TW" not in sat
    assert "3029.TW" in sat

    # (c) 台股股數必為整數，且無 ATR 殘留欄位
    sh_3029 = sat["3029.TW"]["shares"]
    assert isinstance(sh_3029, int) and sh_3029 == int(sh_3029)
    assert sat["3029.TW"]["exit_mode"] == "GEN36_CLOSING_DUAL_TRACK"
    assert "stop_half_entry_low" in sat["3029.TW"]
    assert "stop_half_ma60" in sat["3029.TW"]


def test_d_dry_run_real_2026_12_04_data_and_sgov_exemption(tmp_path):
    """(d) Dry-run 結算至最新真實收盤數據，且驗證 SGOV 免受 60MA 季線憲法駁回。"""
    # 1. SGOV 除息微幅低於 60MA 必須放行
    v = const.audit_signal({
        "symbol": "SGOV", "signal": "Buy", "price": 100.40,
        "ma60": 100.57, "technicals": {"ma60": 100.57, "rsi14": 45.0},
    }, market_vix=22.0)
    assert v.passed is True
    assert v.enforced_signal == "Buy"

    # 2. 用真實資料檔做 dry-run 試跑（寫入 tmp_path 不污染正式帳本）
    real_ledger = json.loads(
        open(os.path.join(BASE_DIR, "q_quant_888", "paper_trading_ledger.json"), encoding="utf-8-sig").read()
    )
    real_scan = json.loads(
        open(os.path.join(BASE_DIR, "q_quant_888", "scan_results.json"), encoding="utf-8-sig").read()
    )
    # 驗證美股 0.10% 費率與真實雙軌欄位
    assert real_ledger["one_way_fee_pct"] == 0.1
    assert arena._get_fee_rate("VTI", "BUY") == 0.0010
    for sym in ("LLY", "PGR", "2355.TW"):
        pos = real_ledger["account_A_gen32"]["satellite_positions"][sym]
        assert pos["exit_mode"] == "GEN36_CLOSING_DUAL_TRACK"
        assert "stop_half_entry_low" in pos and "stop_half_ma60" in pos

    # 驗證 3006.TW 已正名為晶豪科、AAPL/AVGO 無 high < close
    st_map = {s["symbol"]: s for s in real_scan["stocks"]}
    assert st_map["3006.TW"]["name"] == "晶豪科"
    assert float(st_map["AVGO"]["high"]) >= float(st_map["AVGO"]["close"])

    # 執行 dry-run 結算
    ledger_fp = tmp_path / "real_ledger.json"
    web_fp = tmp_path / "real_web_ledger.json"
    md_fp = tmp_path / "real_log.md"
    ledger_fp.write_text(json.dumps(copy.deepcopy(real_ledger), ensure_ascii=False), encoding="utf-8")

    mock_tech = {
        "watchlist_stops": [
            {"symbol": s["symbol"], "price": float(s["close"]), "price_source": "RealScan"}
            for s in real_scan["stocks"] if s.get("close")
        ]
    }

    with patch.object(arena, "LEDGER_PATH", str(ledger_fp)), \
         patch.object(arena, "WEB_LEDGER_PATH", str(web_fp)), \
         patch.object(arena, "MD_LOG_PATH", str(md_fp)), \
         patch.object(arena.itp, "run_institutional_tech_pro", return_value=mock_tech):
        summary = arena.run_daily_paper_session()

    assert summary["account_A_equity_twd"] > 0
    assert summary["account_B_vti_equity_twd"] > 0
    assert any("大盤斷路器鎖槍" in a for a in summary["today_actions"])
