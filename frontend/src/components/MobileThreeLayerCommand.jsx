import React, { useEffect, useState } from 'react';
import { ShieldAlert, ShieldCheck, Wallet, AlertTriangle, Activity, ChevronDown, ChevronUp, Clock } from 'lucide-react';

function parseAgeHours(tsStr) {
  if (!tsStr) return 999;
  const normalized = String(tsStr).replace(' +08:00', '').replace(' ', 'T');
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return 999;
  return (Date.now() - d.getTime()) / 3600000;
}

export default function MobileThreeLayerCommand({
  stocks,
  indices,
  taifexOi,
  layer3Expanded,
  onToggleLayer3,
}) {
  const [liveData, setLiveData] = useState(null);
  const [crashLight, setCrashLight] = useState(null);
  const [trendHealth, setTrendHealth] = useState(null);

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

  // 單一真相渲染：全部持倉股數、現金、成本與警戒價均動態讀自 live_portfolio.json -> ledger_positions（絕不寫死在前端）
  const allList = [...(stocks?.tw || []), ...(stocks?.us || []), ...(liveData?.stocks || []), ...(th?.tickers || [])];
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
  const etf406Alert = (etf406Price === null || !remP1 || !remP2)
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

  return (
    <section aria-label="戰情室三層決策總覽" className="space-y-4">
      {/* ==================== 第一層：首屏四卡片（2x2 網格，手機 3 秒看完） ==================== */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-1">
        <div className="text-sm font-black text-white tracking-wide">
          ⚡ 第一層：3 秒核心決策總覽
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className={`flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border ${
            isQuoteNotToday
              ? 'bg-amber-950/60 border-amber-500/50 text-amber-300 font-bold'
              : 'bg-emerald-950/40 border-emerald-500/30 text-emerald-300'
          }`}>
            <Clock size={12} />
            <span>報價日：{quoteAsOf || '讀取中...'}</span>
            {isQuoteNotToday && (
              <span>⚠️ 報價為 {formatQuoteDateZh(quoteAsOf)}收盤</span>
            )}
          </div>
          <div className="flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border bg-white/5 border-white/10 text-gray-400">
            <span>腳本執行：{scriptRunAt || '讀取中...'}</span>
          </div>
        </div>
      </div>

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
          <div className="mt-1.5 text-sm text-gray-300 font-mono">
            {isDataMissing
              ? '數據缺失（不自動鎖定或解除）'
              : `外資期貨 ${foreignOi.toLocaleString()} 口（截至 ${liveData?.taifex_oi_as_of || stocks?.taifex_oi_as_of || quoteAsOf || '--'}）`}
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
            {th ? `風險袖(不含SGOV) · 含SGOV ${th.weighted_health_pct}% · ${th.above_ma60_count}/16` : '載入中...'}
            {isThStale && thTs && ' ⚠️ 過期'}
          </div>
        </div>
      </div>

      {/* ==================== 第二層：核心持股警示（接近警戒線自動變色） ==================== */}
      <div className="rounded-2xl p-4 md:p-5 border border-white/10 bg-[#12161A] shadow-lg space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-black text-white">🛡️ 第二層：核心持股與停損距離警示（動態讀取帳本）</span>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-gray-400">帳本更新：{ledgerTs || '未同步'}</span>
            {ledgerTs && parseAgeHours(ledgerTs) > 48 && (
              <span className="text-xs font-bold px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">
                ⚠️ 帳本截至 {ledgerTs.slice(0, 10)}，之後持股異動未反映
              </span>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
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
                etf406Alert === 'red' ? 'bg-red-500/30 text-red-200' : etf406Alert === 'amber' ? 'bg-amber-500/30 text-amber-200' : etf406Alert === 'gray' ? 'bg-gray-600/30 text-gray-300' : 'bg-emerald-500/20 text-emerald-300'
              }`}>
                {etf406Alert === 'red' ? `🔴 觸及 ${remP2}` : etf406Alert === 'amber' ? `🟡 低於 ${remP1}` : etf406Alert === 'gray' ? '⚪ 無報價/未同步' : '🟢 領息續抱'}
              </span>
            </div>
            <div className="mt-2 text-sm text-gray-200 font-mono">
              現價 <span className="font-black text-white">{etf406Price !== null ? `$${etf406Price.toFixed(2)}` : '--'}</span> ｜ <span className="text-gray-400 font-sans">成本未知（遺留持股）</span> ｜ 距 {remP1 ?? '--'}：<span className="text-amber-300">{distP1}%</span> ｜ 距 {remP2 ?? '--'}：<span className="text-emerald-300">{distP2 !== '--' ? `${Number(distP2) >= 0 ? '+' : ''}${distP2}%` : '--'}</span>
            </div>
            <div className="mt-1 text-xs text-gray-400 font-mono">
              報價日：{etf406AsOf || '未更新'}{isEtf406Stale ? ' ⚠️ 非當日收盤' : etf406AsOf ? '（當日收盤）' : ''}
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
              成交日：{sgovFillDate || '--'} ｜ 美元現金：<span className="text-amber-300">{sgovUsdCash !== null ? `$${Number(sgovUsdCash).toLocaleString()}` : '--'}</span> ｜ 報價日：{sgovAsOf || '未更新'}{isSgovStale ? ' ⚠️ 過期' : sgovAsOf ? '（美股前收）' : ''}
            </div>
            {jointLedger?.note && (
              <div className="mt-1 text-[11px] text-gray-400">
                共同專戶備註：{jointLedger.note}
              </div>
            )}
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
          📊 第三層：完整戰情明細（Gen 32 / Gen 35・影子對照・2027 16 檔明細）
        </span>
        <span className="flex items-center gap-1 text-cyan-300 text-xs">
          {layer3Expanded ? '收合細節' : '點開看細節'}
          {layer3Expanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
        </span>
      </button>
    </section>
  );
}
