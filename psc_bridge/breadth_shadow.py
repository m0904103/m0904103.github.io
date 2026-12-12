# -*- coding: utf-8 -*-
"""
市場寬度 3 日連續確認（影子運行 Shadow Mode）
依據：Qi & Zhao (2008)、Kritzman & Turkington (2025)、黃馨儀等 (2020)
嚴格紅線：僅記錄與對照，不修改現行 market_regime、cash_pct、熔斷主訊號、Gen31 憲法或 Gen32 參數。
"""
import json
import os
from datetime import datetime

BRIDGE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(BRIDGE_DIR, 'breadth_shadow_state.json')
MUSE_EXPORT_DIR = r'C:\Users\manpo\OneDrive\桌面\05_個人財務與重要卷宗\ai_migration_20261213\breadth_shadow_20261213'
MUSE_REPORT_PATH = os.path.join(MUSE_EXPORT_DIR, '00_寬度3日影子運行對照表.md')

# 寬度低於現行門檻的判定基準
TH_TW = 40.0
TH_US = 55.0
TH_TOTAL = 45.0


def _load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {
        'started_at': datetime.now().strftime('%Y-%m-%d'),
        'consecutive_low': {'tw': 0, 'us': 0, 'total': 0},
        'last_updated_date': None,
        'daily_records': {},  # date -> record dict
    }


def _save_state(state):
    tmp = STATE_PATH + f'.tmp.{os.getpid()}'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_PATH)


def _compute_shadow_regime(tw_breadth, us_breadth, total_breadth, foreign_oi, tw_vix, taiex_above_ma60, consec):
    """
    影子判定：只有當寬度連續 >= 3 個交易日低於門檻時，才計入 regime 警戒升級；
    單日或 2 日低寬度只記錄，不觸發降速或警戒變化。
    """
    tw_low_confirmed = consec['tw'] >= 3
    us_low_confirmed = consec['us'] >= 3
    total_low_confirmed = consec['total'] >= 3

    # 若未滿 3 日連續低寬度，影子運算將寬度視為尚未觸發降速（以中性門檻以上處理）
    eff_tw_breadth = tw_breadth if tw_low_confirmed else max(tw_breadth, 50.0)
    eff_us_breadth = us_breadth if us_low_confirmed else max(us_breadth, 55.0)
    eff_total_breadth = total_breadth if total_low_confirmed else max(total_breadth, 55.0)

    crisis_score = 15.0
    if not taiex_above_ma60:
        crisis_score += 22.0
    if eff_tw_breadth < 40.0:
        crisis_score += 20.0
    elif eff_tw_breadth < 50.0:
        crisis_score += 10.0
    if float(foreign_oi) < -60000:
        crisis_score += min(25.0, (abs(float(foreign_oi)) - 60000) / 2000.0)
    if float(tw_vix) > 22.0:
        crisis_score += min(20.0, (float(tw_vix) - 22.0) * 2.5)

    expand_score = 20.0
    if taiex_above_ma60:
        expand_score += 25.0
    if eff_tw_breadth >= 55.0:
        expand_score += 20.0
    if eff_us_breadth >= 55.0:
        expand_score += 15.0
    if float(tw_vix) < 20.0:
        expand_score += 10.0

    shakeout_score = 18.0 + (10.0 if 40.0 <= eff_total_breadth < 55.0 else 0.0)
    consol_score = 20.0 + (12.0 if 45.0 <= eff_total_breadth <= 60.0 else 0.0)

    raw_sum = crisis_score + shakeout_score + consol_score + expand_score
    p_crisis = round(crisis_score / raw_sum * 100.0, 2)
    p_shake = round(shakeout_score / raw_sum * 100.0, 2)
    p_consol = round(consol_score / raw_sum * 100.0, 2)
    p_expand = round(max(0.0, 100.0 - p_crisis - p_shake - p_consol), 2)

    if p_crisis >= max(p_expand, p_consol, p_shake) and (float(tw_vix) >= 24.0 or eff_tw_breadth < 40.0):
        code = 'BEAR_LIQUIDITY_CRISIS'
        label = '空頭流動性危機警戒'
        cash_pct = 75.0 if eff_tw_breadth < 25.0 else 60.0
    elif p_expand >= max(p_crisis, p_consol, p_shake):
        code = 'BULL_EXPANSION'
        label = '多頭趨勢擴張期'
        cash_pct = 25.0
    elif p_shake >= p_consol:
        code = 'HIGH_VOL_SHAKEOUT'
        label = '高波動洗盤震盪'
        cash_pct = 45.0
    else:
        code = 'CONSOLIDATION_ROTATION'
        label = '箱型輪動整理期'
        cash_pct = 40.0

    return {
        'code': code,
        'label': label,
        'hypothetical_cash_pct': cash_pct,
        'tw_low_confirmed_3d': tw_low_confirmed,
        'us_low_confirmed_3d': us_low_confirmed,
        'total_low_confirmed_3d': total_low_confirmed,
        'probs': {
            'crisis': p_crisis,
            'shakeout': p_shake,
            'consolidation': p_consol,
            'expansion': p_expand,
        },
    }


def _export_muse_report(state):
    try:
        os.makedirs(MUSE_EXPORT_DIR, exist_ok=True)
        recs = state.get('daily_records', {})
        dates = sorted(recs.keys())
        false_alarms = 0
        delay_days = 0
        for d in dates:
            r = recs[d]
            if not r.get('regime_match', True):
                delay_days += 1
            if r.get('false_alarm_prevented'):
                false_alarms += 1

        lines = [
            '# 市場寬度 3 日連續確認 — 影子運行每日對照表（Shadow Mode）',
            '',
            f'- **啟動日期**：`{state.get("started_at")}`',
            f'- **最新更新**：`{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}`',
            f'- **已記錄交易日數**：`{len(dates)}` 日（滿 5 個交易日交付完整驗收）',
            '- **紅線確認**：現行 `market_regime`、`cash_pct`（憲法水位）、熔斷主訊號（`-30,000 / -100,000`）、Gen 32 `active_params` 與 Gen 35 均**完全未更動**。',
            '',
            '## 一、累積統計摘要',
            f'- **假警報減少次數（單日/2日低寬度後即修復）**：`{false_alarms}` 次',
            f'- **真警戒延遲天數（Shadow 與現行 Regime 不一致日數）**：`{delay_days}` 日',
            '',
            '## 二、每日對照紀錄（含 `passed_buy` 追蹤）',
            '',
            '| 日期 | 台/美/總寬度 (%) | 連續低寬度日數 (T/U/Tot) | 現行 Regime (現金%) | Shadow Regime (假設現金%) | 差異 / 影響 | 當日 passed_buy 檔數 |',
            '| :--- | :---: | :---: | :---: | :---: | :--- | :---: |',
        ]
        for d in dates:
            r = recs[d]
            c = r.get('consecutive_low', {})
            pb = r.get('passed_buy_count', 0)
            lines.append(
                f"| `{d}` | `{r.get('tw_breadth')}% / {r.get('us_breadth')}% / {r.get('total_breadth')}%` | "
                f"`{c.get('tw',0)} / {c.get('us',0)} / {c.get('total',0)}` | "
                f"`{r.get('current_code')}` (`{r.get('current_cash_pct')}%`) | "
                f"`{r.get('shadow_code')}` (`{r.get('shadow_cash_pct')}%`) | "
                f"{r.get('diff_note', '')} | `{pb}` 檔 |"
            )
        lines.append('')
        lines.append('> *註：待滿 5 個交易日並累積 5 日後報酬結算，將補入 `passed_buy` 5 日勝率與平均報酬對照，交由張大哥決定是否正式啟用。*')
        with open(MUSE_REPORT_PATH, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
    except Exception:
        pass


def evaluate_breadth_shadow(market_regime, scan_data):
    """
    計算並附加三個影子欄位至 market_regime（僅記錄，不改現行決策）。
    """
    tw_b = float(market_regime.get('tw_breadth_60ma', 50.0))
    us_b = float(market_regime.get('us_breadth_60ma', 50.0))
    tot_b = float(market_regime.get('total_breadth_60ma', 50.0))
    foreign_oi = float(market_regime.get('foreign_oi', -40000))
    tw_vix = float(market_regime.get('tw_vix', 20.0))
    taiex_above = bool(market_regime.get('taiex_above_ma60', False))

    today = datetime.now().strftime('%Y-%m-%d')
    state = _load_state()
    consec = dict(state.get('consecutive_low') or {'tw': 0, 'us': 0, 'total': 0})

    # 僅在切換新日期時累加連續天數；同日重跑保持冪等（若當日修復回門檻以上則歸零）
    is_new_day = (state.get('last_updated_date') != today)
    prev_consec = dict(consec)

    def _update_cnt(prev_val, is_low):
        if not is_low:
            return 0
        if is_new_day:
            return prev_val + 1
        return max(1, prev_val)

    consec['tw'] = _update_cnt(int(consec.get('tw', 0)), tw_b < TH_TW)
    consec['us'] = _update_cnt(int(consec.get('us', 0)), us_b < TH_US)
    consec['total'] = _update_cnt(int(consec.get('total', 0)), tot_b < TH_TOTAL)

    false_alarm_prevented = (
        (prev_consec.get('tw', 0) in (1, 2) and consec['tw'] == 0)
        or (prev_consec.get('total', 0) in (1, 2) and consec['total'] == 0)
    )

    shadow = _compute_shadow_regime(tw_b, us_b, tot_b, foreign_oi, tw_vix, taiex_above, consec)

    cur_code = market_regime.get('code')
    cur_cash = float(market_regime.get('cash_pct', 75.0))
    sh_code = shadow['code']
    sh_cash = float(shadow['hypothetical_cash_pct'])
    regime_match = (cur_code == sh_code)
    cash_delta = round(sh_cash - cur_cash, 1)

    if regime_match and cash_delta == 0:
        diff_note = '完全一致（無假警報或延遲差異）'
    else:
        diff_note = f'Regime 差異 ({cur_code} -> {sh_code}) / 假設現金差 {cash_delta:+.1f}%'

    stocks = scan_data.get('stocks', [])
    passed_buy = [
        s.get('symbol') for s in stocks
        if str(s.get('signal', '')) in ('Strong Buy', 'Buy')
    ]

    state['consecutive_low'] = consec
    state['last_updated_date'] = today
    state.setdefault('daily_records', {})[today] = {
        'tw_breadth': tw_b,
        'us_breadth': us_b,
        'total_breadth': tot_b,
        'consecutive_low': dict(consec),
        'current_code': cur_code,
        'current_cash_pct': cur_cash,
        'shadow_code': sh_code,
        'shadow_cash_pct': sh_cash,
        'regime_match': regime_match,
        'cash_pct_delta': cash_delta,
        'false_alarm_prevented': false_alarm_prevented,
        'diff_note': diff_note,
        'passed_buy_count': len(passed_buy),
        'passed_buy_symbols': passed_buy[:20],
    }
    _save_state(state)
    _export_muse_report(state)

    market_regime['breadth_consecutive_low_days'] = {
        'tw': consec['tw'],
        'us': consec['us'],
        'total': consec['total'],
        'thresholds': {'tw': TH_TW, 'us': TH_US, 'total': TH_TOTAL},
        'last_trade_date': today,
    }
    market_regime['breadth_shadow_regime'] = shadow
    market_regime['breadth_shadow_diff'] = {
        'status': 'SHADOW_MODE_ACTIVE',
        'days_logged': len(state.get('daily_records', {})),
        'regime_match': regime_match,
        'current_code': cur_code,
        'shadow_code': sh_code,
        'current_cash_pct': cur_cash,
        'shadow_hypothetical_cash_pct': sh_cash,
        'cash_pct_delta': cash_delta,
        'note': diff_note,
    }
    return market_regime
