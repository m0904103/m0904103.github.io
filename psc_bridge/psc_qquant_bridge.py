# -*- coding: utf-8 -*-
"""
q_quant_888 × 統一金贏島 62欄原生 DATA 同步更新與 V4-Yen 高勝率對齊引擎
功能：
1. 讀取 scan_results.json 全站 260 檔標的（139 台股 + 121 美股），轉換為統一金贏島代碼。
2. 透過 PSCQuoteEngine.exe 一次抓取全站 260 檔的即時價格、漲跌幅、均價、五檔與內外盤比。
3. 將最新統一即時數據回寫進 scan_results.json（保留原有 V4-Yen 技術面/回測勝率指標並更新現價、漲跌幅、price_source 與內外盤資料）。
4. 嚴格對齊網站「V4-Yen 高勝率買進邏輯 (Strong Buy / Buy / 一號追蹤候選)」，報告盤中真實主力動向並推播 Telegram。
"""
import json
import os
import sqlite3
import ssl
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE_DIR = r'C:\Users\manpo\.gemini\antigravity\scratch\m0904103.github.io'
BRIDGE_DIR = os.path.join(BASE_DIR, 'psc_bridge')
SCAN_FILE = os.path.join(BASE_DIR, 'scan_results.json')
SYMBOLS_TXT = os.path.join(BRIDGE_DIR, 'all_260_symbols.txt')
OUT_JSON = os.path.join(BRIDGE_DIR, 'psc_all_quotes.json')
ENGINE_EXE = os.path.join(BRIDGE_DIR, 'PSCQuoteEngine.exe')
REPORT_TXT = os.path.join(BRIDGE_DIR, 'psc_live_dashboard.txt')
CONFIG_FILE = os.path.join(BASE_DIR, 'config', 'line_config.json')
DB_DIR = r'D:\PSC_Quant_DB'
INTRADAY_DB = os.path.join(DB_DIR, 'intraday_flow.db')


def log_intraday_and_get_deltas(quotes, now_str):
    """將金贏島 62 欄即時快照與完整五檔寫入 D 槽 SQLite，並計算近 15 分鐘外盤買氣加速度"""
    deltas = {}
    try:
        os.makedirs(DB_DIR, exist_ok=True)
        conn = sqlite3.connect(INTRADAY_DB, timeout=10)
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS intraday_snapshots (
                ts TEXT NOT NULL,
                symbol TEXT NOT NULL,
                trade_date TEXT,
                price REAL,
                avg_price REAL,
                in_size INTEGER,
                out_size INTEGER,
                bid5_vol INTEGER,
                ask5_vol INTEGER,
                total_vol INTEGER,
                PRIMARY KEY (ts, symbol)
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_sym_ts ON intraday_snapshots(symbol, ts)")

        rows = []
        for q in quotes:
            if q.get('price', 0) > 0:
                rows.append((
                    now_str, q['symbol'], str(q.get('date', '')),
                    float(q['price']), float(q.get('avg_price', 0)),
                    int(q.get('in_size', 0)), int(q.get('out_size', 0)),
                    int(q.get('bid5_vol', 0)), int(q.get('ask5_vol', 0)),
                    int(q.get('total_vol', 0))
                ))
        if rows:
            cur.executemany(
                "INSERT OR REPLACE INTO intraday_snapshots VALUES (?,?,?,?,?,?,?,?,?,?)",
                rows
            )
            conn.commit()

        cutoff = (datetime.strptime(now_str, '%Y-%m-%d %H:%M:%S') - timedelta(minutes=15)).strftime('%Y-%m-%d %H:%M:%S')
        today_prefix = now_str[:10]
        cur.execute("""
            SELECT symbol, in_size, out_size
            FROM intraday_snapshots
            WHERE ts >= ? AND ts <= ?
            ORDER BY ts ASC
        """, (today_prefix + ' 00:00:00', cutoff))
        base_map = {}
        for sym, in_s, out_s in cur.fetchall():
            base_map[sym] = (in_s, out_s)

        for q in quotes:
            sym = q['symbol']
            if sym in base_map:
                b_in, b_out = base_map[sym]
                d_in = max(0, int(q.get('in_size', 0)) - b_in)
                d_out = max(0, int(q.get('out_size', 0)) - b_out)
                deltas[sym] = (d_in, d_out)
        conn.close()
    except Exception as e:
        print(f"[DB] intraday_flow 寫入略過: {e}")
    return deltas

CORE_HOLDINGS = {
    'VTI':   {'psc': 'VTI.US',   'name': 'VTI 全美股 (15股)', 'cost': 379.00,  'stop': 0.0,    'target': 0.0},
    'DIA':   {'psc': 'DIA.US',   'name': 'DIA 道瓊 (5股)',    'cost': 524.00,  'stop': 0.0,    'target': 0.0},
    '00406A.TW': {'psc': '00406A.TW', 'name': '主動中信台灣收益 (7張)', 'cost': 8.34, 'stop': 0.0, 'target': 0.0},
    '00981A.TW': {'psc': '00981A.TW', 'name': '主動統一台股增長 (追蹤觀察)', 'cost': 0.0, 'stop': 0.0, 'target': 0.0},
}

def to_psc_symbol(sym):
    s = str(sym).strip()
    if '.TW' in s or '.TWO' in s:
        return s.replace('.TWO', '.TW')
    if s[:4].isdigit():
        return s + '.TW'
    return s + '.US'

def sync_all_260_and_report(push_tg=False):
    with open(SCAN_FILE, 'r', encoding='utf-8') as f:
        scan_data = json.load(f)
    stocks = scan_data.get('stocks', [])

    # 收集全站 260 檔 + 核心持股對應
    psc_to_stock = {}
    all_psc_syms = []
    for s in stocks:
        sym = str(s.get('symbol', '')).strip()
        if not sym:
            continue
        ps = to_psc_symbol(sym)
        psc_to_stock[ps] = s
        if ps not in all_psc_syms:
            all_psc_syms.append(ps)

    for info in CORE_HOLDINGS.values():
        if info['psc'] not in all_psc_syms:
            all_psc_syms.append(info['psc'])

    with open(SYMBOLS_TXT, 'w', encoding='utf-8') as f:
        for ps in all_psc_syms:
            f.write(ps + '\n')

    # 等待 6000ms 確保 260 檔批次訂閱全數完成快照更新 (完全隱藏背景視窗)
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    subprocess.run([ENGINE_EXE, SYMBOLS_TXT, OUT_JSON, '6000'], check=False, startupinfo=si, creationflags=0x08000000)

    psc_data = {}
    if os.path.exists(OUT_JSON):
        try:
            with open(OUT_JSON, 'r', encoding='utf-8-sig') as f:
                psc_data = json.load(f)
        except Exception:
            psc_data = {}

    quotes = psc_data.get('quotes', []) if 'error' not in psc_data else []
    quote_map = {q['symbol']: q for q in quotes}
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    today_compact = datetime.now().strftime('%Y%m%d')
    deltas_15m = log_intraday_and_get_deltas(quotes, now_str) if quotes else {}

    # 若台股盤中統一金贏島跨夜連線未刷新當日報價，自動啟動 TWSE 官方 0 延遲 MIS 即時行情雙源融合
    twse_live_map = {}
    tw_syms_all = [str(s.get('symbol', '')) for s in stocks if '.TW' in str(s.get('symbol', ''))]
    fresh_psc_tw = sum(1 for q in quotes if '.TW' in q.get('symbol', '') and str(q.get('date', '')) == today_compact)
    if fresh_psc_tw < 10 and tw_syms_all:
        try:
            sys.path.insert(0, BASE_DIR)
            import auto_sync
            twse_live_map = auto_sync.get_twse_prices(tw_syms_all)
            if '^TWII' in twse_live_map and twse_live_map['^TWII'].get('price'):
                if 'indices' not in scan_data or not isinstance(scan_data['indices'], dict):
                    scan_data['indices'] = {}
                scan_data['indices']['加權指數'] = {'close': twse_live_map['^TWII']['price']}
        except Exception as te:
            print(f"[TWSE-MIS] 雙源備援略過: {te}")

    # 將統一即時報價 + TWSE MIS 0延遲即時行情回寫更新進 scan_results.json
    import re as _re
    def _norm_date(d_str):
        digits = ''.join(ch for ch in str(d_str or '') if ch.isdigit())
        if len(digits) == 8:
            return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
        return None

    updated_count = 0
    for s in stocks:
        sym = str(s.get('symbol', ''))
        ps = to_psc_symbol(sym)
        q = quote_map.get(ps)
        tw_q = twse_live_map.get(sym)
        use_tw_mis = bool(tw_q and tw_q.get('price', 0) > 0 and (not q or str(q.get('date', '')) != today_compact))
        if use_tw_mis:
            p = round(float(tw_q['price']), 2)
            pre = float(tw_q.get('prev_close') or s.get('close') or p)
            chg = round(((p - pre) / pre * 100), 2) if pre > 0 else s.get('change', 0)
            s['price'] = p
            s['close'] = p
            s['open'] = float(tw_q.get('open') or p)
            s['high'] = float(tw_q.get('high') or p)
            s['low'] = float(tw_q.get('low') or p)
            s['change'] = chg
            q_date_raw = tw_q.get('date', today_compact)
            s['price_source'] = f"TWSE證交所即時 ({q_date_raw})"
            s['source'] = 'TWSE證交所即時'
            s['as_of'] = _norm_date(q_date_raw) or datetime.now().strftime('%Y-%m-%d')
            if s.get('technicals'):
                s['technicals']['chg_1d'] = chg
                ma60_v = float(s.get('ma60') or 0)
                if ma60_v > 0:
                    s['technicals']['bias_60ma'] = round((p - ma60_v) / ma60_v * 100.0, 2)
            ma60_p = float(s.get('ma60') or 0)
            if ps == 'SGOV':
                s['signal'] = 'Hold'
                s['is_regular'] = True
                s['gate_status'] = 'CASH_PARKING_EXEMPT'
                s['gate_label'] = '🛡️ 現金停泊標的（免季線閘門）'
                if s.get('auto_order'):
                    s['auto_order']['gate_status'] = 'CASH_PARKING_EXEMPT'
                    s['auto_order']['gate_label'] = '🛡️ 現金停泊標的（免季線閘門）'
            elif ma60_p > 0 and p < ma60_p:
                s['signal'] = 'Avoid'
                s['score'] = min(int(s.get('score', 50)), 58)
                s['erc_weight'] = 0.0
                if s.get('auto_order'):
                    s['auto_order']['gate_status'] = 'BLOCKED_BELOW_MA60'
                    s['auto_order']['gate_label'] = '🔴 盤中跌破季線買進風險閘門禁買'
            elif chg <= -4.5:
                if s.get('signal') in ('Strong Buy', 'Buy'):
                    s['signal'] = 'Hold'
                    s['score'] = min(int(s.get('score', 50)), 75)
                    s['erc_weight'] = 0.0
                    if s.get('auto_order'):
                        s['auto_order']['gate_status'] = 'BLOCKED_INTRADAY_CRASH'
                        s['auto_order']['gate_label'] = f'🔴 盤中急殺買進風險閘門 ({chg:+.1f}%)'
            updated_count += 1
        elif q and q['price'] > 0:
            p = round(q['price'], 2)
            pre = q['pre_close']
            chg = round(((p - pre) / pre * 100), 2) if pre > 0 else s.get('change', 0)
            s['price'] = p
            s['close'] = p
            if s.get('high') is not None:
                s['high'] = round(max(float(s['high']), p), 2)
            if s.get('low') is not None:
                s['low'] = round(min(float(s['low']), p), 2)
            s['change'] = chg
            s['price_source'] = f"統一金贏島即時 ({q['date']})"
            s['source'] = '統一金贏島即時'
            s['as_of'] = _norm_date(q['date']) or datetime.now().strftime('%Y-%m-%d')
            in_v = q['in_size']
            out_v = q['out_size']
            ratio = round(out_v / in_v, 2) if in_v > 0 else 1.0
            bid5 = q.get('bid5_vol', 0)
            ask5 = q.get('ask5_vol', 0)
            ob_ratio = round(bid5 / ask5, 2) if ask5 > 0 else 1.0
            d_in, d_out = deltas_15m.get(ps, (0, 0))
            s['psc_live'] = {
                'avg_price': round(q['avg_price'], 2),
                'in_size': in_v,
                'out_size': out_v,
                'out_in_ratio': ratio,
                'bid5_vol': bid5,
                'ask5_vol': ask5,
                'bid5_ask5_ratio': ob_ratio,
                'delta_in_15m': d_in,
                'delta_out_15m': d_out,
                'total_vol': q['total_vol'],
                'updated_at': now_str
            }
            # 盤中即時雙重買進風險閘門防呆：① 跌破季線立即撤銷買訊、② 盤中急殺 <= -4.5% 或外內盤比 < 0.75 立即撤銷買訊
            ma60_p = float(s.get('ma60') or 0)
            if ps == 'SGOV':
                s['signal'] = 'Hold'
                s['is_regular'] = True
                s['gate_status'] = 'CASH_PARKING_EXEMPT'
                s['gate_label'] = '🛡️ 現金停泊標的（免季線閘門）'
                if s.get('auto_order'):
                    s['auto_order']['gate_status'] = 'CASH_PARKING_EXEMPT'
                    s['auto_order']['gate_label'] = '🛡️ 現金停泊標的（免季線閘門）'
            elif ma60_p > 0 and p < ma60_p:
                s['signal'] = 'Avoid'
                s['score'] = min(int(s.get('score', 50)), 58)
                s['erc_weight'] = 0.0
                if s.get('auto_order'):
                    s['auto_order']['gate_status'] = 'BLOCKED_BELOW_MA60'
                    s['auto_order']['gate_label'] = '🔴 盤中跌破季線買進風險閘門禁買'
            elif chg <= -4.5:
                if s.get('signal') in ('Strong Buy', 'Buy'):
                    s['signal'] = 'Hold'
                    s['score'] = min(int(s.get('score', 50)), 75)
                    s['erc_weight'] = 0.0
                    if s.get('auto_order'):
                        s['auto_order']['gate_status'] = 'BLOCKED_INTRADAY_CRASH'
                        s['auto_order']['gate_label'] = f'🔴 盤中急殺買進風險閘門 ({chg:+.1f}%)'
            elif chg <= -4.5 or ((in_v + out_v) > 50 and ratio < 0.75):
                if s.get('signal') in ('Strong Buy', 'Buy'):
                    s['signal'] = 'Hold'
                    s['score'] = min(int(s.get('score', 50)), 75)
                    s['erc_weight'] = 0.0
                    if s.get('auto_order'):
                        s['auto_order']['gate_status'] = 'BLOCKED_INTRADAY_CRASH'
                        s['auto_order']['gate_label'] = f'🔴 盤中急殺/內盤倒貨買進風險閘門 ({chg:+.1f}% / 外內盤 {ratio:.2f}x)'
            updated_count += 1
        else:
            raw_ps = str(s.get('price_source') or s.get('source') or '')
            if not s.get('source'):
                s['source'] = raw_ps.split('(')[0].strip() if raw_ps else 'Unknown'
            if not s.get('as_of'):
                m_d = _re.search(r'(\d{8}|\d{4}-\d{2}-\d{2})', raw_ps)
                s['as_of'] = _norm_date(m_d.group(1)) if m_d else None

    # 清理 indices 雙 VIX 舊鍵，只保留單一「台指VIX (波動率)」
    if 'indices' in scan_data and isinstance(scan_data['indices'], dict):
        idx_map = scan_data['indices']
        if '台指VIX (波動率)' not in idx_map and '台指 VIX (波動率)' in idx_map:
            idx_map['台指VIX (波動率)'] = idx_map['台指 VIX (波動率)']
        idx_map.pop('台股 VIX (恐慌率)', None)
        idx_map.pop('台指 VIX (波動率)', None)

        # 自動同步 TAIFEX/FinMind 最新外資台指期未平倉淨口數（30 分鐘本機快取，避免過期卡死）
        try:
            import urllib.request as _ureq
            from datetime import timedelta as _td
            _oi_cache_path = os.path.join(BRIDGE_DIR, '.taifex_oi_cache.json')
            _oi_net, _oi_date = None, None
            if os.path.exists(_oi_cache_path) and (time.time() - os.path.getmtime(_oi_cache_path) < 1800):
                with open(_oi_cache_path, 'r', encoding='utf-8') as _cf:
                    _cd = json.load(_cf)
                _oi_net = _cd.get('net_oi')
                _oi_date = _cd.get('as_of')
            if _oi_net is None:
                _s_dt = (datetime.now() - _td(days=10)).strftime('%Y-%m-%d')
                _e_dt = datetime.now().strftime('%Y-%m-%d')
                _fm_url = (
                    f"https://api.finmindtrade.com/api/v4/data"
                    f"?dataset=TaiwanFuturesInstitutionalInvestors&data_id=TX"
                    f"&start_date={_s_dt}&end_date={_e_dt}"
                )
                _req = _ureq.Request(_fm_url, headers={'User-Agent': 'Mozilla/5.0'})
                with _ureq.urlopen(_req, timeout=10) as _resp:
                    _fm_data = json.loads(_resp.read().decode('utf-8')).get('data', [])
                _f_rows = [r for r in _fm_data if r.get('institutional_investors') == '外資']
                if _f_rows:
                    _f_rows.sort(key=lambda r: str(r.get('date', '')))
                    _last = _f_rows[-1]
                    _oi_net = int(round(float(_last['long_open_interest_balance_volume']) - float(_last['short_open_interest_balance_volume'])))
                    _oi_date = str(_last.get('date'))
                    with open(_oi_cache_path, 'w', encoding='utf-8') as _cf:
                        json.dump({'net_oi': _oi_net, 'as_of': _oi_date, 'fetched_at': now_str}, _cf, ensure_ascii=False)
            if _oi_net is not None:
                _oi_obj = {'close': _oi_net, 'as_of': _oi_date, 'source': 'TAIFEX/FinMind'}
                idx_map['外資台指淨未平倉'] = _oi_obj
                idx_map['外資台指淨未平倉 (口)'] = _oi_obj
                idx_map.pop('外資台指期未平倉', None)
                scan_data['taifex_oi'] = _oi_net
                scan_data['taifex_oi_as_of'] = _oi_date
        except Exception as _oi_err:
            print(f"[TAIFEX_OI] 自動同步略過: {_oi_err}")

    try:
        import rsi_closed_loop
        regime, quant_advisor = rsi_closed_loop.compute_dynamic_regime_and_erc(scan_data)
        scan_data['market_regime'] = regime
        scan_data['quant_advisor'] = quant_advisor
    except Exception as re_err:
        print(f"[RSI] 動態狀態略過: {re_err}")

    try:
        import trend_health
        scan_data['trend_health'] = trend_health.compute_trend_health(scan_data)
    except Exception as th_err:
        print(f"[TrendHealth] 略過: {th_err}")

    try:
        import crash_light
        scan_data['momentum_crash_light'] = crash_light.compute_crash_light(scan_data)
    except Exception as cl_err:
        print(f"[CrashLight] 略過: {cl_err}")

    # 清理 history_pool 內嵌舊 updated_at（避免前端誤判為全站更新時間）
    if isinstance(scan_data.get('history_pool'), dict) and 'updated_at' in scan_data['history_pool']:
        scan_data['history_pool']['history_pool_built_at'] = scan_data['history_pool'].pop('updated_at')

    # 動態讀取 psc_bridge/ledger_positions.json（單一真相帳本，絕不寫死在程式碼或前端）
    sgov_node = next((s for s in stocks if s.get('symbol') == 'SGOV'), None)
    etf406_node = next((s for s in stocks if str(s.get('symbol', '')).replace('.TW', '') == '00406A'), None)
    if sgov_node and isinstance(scan_data.get('trend_health'), dict):
        for tk in scan_data['trend_health'].get('tickers', []):
            if tk.get('symbol') == 'SGOV' and sgov_node.get('price'):
                tk['close'] = round(float(sgov_node['price']), 2)
                tk['as_of'] = sgov_node.get('as_of')
                tk['source'] = sgov_node.get('source') or '統一金贏島即時'

    ledger_path = os.path.join(BRIDGE_DIR, 'ledger_positions.json')
    if os.path.exists(ledger_path):
        try:
            with open(ledger_path, 'r', encoding='utf-8') as lf:
                lp_data = json.load(lf)
            if isinstance(lp_data.get('sgov'), dict):
                lp_data['sgov']['live_price'] = round(float(sgov_node['price']), 2) if sgov_node and sgov_node.get('price') else None
                lp_data['sgov']['quote_as_of'] = sgov_node.get('as_of') if sgov_node else None
                lp_data['sgov']['quote_source'] = sgov_node.get('source') if sgov_node else None
            if isinstance(lp_data.get('etf_00406a'), dict):
                lp_data['etf_00406a']['live_price'] = round(float(etf406_node['price']), 2) if etf406_node and etf406_node.get('price') else None
                lp_data['etf_00406a']['quote_as_of'] = etf406_node.get('as_of') if etf406_node else None
                lp_data['etf_00406a']['quote_source'] = etf406_node.get('source') if etf406_node else None
            scan_data['ledger_positions'] = lp_data
        except Exception as lp_err:
            print(f"[Ledger] 讀取 ledger_positions.json 異常: {lp_err}")

    as_of_dates = [str(s.get('as_of')) for s in stocks if s.get('as_of')]
    quote_as_of = max(as_of_dates) if as_of_dates else None

    scan_data['script_run_at'] = now_str
    scan_data['quote_as_of'] = quote_as_of
    scan_data['last_updated'] = now_str
    scan_data['updated_at'] = now_str
    scan_data['update_sources'] = '統一證券金贏島 62欄原生DATA + V4-Yen雙師演算法 + Gen32正統雙師嚴審閉環'
    if 'indices' in scan_data and isinstance(scan_data['indices'], dict):
        foi = scan_data['indices'].get('外資台指淨未平倉', {})
        if isinstance(foi, dict) and foi.get('close') is not None:
            scan_data['taifex_oi'] = int(round(float(foi['close'])))

    # 影子閘門 v2（A級平行驗證，絕不動正式參數與方案C閘門）
    try:
        import shadow_gate_v2
        shadow_gate_v2.evaluate_and_attach(scan_data)
    except Exception as sg_err:
        print(f"[ShadowGateV2] 略過: {sg_err}")

    # Atomic Write 原子寫入，徹底杜絕多進程寫入造成 JSON 損毀
    tmp_scan = SCAN_FILE + f'.tmp.{os.getpid()}'
    with open(tmp_scan, 'w', encoding='utf-8') as f:
        json.dump(scan_data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_scan, SCAN_FILE)

    # 同步寫入網站所有實際發布目錄下的 JSON (Atomic Replace)
    import shutil
    q_dir = os.path.join(BASE_DIR, 'q_quant_888')
    extra_jsons = ['gen31_rsi_status.json', 'gen35_signals.json', 'trend_health.json', 'crash_light.json']
    for sub in ['', 'q_quant_888', 'trading', os.path.join('frontend', 'public')]:
        target_dir = os.path.join(BASE_DIR, sub) if sub else BASE_DIR
        if os.path.exists(target_dir):
            for fname in ['scan_results.json', 'live_portfolio.json']:
                dst = os.path.join(target_dir, fname)
                if os.path.abspath(dst) != os.path.abspath(SCAN_FILE):
                    tmp_dst = dst + f'.tmp.{os.getpid()}'
                    shutil.copy2(SCAN_FILE, tmp_dst)
                    os.replace(tmp_dst, dst)
            for ef in extra_jsons:
                cands = [p for p in [os.path.join(BRIDGE_DIR, ef), os.path.join(BASE_DIR, ef), os.path.join(q_dir, ef)] if os.path.exists(p)]
                src_ef = max(cands, key=os.path.getmtime) if cands else None
                dst_ef = os.path.join(target_dir, ef)
                if src_ef and os.path.abspath(src_ef) != os.path.abspath(dst_ef):
                    tmp_ef = dst_ef + f'.tmp.{os.getpid()}'
                    shutil.copy2(src_ef, tmp_ef)
                    os.replace(tmp_ef, dst_ef)

    # ──────────────────────────────────────────────
    # 產出 100% 對齊網站「高勝率買進邏輯」的戰情報告
    # ──────────────────────────────────────────────
    lines = []
    lines.append(f"🚀【q_quant_888 × 統一金贏島 62欄即時同步與高勝率買進報告】")
    lines.append(f"⏰ 同步時間：{now_str} ｜ 已將 {updated_count}/{len(stocks)} 檔統一即時數據寫回網站！\n")

    lines.append("🛡️ 【一、張大哥核心持倉即時體檢】")
    for orig_sym, info in CORE_HOLDINGS.items():
        q = quote_map.get(info['psc'])
        if not q or q['price'] <= 0:
            continue
        p = q['price']
        pre = q['pre_close']
        chg = ((p - pre) / pre * 100) if pre > 0 else 0
        in_v, out_v = q['in_size'], q['out_size']
        ratio = (out_v / in_v) if in_v > 0 else 1.0
        tag = "🟢外盤搶買" if out_v > in_v else "🔴內盤賣壓"
        cost_str = f" | 成本:{info['cost']:.2f} ({(p-info['cost'])/info['cost']*100:+.2f}%)" if info['cost'] > 0 else ""
        lines.append(f"• {info['name']} ({orig_sym}): {p:.2f} ({chg:+.2f}%) | {tag} (比 {ratio:.2f}){cost_str}")

    lines.append("\n🎯 【二、對齊網站 V4-Yen 高勝率買進標的（非亂槍追高）】")
    buy_targets = []
    watch_targets = []
    for s in stocks:
        sig = str(s.get('signal', ''))
        tactic = str(s.get('tactic', ''))
        bt = s.get('backtest') or {}
        wr = bt.get('win_rate', 0)
        ps = to_psc_symbol(s.get('symbol', ''))
        q = quote_map.get(ps)
        if not q or q['price'] <= 0:
            continue
        p = q['price']
        pre = q['pre_close']
        chg = ((p - pre) / pre * 100) if pre > 0 else 0
        in_v, out_v = q['in_size'], q['out_size']
        ratio = (out_v / in_v) if in_v > 0 else 1.0

        item = (wr, s.get('score', 0), s.get('symbol'), s.get('name'), sig, p, chg, ratio, q['avg_price'], tactic)
        if 'Buy' in sig:
            buy_targets.append(item)
        elif '一號追蹤候選' in tactic or (wr >= 70 and s.get('score', 0) >= 80):
            watch_targets.append(item)

    buy_targets.sort(reverse=True, key=lambda x: (x[0], x[1], x[7]))
    watch_targets.sort(reverse=True, key=lambda x: (x[0], x[1], x[7]))

    if buy_targets:
        lines.append("🔥 [已觸發買進/準觸發區]：")
        for wr, sc, sym, name, sig, p, chg, ratio, avg_p, tactic in buy_targets:
            flow = "🟢外盤買超" if ratio >= 1.0 else "🟡洗盤內盤"
            lines.append(f"• {name} ({sym}) [{sig}] 勝率:{wr}% 評分:{sc} | 現價 {p:.2f} ({chg:+.2f}%) | {flow} {ratio:.2f}x | 均價:{avg_p:.2f}")
    else:
        lines.append("• 目前暫無 Strong Buy / Buy 標的。")

    if watch_targets:
        lines.append("\n👀 [72%高勝率 守季線蓄勢候選]：")
        for wr, sc, sym, name, sig, p, chg, ratio, avg_p, tactic in watch_targets[:8]:
            flow = "🟢外盤搶" if ratio >= 1.0 else "🔴內盤洗"
            lines.append(f"• {name} ({sym}) 勝率:{wr}% 評分:{sc} | 現價 {p:.2f} ({chg:+.2f}%) | {flow} {ratio:.2f}x")

    try:
        import news_radar
        lines.extend(news_radar.get_news_digest_lines(limit=5, force='--force' in sys.argv))
    except Exception as ne:
        print(f"[News] 雷達略過: {ne}")

    report_str = "\n".join(lines)
    with open(REPORT_TXT, 'w', encoding='utf-8') as f:
        f.write(report_str)
    print(report_str)

    if push_tg and os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            cfg = json.load(f)
        tg_token = cfg.get('telegram_bot_token', '').strip()
        if tg_token:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            payload = json.dumps({'chat_id': '7660257976', 'text': report_str}).encode('utf-8')
            req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
            try:
                urllib.request.urlopen(req, context=ctx, timeout=20)
                print("\n[Telegram] 高勝率同步戰報已推送！")
            except Exception as e:
                print(f"\n[Telegram] 推送失敗: {e}")

    # 自動 Git Push 更新線上網站 (僅當帶 --git 參數時觸發，距離上次推送滿 180 秒即推，避免 modulo 錯開)
    if '--git' in sys.argv:
        push_stamp = os.path.join(BASE_DIR, 'psc_bridge', '.last_git_push')
        should_push = '--force' in sys.argv
        if not should_push:
            try:
                last_t = float(open(push_stamp, 'r').read().strip()) if os.path.exists(push_stamp) else 0.0
                should_push = (time.time() - last_t) >= 180.0
            except Exception:
                should_push = True
        if should_push:
            try:
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0
                cf = 0x08000000
                add_candidates = [
                    'scan_results.json', 'live_portfolio.json',
                    'q_quant_888/scan_results.json', 'q_quant_888/live_portfolio.json',
                    'gen31_rsi_status.json', 'q_quant_888/gen31_rsi_status.json', 'frontend/public/gen31_rsi_status.json', 'trading/gen31_rsi_status.json',
                    'q_quant_888/gen35_signals.json', 'frontend/public/gen35_signals.json',
                    'trend_health.json', 'q_quant_888/trend_health.json', 'frontend/public/trend_health.json',
                    'crash_light.json', 'q_quant_888/crash_light.json', 'frontend/public/crash_light.json',
                    'trading/scan_results.json', 'trading/live_portfolio.json',
                    'frontend/public/scan_results.json', 'frontend/public/live_portfolio.json',
                    'news_radar.json', 'q_quant_888/news_radar.json'
                ]
                existing_files = [f for f in add_candidates if os.path.exists(os.path.join(BASE_DIR, f))]
                subprocess.run(['git', 'add'] + existing_files, cwd=BASE_DIR, check=False, startupinfo=si, creationflags=cf)
                res = subprocess.run(['git', 'commit', '-m', f'auto(psc): sync live quotes {now_str}'], cwd=BASE_DIR, capture_output=True, text=True, startupinfo=si, creationflags=cf)
                stashed = subprocess.run(['git', 'stash', 'push', '-m', 'auto-psc-sync'], cwd=BASE_DIR, capture_output=True, text=True, startupinfo=si, creationflags=cf)
                subprocess.run(['git', 'fetch', 'origin', 'main'], cwd=BASE_DIR, check=False, startupinfo=si, creationflags=cf)
                subprocess.run(['git', 'merge', '-X', 'ours', '--no-edit', 'origin/main'], cwd=BASE_DIR, check=False, startupinfo=si, creationflags=cf)
                if stashed.returncode == 0 and 'No local changes' not in (stashed.stdout or ''):
                    pop_res = subprocess.run(['git', 'stash', 'pop'], cwd=BASE_DIR, capture_output=True, text=True, startupinfo=si, creationflags=cf)
                    if pop_res.returncode != 0:
                        subprocess.run(['git', 'checkout', '--ours', '--', '.'], cwd=BASE_DIR, check=False, startupinfo=si, creationflags=cf)
                        subprocess.run(['git', 'reset', 'HEAD'], cwd=BASE_DIR, check=False, startupinfo=si, creationflags=cf)
                        subprocess.run(['git', 'stash', 'drop'], cwd=BASE_DIR, check=False, startupinfo=si, creationflags=cf)
                push_res = subprocess.run(['git', '-c', 'http.postBuffer=524288000', 'push', 'origin', 'main'], cwd=BASE_DIR, capture_output=True, text=True, startupinfo=si, creationflags=cf)
                log_path = os.path.join(BASE_DIR, 'psc_bridge', 'git_sync.log')
                if push_res.returncode == 0 and res.returncode == 0:
                    with open(push_stamp, 'w') as pf:
                        pf.write(str(time.time()))
                    with open(log_path, 'a', encoding='utf-8') as lf:
                        lf.write(f"[{now_str}] COMMIT+PUSH OK ({len(existing_files)} files)\n")
                    print("[GitHub] 已將統一即時數據自動同步至線上網站！")
                else:
                    with open(log_path, 'a', encoding='utf-8') as lf:
                        lf.write(f"[{now_str}] SYNC WARN commit_rc={res.returncode} push_rc={push_res.returncode}: {(push_res.stderr or res.stdout or '').strip()[:160]}\n")
                    print(f"[GitHub] 同步異常: commit={res.returncode} push={push_res.returncode} {push_res.stderr}")
            except Exception as ge:
                print(f"[GitHub] 自動推送異常: {ge}")


def is_psc_running():
    """偵測統一金贏島 (daqPSCAP.exe / DAQPSCAPProxy.exe) 是否正開啟運行中"""
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        out = subprocess.check_output(
            ['tasklist', '/FI', 'IMAGENAME eq daqPSCAP.exe', '/NH'],
            startupinfo=si, creationflags=0x08000000, text=True, errors='ignore'
        )
        if 'daqPSCAP.exe' in out:
            return True
    except Exception:
        pass
    return False


if __name__ == '__main__':
    # 只要張大哥開著統一金贏島 (daqPSCAP.exe)，不論是否為開盤時段皆 24 小時全天候時時同步！
    now = datetime.now()
    hm = now.hour * 100 + now.minute
    wd = now.weekday() # 0=Mon .. 6=Sun
    in_tw = (wd < 5) and (900 <= hm <= 1335)
    in_us = (wd < 5 and hm >= 2230) or (1 <= wd <= 5 and hm <= 505)
    psc_open = is_psc_running()
    # 每個交易日 15:45 後自動執行一次盤後真實籌碼/財報/日K/RSI帳本驗算閉環
    stamp_file = r'D:\PSC_Quant_DB\last_postmarket_enrich.txt'
    today_ymd = now.strftime('%Y-%m-%d')
    done_today = False
    if os.path.exists(stamp_file):
        try:
            with open(stamp_file, 'r', encoding='utf-8') as sf:
                done_today = (sf.read().strip() == today_ymd)
        except Exception:
            done_today = False

    if '--enrich' in sys.argv or (wd < 5 and hm >= 1545 and not done_today):
        try:
            import enrich_chips_fundamentals
            import rsi_closed_loop
            enrich_chips_fundamentals.main()
            rsi_closed_loop.main()
            with open(stamp_file, 'w', encoding='utf-8') as sf:
                sf.write(today_ymd)
        except Exception as ee:
            print(f"[PostMarket] 盤後閉環執行異常: {ee}")

    # Gen 31 憲法層 × AI 遞迴進化引擎 (每小時或強制執行時自動快照 + T+5/T+20 對帳 + 影子進化)
    rsi_stamp = os.path.join(BRIDGE_DIR, '.last_gen31_rsi')
    need_rsi = '--rsi' in sys.argv or '--force' in sys.argv
    if not need_rsi:
        if not os.path.exists(rsi_stamp):
            need_rsi = True
        else:
            try:
                with open(rsi_stamp, 'r', encoding='utf-8') as rf:
                    need_rsi = (time.time() - float(rf.read().strip())) >= 3600.0
            except Exception:
                need_rsi = True
    if need_rsi:
        try:
            import rsi_evolution_engine
            rsi_evolution_engine.run_gen31_cycle()
            with open(rsi_stamp, 'w', encoding='utf-8') as rf:
                rf.write(str(time.time()))
        except Exception as re_err:
            print(f"[Gen31-RSI] 遞迴引擎略過: {re_err}")

    # 若統一金贏島未開啟且非盤中，每 15 分鐘仍自動透過 TWSE/期交所補齊最新數據並推送網站，確保永不中斷
    if '--force' in sys.argv or psc_open or in_tw or in_us or (now.minute % 15 == 0):
        sync_all_260_and_report(push_tg='--notify' in sys.argv)
    else:
        print(f"[{now.strftime('%H:%M:%S')}] 統一金贏島未開啟且非15分整點同步窗，靜默待命。")
