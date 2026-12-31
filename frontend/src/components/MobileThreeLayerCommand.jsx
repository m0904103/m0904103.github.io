import React, { useEffect, useState } from 'react';
import { ShieldAlert, ShieldCheck, Wallet, AlertTriangle, Activity, ChevronDown, ChevronUp, Clock } from 'lucide-react';

function parseAgeHours(tsStr) {
  if (!tsStr) return 999;
  const normalized = String(tsStr).replace(' +08:00', '').replace(' ', 'T');
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return 999;
  const sg2 = liveData?.shadow_gate_v2 || null;

  return (Date.now() - d.getTime()) / 3600000;
}

export default function MobileThreeLayerCommand({
  stocks,
  indices,
  taifexOi,
  screenMode = 'tw',
  onChangeScreenMode,
  layer3Expanded,
  onToggleLayer3,
}) {
  const [liveData, setLiveData] = useState(null);
  const [crashLight, setCrashLight] = useState(null);
  const [trendHealth, setTrendHealth] = useState(null);
  const setScreenMode = (nextMode) => {
    if (onChangeScreenMode) onChangeScreenMode(nextMode);
  };

  useEffect(() => {
    const t = Date.now();
    fetch(`./live_portfolio.json?t=${t}`, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d) setLiveData(d); })
      .catch(() => {});
    fetch(`./crash_light.json?t=${t}`, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d) setCrashLight(d); })
      .catch(() => {});
    fetch(`./trend_health.json?t=${t}`, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d) setTrendHealth(d); })
      .catch(() => {});
  }, []);

  const mr = liveData?.market_regime || stocks?.market_regime || {};
  const rawCashPct = mr?.cash_pct;
  const rawForeignOi = mr?.foreign_oi ?? taifexOi ?? null;
  const isDataMissing =
    mr?.data_missing === true ||
    mr?.code === 'DATA_MISSING' ||
    rawCashPct === null ||
    rawCashPct === undefined ||
    rawForeignOi === null ||
    rawForeignOi === undefined;

  const cashPct = isDataMissing ? null : Number(rawCashPct);
  const foreignOi = isDataMissing ? null : Number(rawForeignOi);
  const orbMode = mr?.orb_mode || '無法判定';
  const isBreakerLocked = !isDataMissing && (mr?.code === 'BEAR_LIQUIDITY_CRISIS' || mr?.taiex_above_ma60 === false || orbMode.includes('買進風險閘門') || orbMode.includes('鎖定') || orbMode.includes('禁買') || foreignOi <= -70000);

  const cl = crashLight || liveData?.momentum_crash_light;
  const th = trendHealth || liveData?.trend_health;

  const scriptRunAt = liveData?.script_run_at || liveData?.updated_at || liveData?.last_updated || '';
  const quoteAsOf = liveData?.quote_as_of || '';
  const clTs = cl?.updated_at || scriptRunAt;
  const thTs = th?.updated_at || scriptRunAt;

  const todayLocal = (() => {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  })();

  const formatQuoteDateZh = (ymd) => {
    if (!ymd || !/^\d{4}-\d{2}-\d{2}$/.test(ymd)) return '未知日期';
    const [, mm, dd] = ymd.split('-');
    return `${Number(mm)} 月 ${Number(dd)} 日`;
  };

  const isQuoteNotToday = Boolean(quoteAsOf && quoteAsOf !== todayLocal);
  const isMainStale = parseAgeHours(scriptRunAt) > 24 || isQuoteNotToday;
  const isClStale = parseAgeHours(clTs) > 24;
  const isThStale = parseAgeHours(thTs) > 24;

  // 單一真相渲染：全站同一標的優先讀 stocks.tw / stocks.us（scan_results.json 單一價格來源）
  const allList = [...(stocks?.tw || []), ...(stocks?.us || []), ...(liveData?.stocks || [])];
  const findStock = (sym) => allList.find((s) => String(s?.symbol || '').replace('.TW', '') === sym) || null;
  const findPrice = (sym) => {
    const found = findStock(sym);
    const p = Number(found?.price || found?.close || 0);
    return p > 0 ? p : null;
  };

  const ledger = liveData?.ledger_positions || null;
  const etf406Ledger = ledger?.etf_00406a || null;
  const sgovLedger = ledger?.sgov || null;
  const jointLedger = ledger?.joint_vti_dia || null;
  const ledgerTs = ledger?.ledger_updated_at || null;

  const etf406Node = findStock('00406A');
  const etf406Price = etf406Ledger?.live_price ?? findPrice('00406A');
  const etf406AsOf = etf406Ledger?.quote_as_of || etf406Node?.as_of || null;
  const etf406Lots = etf406Ledger?.lots ?? null;
  const remP1 = etf406Ledger?.remove_price_1 ?? null;
  const remP2 = etf406Ledger?.remove_price_2 ?? null;
  const isEtf406Stale = Boolean(etf406AsOf && etf406AsOf !== todayLocal);
  const distP1 = (etf406Price !== null && remP1) ? ((etf406Price - remP1) / remP1 * 100).toFixed(1) : '--';
  const distP2 = (etf406Price !== null && remP2) ? ((etf406Price - remP2) / remP2 * 100).toFixed(1) : '--';
  const etf406Sold = etf406Ledger?.status === 'SOLD' || etf406Lots === 0;
  const etf406Alert = etf406Sold
    ? 'sold'
    : (etf406Price === null || !remP1 || !remP2)
    ? 'gray'
    : etf406Price <= remP2
    ? 'red'
    : etf406Price <= remP1
    ? 'amber'
    : 'emerald';

  const sgovNode = findStock('SGOV');
  const sgovPrice = sgovLedger?.live_price ?? findPrice('SGOV');
  const sgovAsOf = sgovLedger?.quote_as_of || sgovNode?.as_of || null;
  const isSgovStale = Boolean(sgovAsOf && parseAgeHours(`${sgovAsOf} 23:59:59`) > 36);
  const sgovShares = sgovLedger?.shares ?? null;
  const sgovCostAvg = sgovLedger?.cost_avg_incl_fee ?? null;
  const sgovFillPrice = sgovLedger?.fill_price ?? null;
  const sgovFillDate = sgovLedger?.fill_date || null;
  const sgovUsdCash = sgovLedger?.usd_cash_remaining ?? null;
  const sgovLabel = sgovLedger?.label || (sgovShares !== null ? `已持有 ${sgovShares} 股` : '帳本未同步');

  // 美股模式首屏指標（不連坐台指期）
  const liveIndices = liveData?.indices || indices || {};
  const usVixRaw = liveIndices['美國 VIX (恐慌)']?.close ?? liveIndices['US VIX (恐慌)']?.close ?? liveIndices['US VIX']?.close ?? cl?.conditions?.vix_high?.us_vix ?? null;
  const spyStock = findStock('SPY');
  const qqqStock = findStock('QQQ');
  const spyPrice = Number(spyStock?.price || spyStock?.close || 0);
  const spyMa60 = Number(spyStock?.ma60 || 0);
  const qqqPrice = Number(qqqStock?.price || qqqStock?.close || 0);
  const qqqMa60 = Number(qqqStock?.ma60 || 0);
  const spyBias = (spyPrice > 0 && spyMa60 > 0) ? ((spyPrice - spyMa60) / spyMa60 * 100).toFixed(1) : '--';
  const qqqBias = (qqqPrice > 0 && qqqMa60 > 0) ? ((qqqPrice - qqqMa60) / qqqMa60 * 100).toFixed(1) : '--';
  const usDefenseSyms = ['PGR', 'ITA', 'COST', 'V', 'MA', 'LLY'];
  const usDefenseDetails = usDefenseSyms.map((sym) => {
    const st = findStock(sym);
    const p = Number(st?.price || st?.close || 0);
    const m = Number(st?.ma60 || 0);
    const p2 = Number(p.toFixed(2));
    const m2 = Number(m.toFixed(2));
    const above = p2 > 0 && m2 > 0 && p2 > m2;
    const atMa60 = p2 > 0 && m2 > 0 && p2 === m2;
    return { sym, price: p, ma60: m, above, atMa60 };
  });
  const usDefenseAbove = usDefenseDetails.filter((d) => d.above).map((d) => d.sym);
  const usSessionLabel = liveData?.us_quote_session || (() => {
    const hr = new Date().getHours();
    const min = new Date().getMinutes();
    const hm = hr * 60 + min;
    const sg2 = liveData?.shadow_gate_v2 || null;

  return (hm >= 300 && hm < 1290) ? '收盤' : '盤中';
  })();
  const twSessionLabel = (() => {
    const d = new Date();
    const day = d.getDay();
    const hm = d.getHours() * 60 + d.getMinutes();
    if (day >= 1 && day <= 5) {
      if (hm >= 540 && hm < 810) return '盤中';
      if (hm >= 810) return '收盤';
    }
    return '前收';
  })();
  const twiiClose = liveIndices['加權指數']?.close ?? liveIndices['TWII']?.close ?? null;
  const twiiBias = cl?.conditions?.market_below_ma60?.tw_bias_ma60_pct ?? null;
  const twiiChg = cl?.conditions?.sharp_rebound?.tw_chg_1d_pct ?? null;

  const sg2 = liveData?.shadow_gate_v2 || null;

  return (
    <section aria-label="戰情室三層決策總覽" className="space-y-4">
      {/* ==================== 第一層：首屏四卡片（2x2 網格，手機 3 秒看完） ==================== */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-1">
        <div className="flex flex-wrap items-center gap-2">
          <div className="text-sm font-black text-white tracking-wide">
            ⚡ 第一層：3 秒核心決策總覽
          </div>
          <div className="flex items-center gap-1 p-0.5 rounded-xl bg-black/40 border border-white/10 text-xs font-black">
            <button
              type="button"
              onClick={() => setScreenMode('tw')}
              className={`px-2.5 py-1 rounded-lg transition-all cursor-pointer ${
                screenMode === 'tw' ? 'bg-amber-500 text-black shadow' : 'text-gray-300 hover:text-white'
              }`}
            >
              🇹🇼 台股模式
            </button>
            <button
              type="button"
              onClick={() => setScreenMode('us')}
              className={`px-2.5 py-1 rounded-lg transition-all cursor-pointer ${
                screenMode === 'us' ? 'bg-blue-500 text-white shadow' : 'text-gray-300 hover:text-white'
              }`}
            >
              🇺🇸 美股模式
            </button>
          </div>
          <span className="text-[11px] text-gray-400">
            （21:30–04:00 自動切換美股模式）
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className={`flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border ${
            isQuoteNotToday
              ? 'bg-amber-950/60 border-amber-500/50 text-amber-300 font-bold'
              : 'bg-emerald-950/40 border-emerald-500/30 text-emerald-300'
          }`}>
            <Clock size={12} />
            <span>報價日：{quoteAsOf || '讀取中...'}（{screenMode === 'us' ? `美股${usSessionLabel}` : `台股${twSessionLabel}`}）</span>
            {isQuoteNotToday && (
              <span>⚠️ 報價為 {formatQuoteDateZh(quoteAsOf)}收盤</span>
            )}
          </div>
          <div className="flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border bg-white/5 border-white/10 text-gray-400">
            <span>腳本執行：{scriptRunAt || '讀取中...'}</span>
          </div>
          {(() => {
            const audit = liveData?.dual_source_audit || stocks?.dual_source_audit;
            if (!audit) {
              const sg2 = liveData?.shadow_gate_v2 || null;

  return (
                <div className="flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border bg-white/5 border-white/10 text-gray-400">
                  <span>雙源核對：載入中...</span>
                </div>
              );
            }
            if (audit.status === 'MISMATCH') {
              const sg2 = liveData?.shadow_gate_v2 || null;

  return (
                <div className="flex items-center gap-1.5 text-xs px-3 py-1 rounded-full border bg-red-950/80 border-red-500 text-red-200 font-black animate-pulse">
                  <span>{audit.message}</span>
                </div>
              );
            }
            const sg2 = liveData?.shadow_gate_v2 || null;

  return (
              <div className="flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border bg-emerald-950/40 border-emerald-500/30 text-emerald-300">
                <span>{audit.message}</span>
              </div>
            );
          })()}
        </div>
      </div>

      {screenMode === 'us' ? (
        <div className="space-y-3">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
            {/* 美股卡 1：美股 VIX */}
            <div className="rounded-2xl p-4 border bg-[#121822] border-blue-500/40 shadow-lg">
              <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
                <span>美股 VIX (CBOE ^VIX)</span>
                <Activity size={18} className="text-blue-400" />
              </div>
              <div className="mt-2 text-2xl md:text-3xl font-black font-mono text-blue-300">
                {usVixRaw != null ? Number(usVixRaw).toFixed(2) : '--'}
              </div>
              <div className="mt-1.5 text-xs text-gray-300">
                美股站上季線廣度：{mr?.us_breadth_60ma ?? '--'}%（母體 {stocks?.us?.length || 126} 檔美股｜免台指連坐）
              </div>
            </div>

            {/* 美股卡 2：SPY / QQQ 季線位置 */}
            <div className={`rounded-2xl p-4 border shadow-lg ${
              (spyPrice > spyMa60 && spyMa60 > 0) ? 'bg-emerald-950/35 border-emerald-500/40' : 'bg-amber-950/35 border-amber-500/40'
            }`}>
              <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
                <span>SPY / QQQ 季線位置</span>
                <ShieldCheck size={18} className="text-amber-300" />
              </div>
              <div className="mt-2 text-base md:text-lg font-black font-mono text-white space-y-0.5">
                <div>
                  SPY {spyPrice > 0 ? `$${spyPrice.toFixed(2)}` : '--'} <span className={Number(spyBias) >= 0 ? 'text-emerald-300 text-xs' : 'text-amber-300 text-xs'}>({spyBias !== '--' ? `${Number(spyBias) >= 0 ? '+' : ''}${spyBias}%` : '--'})</span>
                </div>
                <div>
                  QQQ {qqqPrice > 0 ? `$${qqqPrice.toFixed(2)}` : '--'} <span className={Number(qqqBias) >= 0 ? 'text-emerald-300 text-xs' : 'text-amber-300 text-xs'}>({qqqBias !== '--' ? `${Number(qqqBias) >= 0 ? '+' : ''}${qqqBias}%` : '--'})</span>
                </div>
              </div>
              <div className="mt-1 text-[11px] text-gray-400">
                60MA：SPY {spyMa60 > 0 ? `$${spyMa60.toFixed(2)}` : '--'} ｜ QQQ {qqqMa60 > 0 ? `$${qqqMa60.toFixed(2)}` : '--'}
              </div>
            </div>

            {/* 美股卡 3：美股防禦名單季線狀態 */}
            <div className="rounded-2xl p-4 border bg-[#131C24] border-cyan-500/40 shadow-lg">
              <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
                <span>美股防禦名單季線狀態</span>
                <ShieldCheck size={18} className="text-cyan-400" />
              </div>
              <div className="mt-2 text-2xl md:text-3xl font-black font-mono text-cyan-300">
                {usDefenseAbove.length}/{usDefenseSyms.length} 站上季線
              </div>
              <div className="mt-2 flex flex-wrap gap-1 text-[11px] font-mono">
                {usDefenseDetails.map((d) => (
                  <span
                    key={d.sym}
                    className={`px-1.5 py-0.5 rounded border ${
                      d.above
                        ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                        : d.atMa60
                        ? 'bg-amber-500/15 border-amber-500/35 text-amber-300'
                        : 'bg-rose-500/15 border-rose-500/35 text-rose-300'
                    }`}
                    title={d.price > 0 && d.ma60 > 0 ? `現價 $${d.price.toFixed(2)} vs 60MA $${d.ma60.toFixed(2)}` : '無資料'}
                  >
                    {d.above ? '✅' : d.atMa60 ? '🟡貼季線' : '❌'} {d.sym}
                  </span>
                ))}
              </div>
            </div>

            {/* 美股卡 4：SGOV 持股 */}
            <div className="rounded-2xl p-4 border bg-emerald-950/30 border-emerald-500/40 shadow-lg">
              <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
                <span>SGOV 美元短債盾</span>
                <Wallet size={18} className="text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl md:text-3xl font-black font-mono text-emerald-300">
                {sgovShares !== null ? `${sgovShares} 股` : '未同步'}
              </div>
              <div className="mt-1.5 text-xs text-gray-300 font-mono">
                現價 {sgovPrice !== null ? `$${sgovPrice.toFixed(2)}` : '--'} ｜ 現金 {sgovUsdCash !== null ? `$${Number(sgovUsdCash).toLocaleString()}` : '--'}
              </div>
            </div>
          </div>

          {/* 台股狀態縮到下方並明確標明「台股」 */}
          <div className="rounded-xl px-4 py-2.5 border border-red-500/35 bg-red-950/20 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-black text-red-300">🇹🇼 台股狀態（僅供台股參考，不連坐美股）：</span>
              <span className="font-bold text-gray-200">
                台股買進風險閘門：{isDataMissing ? '⚪ 無法判定' : isBreakerLocked ? '🔴 鎖定禁買' : '🟢 已解除'}（外資期貨 {foreignOi !== null ? `${foreignOi.toLocaleString()} 口` : '--'}）
              </span>
              <span className="font-bold text-gray-200">
                ｜ 台股崩盤預警燈：{cl?.light === 'red' ? '🔴 紅燈高危' : cl?.light === 'yellow' ? '🟡 黃燈警戒' : '🟢 綠燈正常'}（{cl ? `${cl.active_conditions_count}/3` : '--'}）
              </span>
            </div>
            <button
              type="button"
              onClick={() => setScreenMode('tw')}
              className="text-amber-300 hover:underline font-bold cursor-pointer"
            >
              展開台股模式 →
            </button>
          </div>
        </div>
      ) : (
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
        {/* 卡片 1：買進風險閘門（狀態警示卡永不灰化，紅燈必須醒目） */}
        <div className={`rounded-2xl p-4 border shadow-lg transition-all ${
          isDataMissing
            ? 'bg-gray-900/60 border-gray-500/40'
            : isBreakerLocked
            ? 'bg-red-950/40 border-red-500/40'
            : 'bg-emerald-950/40 border-emerald-500/40'
        }`}>
          <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
            <span>買進風險閘門</span>
            {isDataMissing ? <AlertTriangle size={18} className="text-gray-400" /> : isBreakerLocked ? <ShieldAlert size={18} className="text-red-400" /> : <ShieldCheck size={18} className="text-emerald-400" />}
          </div>
          <div className={`mt-2 text-xl md:text-2xl font-black tracking-tight ${
            isDataMissing ? 'text-gray-300' : isBreakerLocked ? 'text-red-400' : 'text-emerald-400'
          }`}>
            {isDataMissing ? '⚪ 無法判定' : isBreakerLocked ? '🔴 鎖定禁買' : '🟢 已解除'}
          </div>
          <div className="mt-1.5 text-sm text-gray-300 font-mono space-y-0.5">
            <div>
              加權指數 {twiiClose != null ? Number(twiiClose).toLocaleString() : '--'}
              {twiiChg != null ? ` (${twiiChg >= 0 ? '+' : ''}${twiiChg}%)` : ''}
              {twiiBias != null ? `｜季線 ${twiiBias >= 0 ? '+' : ''}${twiiBias}%` : ''}
            </div>
            <div>
              {isDataMissing
                ? '數據缺失（不自動鎖定或解除）'
                : `外資期貨 ${foreignOi.toLocaleString()} 口（截至 ${liveData?.taifex_oi_as_of || stocks?.taifex_oi_as_of || quoteAsOf || '--'}）`}
            </div>
          </div>
          <div className="mt-1.5 text-[11px] text-gray-400 leading-snug">
            解鎖：指數站上季線且外資淨空回到 -50,000 以內轉綠；-50,000 至 -70,000 黃燈半倉；季線下或 &lt;= -70,000 紅燈全鎖
          </div>
        </div>

        {/* 卡片 2：cash_pct 現金水位 */}
        <div className={`rounded-2xl p-4 border bg-[#141A21] border-amber-500/35 shadow-lg ${
          isMainStale ? 'grayscale opacity-80' : ''
        }`}>
          <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
            <span>憲法現金水位</span>
            <Wallet size={18} className="text-amber-400" />
          </div>
          <div className="mt-2 text-2xl md:text-3xl font-black font-mono text-amber-300">
            {isDataMissing ? '數據缺失' : `${cashPct}%`}
          </div>
          <div className="mt-1.5 text-sm text-gray-300">
            {isDataMissing ? '無法判定權益上限' : `權益上限 ${Math.max(0, 100 - cashPct)}%（單一真相）`}
          </div>
        </div>

        {/* 卡片 3：崩盤預警燈（狀態警示卡永不灰化，警示燈必須醒目） */}
        <div className={`rounded-2xl p-4 border shadow-lg ${
          cl?.light === 'red'
            ? 'bg-red-950/40 border-red-500/40'
            : cl?.light === 'yellow'
            ? 'bg-amber-950/35 border-amber-500/40'
            : 'bg-emerald-950/35 border-emerald-500/40'
        }`}>
          <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
            <span>台股崩盤預警燈</span>
            <AlertTriangle size={18} className={
              cl?.light === 'red' ? 'text-red-400' : cl?.light === 'yellow' ? 'text-amber-400' : 'text-emerald-400'
            } />
          </div>
          <div className={`mt-2 text-xl md:text-2xl font-black ${
            cl?.light === 'red' ? 'text-red-400' : cl?.light === 'yellow' ? 'text-amber-300' : 'text-emerald-400'
          }`}>
            {cl?.light === 'red' ? '🔴 紅燈高危' : cl?.light === 'yellow' ? '🟡 黃燈警戒' : '🟢 綠燈正常'}
          </div>
          <div className="mt-1.5 text-sm text-gray-300 truncate">
            {cl
              ? `成立 ${cl.active_conditions_count}/3（台VIX ${Number(cl.conditions?.vix_high?.tw_vix ?? 0).toFixed(2)}｜美VIX ${Number(cl.conditions?.vix_high?.us_vix ?? 0).toFixed(2)}）`
              : '載入中...'}
            {isClStale && clTs && ' ⚠️ 過期'}
          </div>
          <div className="mt-1 text-[11px] text-gray-400">
            僅警示台股風險，不連坐美股禁買
          </div>
        </div>

        {/* 卡片 4：趨勢健康度 */}
        <div className={`rounded-2xl p-4 border shadow-lg ${
          isThStale ? 'grayscale opacity-75' : ''
        } ${
          th?.tone === 'emerald'
            ? 'bg-emerald-950/35 border-emerald-500/40'
            : th?.tone === 'red'
            ? 'bg-red-950/40 border-red-500/40'
            : 'bg-cyan-950/30 border-cyan-500/35'
        }`}>
          <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
            <span>2027 趨勢健康度</span>
            <Activity size={18} className="text-cyan-400" />
          </div>
          <div className="mt-2 text-2xl md:text-3xl font-black font-mono text-cyan-300">
            {th ? `${th.risk_sleeve_health_pct ?? th.weighted_health_pct}%` : '--'}
          </div>
          <div className="mt-1.5 text-sm text-gray-300 truncate">
            {th ? `風險袖(不含SGOV) · 含SGOV ${th.weighted_health_pct}% · ${th.above_ma60_count}/${th.total_tickers ?? 16}` : '載入中...'}
            {isThStale && thTs && ' ⚠️ 過期'}
          </div>
        </div>
      </div>
      )}

      {/* ── 影子閘門 v2 平行驗證卡（影子驗證、非正式規則） ── */}
      {sg2 && (
        <div className="rounded-2xl p-4 md:p-5 border border-purple-500/40 bg-[#151221] shadow-lg space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-sm md:text-base font-black text-purple-200">🧪 影子閘門 v2 對照</span>
              <span className="text-[11px] font-black px-2 py-0.5 rounded-full bg-purple-500/25 border border-purple-400/40 text-purple-200">
                {sg2.badge || '影子驗證、非正式規則'}
              </span>
            </div>
            <span className="text-[11px] font-mono text-amber-300">
              {sg2.conflict_policy || '衝突時以正式方案 C 為準'} ｜ 更新：{sg2.updated_at || '--'}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs font-mono">
            {/* 1. 燈號與部位對照 */}
            <div className="p-3 rounded-xl bg-black/30 border border-white/10 space-y-1">
              <div className="text-gray-400 font-bold">現行方案 C vs 影子 v2 部位</div>
              <div className="text-sm font-black text-white">
                正式：<span className="text-rose-400">{sg2.formal_light || '--'}</span> ｜ 影子：<span className={
                  sg2.shadow_light === 'GREEN' ? 'text-emerald-400' : sg2.shadow_light === 'YELLOW' ? 'text-amber-300' : sg2.shadow_light === 'RED' ? 'text-rose-400' : 'text-gray-400'
                }>{sg2.shadow_label || sg2.shadow_light}</span>
              </div>
              <div className="text-gray-300">
                建議部位：<span className="font-bold text-purple-300">{sg2.final_pos_pct != null ? `${sg2.final_pos_pct}%` : '數據缺失'}</span>
                {sg2.volatility?.vol_high && <span className="text-amber-300">（21日波動 {sg2.volatility.vol_21d_pct}% &gt; 20% 縮半）</span>}
              </div>
              <div className="text-gray-400">
                趨勢(±1%緩衝)：{sg2.trend?.close ?? '--'} vs 60MA {sg2.trend?.ma60 ?? '--'} ({sg2.trend?.bias_pct != null ? `${sg2.trend.bias_pct}%` : '缺失'})
              </div>
            </div>

            {/* 2. 外資對沖指標 */}
            <div className="p-3 rounded-xl bg-black/30 border border-white/10 space-y-1">
              <div className="text-gray-400 font-bold">外資動態＋現貨避險檢核</div>
              <div className="text-gray-200">
                淨OI：{sg2.foreign?.oi_latest != null ? sg2.foreign.oi_latest.toLocaleString() : '缺失'} 口
                ｜ 5日：{sg2.foreign?.oi_5d_chg != null ? `${sg2.foreign.oi_5d_chg >= 0 ? '+' : ''}${sg2.foreign.oi_5d_chg.toLocaleString()}` : '缺失'}
                ｜ Z60：{sg2.foreign?.oi_z60 ?? '缺失'}
              </div>
              <div className="text-gray-200">
                現貨買賣超：{sg2.foreign?.spot_net_yi != null ? `${sg2.foreign.spot_net_yi >= 0 ? '+' : ''}${sg2.foreign.spot_net_yi} 億` : '數據缺失'}
              </div>
              <div className="text-cyan-300">{sg2.foreign?.note || '數據缺失（不補值）'}</div>
            </div>

            {/* 3. 美股防禦名單獨立兩日站穩 */}
            <div className="p-3 rounded-xl bg-black/30 border border-white/10 space-y-1.5">
              <div className="text-gray-400 font-bold">美股防禦名單獨立站穩季線2日（不受台指連坐）</div>
              <div className="flex flex-wrap gap-1.5">
                {(sg2.us_defense_2d || []).map((u) => (
                  <span
                    key={u.symbol}
                    className={`px-2 py-0.5 rounded border ${
                      u.status === 'PASS_2D'
                        ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                        : u.status === 'MISSING'
                        ? 'bg-gray-600/20 border-gray-500/40 text-gray-400'
                        : 'bg-amber-500/15 border-amber-500/40 text-amber-300'
                    }`}
                  >
                    {u.status === 'PASS_2D' ? '✅' : u.status === 'MISSING' ? '⚪' : '⏳'} {u.symbol} ({u.days_above_ma60 ?? '--'}d)
                  </span>
                ))}
              </div>
              <div className="text-[11px] text-gray-400">
                已追蹤 {sg2.summary_1m?.tracked_days ?? 1} 天｜正式鎖倉期間影子開倉 {sg2.summary_1m?.shadow_open_while_formal_locked ?? 0} 次
              </div>
            </div>
          </div>

          <div className="text-xs text-gray-300 bg-black/25 rounded-lg px-3 py-2 border border-white/5">
            <span className="font-bold text-purple-300">差異原因：</span>{sg2.diff_reason || '--'}
          </div>
        </div>
      )}

      {/* ==================== 第二層：核心持股警示（接近警戒線自動變色） ==================== */}
      <div className="rounded-2xl p-4 md:p-5 border border-white/10 bg-[#12161A] shadow-lg space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-black text-white">🛡️ 第二層：核心持股與停損距離警示（動態讀取帳本）</span>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-gray-400">帳本更新：{ledgerTs || '未同步'}</span>
            {ledgerTs && parseAgeHours(ledgerTs) > 48 && (
              <span className="text-xs font-bold px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">
                ⚠️ 實盤帳本截至 {ledgerTs.slice(0, 10)}（最後對帳日：00632R 平倉後尚無新成交）
              </span>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {/* 00406A 持股動態渲染 */}
          <div className={`p-3.5 rounded-xl border ${isEtf406Stale ? 'grayscale opacity-80' : ''} ${
            etf406Alert === 'red'
              ? 'bg-red-950/35 border-red-500/45'
              : etf406Alert === 'amber'
              ? 'bg-amber-950/30 border-amber-500/45'
              : etf406Alert === 'gray'
              ? 'bg-gray-900/40 border-gray-600/40'
              : 'bg-white/[0.03] border-white/10'
          }`}>
            <div className="flex items-center justify-between">
              <span className="text-sm font-black text-white">
                00406A（{etf406Lots !== null ? `${etf406Lots} 張` : '未同步'}）
              </span>
              <span className={`text-xs font-black px-2 py-0.5 rounded-full ${
                etf406Alert === 'sold' ? 'bg-slate-600/40 text-slate-200' : etf406Alert === 'red' ? 'bg-red-500/30 text-red-200' : etf406Alert === 'amber' ? 'bg-amber-500/30 text-amber-200' : etf406Alert === 'gray' ? 'bg-gray-600/30 text-gray-300' : 'bg-emerald-500/20 text-emerald-300'
              }`}>
                {etf406Alert === 'sold' ? '✅ 已清倉停損' : etf406Alert === 'red' ? `🔴 觸及 ${remP2}` : etf406Alert === 'amber' ? `🟡 低於 ${remP1}` : etf406Alert === 'gray' ? '⚪ 無報價/未同步' : '🟢 領息續抱'}
              </span>
            </div>
            {etf406Sold ? (
              <div className="mt-2 text-xs text-slate-300 font-mono space-y-1">
                <div>賣出價 <span className="font-bold text-white">${etf406Ledger?.sell_price ?? '6.26'}</span> ｜ 結算日期 <span className="text-cyan-300">{etf406Ledger?.sell_date ?? '2026-12-31'}</span></div>
                <div className="text-slate-400">{etf406Ledger?.note ?? '已全數清倉停損，收回現金'}</div>
              </div>
            ) : (() => {
              const costAvg406 = etf406Ledger?.cost_avg ?? null;
              const totalCost406 = etf406Ledger?.total_cost_twd ?? null;
              const shares406 = etf406Ledger?.shares ?? (etf406Lots != null ? etf406Lots * 1000 : 7000);
              const pnl406 = (etf406Price !== null && totalCost406 != null) ? (etf406Price * shares406 - totalCost406) : null;
              const ret406Pct = (pnl406 !== null && totalCost406 > 0) ? (pnl406 / totalCost406 * 100) : null;
              const sg2 = liveData?.shadow_gate_v2 || null;

  return (
                <div className="mt-2 text-sm text-gray-200 font-mono space-y-0.5">
                  <div>
                    現價 <span className="font-black text-white">{etf406Price !== null ? `$${etf406Price.toFixed(2)}` : '--'}</span> ｜ 均價 <span className="text-cyan-300">{costAvg406 != null ? `$${Number(costAvg406).toFixed(2)}` : '--'}</span> ｜ 成本 <span className="text-gray-300">{totalCost406 != null ? `NT$${Number(totalCost406).toLocaleString()}` : '--'}</span>
                  </div>
                  {pnl406 !== null && (
                    <div className="text-xs">
                      試算損益：<span className={pnl406 >= 0 ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>{pnl406 >= 0 ? '+' : ''}NT${Math.round(pnl406).toLocaleString()} ({ret406Pct >= 0 ? '+' : ''}{ret406Pct.toFixed(2)}%)</span>
                    </div>
                  )}
                </div>
              );
            })()}
            {!etf406Sold && (
              <div className="mt-1 text-xs text-gray-300 font-mono">
                {remP1 ?? '--'}(減碼警戒一) 距 <span className="text-amber-300">{distP1}%</span> ｜ {remP2 ?? '--'}(清倉停損二) 距 <span className="text-emerald-300">{distP2 !== '--' ? `${Number(distP2) >= 0 ? '+' : ''}${distP2}%` : '--'}</span>
              </div>
            )}
            <div className="mt-1 text-xs text-gray-400 font-mono">
              報價日：{etf406AsOf || '未更新'}{isEtf406Stale ? ' ⚠️ 非當日' : etf406AsOf ? `（台股${twSessionLabel}）` : ''}
            </div>
          </div>

          {/* SGOV 停泊狀態動態渲染 */}
          <div className={`p-3.5 rounded-xl border ${!sgovLedger ? 'bg-gray-900/40 border-gray-600/40' : 'bg-emerald-950/25 border-emerald-500/35'} ${isSgovStale ? 'grayscale opacity-80' : ''}`}>
            <div className="flex items-center justify-between">
              <span className="text-sm font-black text-white">
                SGOV 美元停泊（{sgovShares !== null ? `${sgovShares} 股` : '未同步'}）
              </span>
              <span className={`text-xs font-black px-2 py-0.5 rounded-full ${sgovLedger ? 'bg-emerald-500/20 text-emerald-300' : 'bg-gray-600/30 text-gray-300'}`}>
                {sgovLedger ? `${sgovLabel} ${sgovShares ?? '--'} 股` : '⚪ 帳本未同步'}
              </span>
            </div>
            <div className="mt-2 text-sm text-gray-200 font-mono">
              現價 <span className="font-black text-white">{sgovPrice !== null ? `$${sgovPrice.toFixed(2)}` : '--'}</span> ｜ 均價含費 <span className="text-cyan-300">{sgovCostAvg !== null ? `$${Number(sgovCostAvg).toFixed(2)}` : '--'}</span>{sgovFillPrice !== null ? `（成交 $${sgovFillPrice}）` : ''}
            </div>
            <div className="mt-1 text-xs text-gray-400 font-mono">
              成交日：{sgovFillDate || '--'} ｜ 美元現金：<span className="text-amber-300">{sgovUsdCash !== null ? `$${Number(sgovUsdCash).toLocaleString()}` : '--'}</span> ｜ 報價日：{sgovAsOf || '未更新'}{isSgovStale ? ' ⚠️ 過期' : sgovAsOf ? `（美股${usSessionLabel}）` : ''}
            </div>
          </div>

          {/* 共同專戶 VTI / DIA 持股動態渲染 */}
          <div className="p-3.5 rounded-xl border bg-blue-950/20 border-blue-500/35">
            <div className="flex items-center justify-between">
              <span className="text-sm font-black text-white">
                共同專戶 VTI / DIA（50% 持分）
              </span>
              <span className="text-xs font-black px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-300">
                🇺🇸 長抱底倉
              </span>
            </div>
            {(() => {
              const vtiP = findPrice('VTI');
              const diaP = findPrice('DIA');
              const vtiSh = jointLedger?.vti_total_shares ?? 15;
              const diaSh = jointLedger?.dia_total_shares ?? 5;
              const vtiCost = jointLedger?.vti_total_cost_usd ?? null;
              const diaCost = jointLedger?.dia_total_cost_usd ?? null;
              const totCost = jointLedger?.joint_total_cost_usd ?? null;
              const totVal = (vtiP !== null && diaP !== null) ? (vtiP * vtiSh + diaP * diaSh) : null;
              const totPnl = (totVal !== null && totCost !== null) ? (totVal - totCost) : null;
              const totRetPct = (totPnl !== null && totCost > 0) ? (totPnl / totCost * 100) : null;
              const sg2 = liveData?.shadow_gate_v2 || null;

  return (
                <>
                  <div className="mt-2 text-xs md:text-sm text-gray-200 font-mono space-y-1">
                    <div>
                      VTI {vtiSh}股（個人{vtiSh / 2}股）｜現價 <span className="font-black text-white">{vtiP !== null ? `$${vtiP.toFixed(2)}` : '--'}</span>｜均價 <span className="text-cyan-300">{jointLedger?.vti_cost_avg != null ? `$${Number(jointLedger.vti_cost_avg).toFixed(2)}` : '--'}</span>（成本 {vtiCost != null ? `$${Number(vtiCost).toLocaleString()}` : '--'}）
                    </div>
                    <div>
                      DIA {diaSh}股（個人{diaSh / 2}股）｜現價 <span className="font-black text-white">{diaP !== null ? `$${diaP.toFixed(2)}` : '--'}</span>｜均價 <span className="text-cyan-300">{jointLedger?.dia_cost_avg != null ? `$${Number(jointLedger.dia_cost_avg).toFixed(2)}` : '--'}</span>（成本 {diaCost != null ? `$${Number(diaCost).toLocaleString()}` : '--'}）
                    </div>
                  </div>
                  <div className="mt-1.5 text-xs text-gray-300 font-mono space-y-0.5">
                    <div>
                      合計成本 <span className="text-white font-bold">{totCost != null ? `$${Number(totCost).toLocaleString()}` : '--'}</span>（個人50% <span className="text-cyan-300">{jointLedger?.personal_50pct_cost_usd != null ? `$${Number(jointLedger.personal_50pct_cost_usd).toLocaleString()}` : '--'}</span>）｜ 共同現金：<span className="text-amber-300">{jointLedger?.joint_usd_cash != null ? `$${Number(jointLedger.joint_usd_cash).toFixed(2)}` : '--'}</span>
                    </div>
                    {totPnl !== null && (
                      <div>
                        共同試算損益：<span className={totPnl >= 0 ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>{totPnl >= 0 ? '+' : ''}${totPnl.toFixed(2)} ({totRetPct >= 0 ? '+' : ''}{totRetPct.toFixed(2)}%)</span>（個人50% {totPnl >= 0 ? '+' : ''}${(totPnl / 2).toFixed(2)}）
                      </div>
                    )}
                  </div>
                </>
              );
            })()}
          </div>
        </div>
      </div>

      {/* ==================== 第三層折疊開關（手機預設折疊、桌面預設展開） ==================== */}
      <button
        type="button"
        onClick={onToggleLayer3}
        className="w-full flex items-center justify-between px-4 py-3 rounded-2xl border border-white/15 bg-[#161C24] hover:bg-[#1C242E] text-sm font-black text-gray-100 transition-colors"
      >
        <span>
          📊 第三層：完整戰情明細（Gen 32 / Gen 35・影子對照・{screenMode === 'us' ? '2027 14 檔明細' : '2027 台股 4 檔明細'}）
        </span>
        <span className="flex items-center gap-1 text-cyan-300 text-xs">
          {layer3Expanded ? '收合細節' : '點開看細節'}
          {layer3Expanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
        </span>
      </button>
    </section>
  );
}
