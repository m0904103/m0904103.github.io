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
  const isBreakerLocked = !isDataMissing && (mr?.code === 'BEAR_LIQUIDITY_CRISIS' || orbMode.includes('熔斷') || foreignOi <= -30000);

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

  // 從 live stocks 或 trend_health 抓台積電 (2330)、00406A、SGOV 現價（無動態數據則回傳 null 顯示 --）
  const allList = [...(stocks?.tw || []), ...(stocks?.us || []), ...(liveData?.stocks || []), ...(th?.tickers || [])];
  const findPrice = (sym) => {
    const found = allList.find((s) => String(s?.symbol || '').replace('.TW', '') === sym);
    const p = Number(found?.price || found?.close || 0);
    return p > 0 ? p : null;
  };

  const tsmcPrice = findPrice('2330');
  const tsmcDist = tsmcPrice !== null ? tsmcPrice - 2000 : null;
  const tsmcDistPct = tsmcDist !== null ? ((tsmcDist / 2000) * 100).toFixed(2) : '--';
  const tsmcAlert = tsmcPrice === null ? 'gray' : tsmcPrice <= 2000 ? 'red' : tsmcDist / 2000 <= 0.03 ? 'amber' : 'emerald';

  const etf406Price = findPrice('00406A');
  const dist647 = etf406Price !== null ? ((etf406Price - 6.47) / 6.47 * 100).toFixed(1) : '--';
  const dist580 = etf406Price !== null ? ((etf406Price - 5.80) / 5.80 * 100).toFixed(1) : '--';
  const etf406Alert = etf406Price === null ? 'gray' : etf406Price <= 5.80 ? 'red' : etf406Price <= 6.47 ? 'amber' : 'emerald';

  const sgovPrice = findPrice('SGOV');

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
        {/* 卡片 1：熔斷狀態 */}
        <div className={`rounded-2xl p-4 border shadow-lg transition-all ${
          isMainStale ? 'grayscale opacity-80' : ''
        } ${
          isDataMissing
            ? 'bg-gray-900/60 border-gray-500/40'
            : isBreakerLocked
            ? 'bg-red-950/40 border-red-500/40'
            : 'bg-emerald-950/40 border-emerald-500/40'
        }`}>
          <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
            <span>熔斷狀態</span>
            {isDataMissing ? <AlertTriangle size={18} className="text-gray-400" /> : isBreakerLocked ? <ShieldAlert size={18} className="text-red-400" /> : <ShieldCheck size={18} className="text-emerald-400" />}
          </div>
          <div className={`mt-2 text-xl md:text-2xl font-black tracking-tight ${
            isDataMissing ? 'text-gray-300' : isBreakerLocked ? 'text-red-400' : 'text-emerald-400'
          }`}>
            {isDataMissing ? '⚪ 無法判定' : isBreakerLocked ? '🔴 鎖定禁買' : '🟢 已解除'}
          </div>
          <div className="mt-1.5 text-sm text-gray-300 font-mono">
            {isDataMissing ? '數據缺失（不自動鎖定或解除）' : `外資期貨 ${foreignOi.toLocaleString()} 口`}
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

        {/* 卡片 3：崩盤預警燈 */}
        <div className={`rounded-2xl p-4 border shadow-lg ${
          isClStale ? 'grayscale opacity-75' : ''
        } ${
          cl?.light === 'red'
            ? 'bg-red-950/40 border-red-500/40'
            : cl?.light === 'yellow'
            ? 'bg-amber-950/35 border-amber-500/40'
            : 'bg-emerald-950/35 border-emerald-500/40'
        }`}>
          <div className="flex items-center justify-between text-xs md:text-sm font-bold text-gray-300">
            <span>崩盤預警燈</span>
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
            {cl ? `成立 ${cl.active_conditions_count}/3 條件` : '載入中...'}
            {isClStale && clTs && ' ⚠️ 過期'}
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
            {th ? `${th.weighted_health_pct}%` : '--'}
          </div>
          <div className="mt-1.5 text-sm text-gray-300 truncate">
            {th ? `${th.above_ma60_count}/16 站季線 · ${th.verdict}` : '載入中...'}
            {isThStale && thTs && ' ⚠️ 過期'}
          </div>
        </div>
      </div>

      {/* ==================== 第二層：核心持股警示（接近警戒線自動變色） ==================== */}
      <div className="rounded-2xl p-4 md:p-5 border border-white/10 bg-[#12161A] shadow-lg space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-black text-white">🛡️ 第二層：核心持股與停損距離警示</span>
          <span className="text-xs text-gray-400">報價日：{quoteAsOf || '同步中'}</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {/* 台積電 3 股 @ 2,020 */}
          <div className={`p-3.5 rounded-xl border ${
            tsmcAlert === 'red'
              ? 'bg-red-950/35 border-red-500/45'
              : tsmcAlert === 'amber'
              ? 'bg-amber-950/30 border-amber-500/45'
              : tsmcAlert === 'gray'
              ? 'bg-gray-900/40 border-gray-600/40'
              : 'bg-white/[0.03] border-white/10'
          }`}>
            <div className="flex items-center justify-between">
              <span className="text-sm font-black text-white">2330 台積電（3 股）</span>
              <span className={`text-xs font-black px-2 py-0.5 rounded-full ${
                tsmcAlert === 'red' ? 'bg-red-500/30 text-red-200' : tsmcAlert === 'amber' ? 'bg-amber-500/30 text-amber-200' : tsmcAlert === 'gray' ? 'bg-gray-600/30 text-gray-300' : 'bg-emerald-500/20 text-emerald-300'
              }`}>
                {tsmcAlert === 'red' ? '🔴 跌破停損' : tsmcAlert === 'amber' ? '🟡 逼近 2,000' : tsmcAlert === 'gray' ? '⚪ 無報價' : '🟢 安全距離'}
              </span>
            </div>
            <div className="mt-2 text-sm text-gray-200 font-mono">
              現價 <span className="font-black text-white">{tsmcPrice !== null ? `$${tsmcPrice}` : '--'}</span> ｜ 距 2,000 防線：<span className={tsmcDist === null ? 'text-gray-400' : tsmcDist >= 0 ? 'text-amber-300 font-bold' : 'text-red-400 font-bold'}>{tsmcDist !== null ? `${tsmcDist >= 0 ? '+' : ''}${tsmcDist.toFixed(0)} (${tsmcDistPct}%)` : '--'}</span>
            </div>
          </div>

          {/* 00406A 7 張 */}
          <div className={`p-3.5 rounded-xl border ${
            etf406Alert === 'red'
              ? 'bg-red-950/35 border-red-500/45'
              : etf406Alert === 'amber'
              ? 'bg-amber-950/30 border-amber-500/45'
              : etf406Alert === 'gray'
              ? 'bg-gray-900/40 border-gray-600/40'
              : 'bg-white/[0.03] border-white/10'
          }`}>
            <div className="flex items-center justify-between">
              <span className="text-sm font-black text-white">00406A（7 張）</span>
              <span className={`text-xs font-black px-2 py-0.5 rounded-full ${
                etf406Alert === 'red' ? 'bg-red-500/30 text-red-200' : etf406Alert === 'amber' ? 'bg-amber-500/30 text-amber-200' : etf406Alert === 'gray' ? 'bg-gray-600/30 text-gray-300' : 'bg-emerald-500/20 text-emerald-300'
              }`}>
                {etf406Alert === 'red' ? '🔴 觸及 5.80' : etf406Alert === 'amber' ? '🟡 低於 6.47' : etf406Alert === 'gray' ? '⚪ 無報價' : '🟢 領息續抱'}
              </span>
            </div>
            <div className="mt-2 text-sm text-gray-200 font-mono">
              現價 <span className="font-black text-white">{etf406Price !== null ? `$${etf406Price.toFixed(2)}` : '--'}</span> ｜ 距 6.47：<span className="text-amber-300">{dist647}%</span> ｜ 距 5.80：<span className="text-emerald-300">{dist580 !== '--' ? `+${dist580}%` : '--'}</span>
            </div>
          </div>

          {/* SGOV 停泊狀態 */}
          <div className="p-3.5 rounded-xl border bg-blue-950/25 border-blue-500/30">
            <div className="flex items-center justify-between">
              <span className="text-sm font-black text-white">SGOV 美元停泊</span>
              <span className="text-xs font-black px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300">
                ⏳ 待週一 23:00 後補單
              </span>
            </div>
            <div className="mt-2 text-sm text-gray-200 font-mono">
              現價 <span className="font-black text-white">{sgovPrice !== null ? `$${sgovPrice.toFixed(2)}` : '--'}</span> ｜ 現金 ~$27,100（目標 240 股）
            </div>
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
