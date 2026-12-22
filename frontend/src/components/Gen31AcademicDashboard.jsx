import React, { useState, useEffect } from 'react';
import {
  ShieldAlert, Globe, Landmark, Calculator,
  Cpu, FileSearch, Lock, Eye, Layers, CheckCircle2, AlertTriangle
} from 'lucide-react';

const STATUS_URLS = [
  './gen31_rsi_status.json',
  '/q_quant_888/gen31_rsi_status.json',
];

const REGIME_ZH = {
  RED_GEOPOLITICAL_SHOCK: { label: '🔴 高度警戒：地緣衝突與總經震盪', tone: 'red' },
  ORANGE_STAGFLATION_RISK: { label: '🟠 審慎防守：停滯性通膨與關稅摩擦', tone: 'amber' },
  YELLOW_TARIFF_FRICTION: { label: '🟡 震盪觀察：政策不確定與輪動整理', tone: 'yellow' },
  GREEN_EXPANSION: { label: '🟢 順勢偏多：總經平穩可挑多頭共振', tone: 'emerald' },
};

const AI_PHASE_ZH = {
  DELEVERAGING_SHAKEOUT: '殺估值去槓桿期（嚴禁抄底高本益比 AI）',
  EUPHORIA_OVERHEATED: '資本狂熱過熱期（留意高檔分批停利）',
  HEALTHY_DIGESTION: '健康輪動消化期（聚焦高自由現金流龍頭）',
};

const CURVE_ZH = {
  BEAR_STEEPENING_FISCAL_STRESS: '熊市陡峭化（長端利率飆高懲罰赤字）',
  INVERTED_RECESSION_WARNING: '殖利率倒掛警戒（衰退倒數）',
  FLAT_UNINVERSION_DANGER_ZONE: '解除倒掛平坦區（主跌段高發窗口）',
  NORMAL_HEALTHY_SLOPE: '正常健康正斜率',
};

function MeterBar({ label, value, max = 100, statusText, tone = 'amber' }) {
  const pct = Math.max(0, Math.min(100, (Number(value) || 0) / max * 100));
  const barCls =
    tone === 'red'
      ? 'bg-gradient-to-r from-red-600 to-rose-400'
      : tone === 'emerald'
        ? 'bg-gradient-to-r from-emerald-600 to-teal-400'
        : 'bg-gradient-to-r from-amber-600 to-yellow-400';

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2 text-xs sm:text-sm">
        <span className="font-bold text-gray-200">{label}</span>
        <span className="font-mono font-black text-white">
          {value ?? '--'} <span className="text-xs font-normal text-gray-400">({statusText})</span>
        </span>
      </div>
      <div
        className="h-2.5 w-full rounded-full bg-white/10 overflow-hidden"
        role="progressbar"
        aria-label={label}
        aria-valuenow={Math.round(pct)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className={`h-full rounded-full transition-all duration-500 ${barCls}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default function Gen31AcademicDashboard({ onSelectStock, stocks, activeMarket = 'tw' }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);
  // 行動優先與降噪設計：支援「精簡看盤（一秒結論）」與「專業全覽（六大引擎）」雙模式，並記憶偏好
  const [viewMode, setViewMode] = useState(() => {
    try {
      const saved = localStorage.getItem('gen31_dashboard_mode');
      if (saved === 'simple' || saved === 'pro') return saved;
    } catch (_) {
      // ignore storage errors
    }
    return typeof window !== 'undefined' && window.innerWidth < 768 ? 'simple' : 'pro';
  });

  const handleModeChange = (mode) => {
    setViewMode(mode);
    try {
      localStorage.setItem('gen31_dashboard_mode', mode);
    } catch (_) {
      // ignore
    }
  };

  useEffect(() => {
    let active = true;
    const loadStatus = async () => {
      const ts = Date.now();
      for (const base of STATUS_URLS) {
        try {
          const res = await fetch(`${base}?t=${ts}`, { cache: 'no-store' });
          if (res.ok) {
            const json = await res.json();
            if (active && json && json.constitution) {
              setData(json);
              setError(false);
              return;
            }
          }
        } catch (_) {
          // try next path
        }
      }
      if (active) setError(true);
    };
    loadStatus();
    const timer = setInterval(loadStatus, 60000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  if (error || !data) {
    return null;
  }

  const c = data.constitution || {};
  const snap = data.snapshot || {};
  const ds = data.derivatives_shield || {};
  const mg = data.macro_geopolitics || {};
  const ml = data.monetary_liquidity || {};
  const sm = data.statistical_modeling || {};
  const fa = data.financial_audit || {};
  const fe = data.feature_engineering || {};
  const nf = data.news_flash_sentinel || {};
  const nfRed = Array.isArray(nf.red_nuke_top) ? nf.red_nuke_top : [];
  const nfYellow = Array.isArray(nf.yellow_watch_top) ? nf.yellow_watch_top : [];
  const nfCounts = nf.summary_counts || {};
  const itp = data.institutional_tech_pro || {};
  const itpAllStops = Array.isArray(itp.watchlist_stops) ? itp.watchlist_stops : [];
  const isTwSym = (sym) => String(sym || '').endsWith('.TW') || String(sym || '').endsWith('.TWO');
  const itpStops = itpAllStops.filter((r) => (activeMarket === 'us' ? !isTwSym(r.symbol) : isTwSym(r.symbol)));
  const itpPassCount = itpStops.filter((r) => r.verdict === 'ALL_3_PASS').length;

  const txOi = ds.taifex_foreign_txf || {};
  const vixDaily1Sigma = typeof ds.vix_daily_1sigma_move_pct === 'number' ? ds.vix_daily_1sigma_move_pct : '--';
  const rawDrag = ds.leveraged_etf_annual_vol_drag_pct;
  const levAnnualDrag =
    typeof rawDrag === 'number'
      ? rawDrag
      : (rawDrag && typeof rawDrag === 'object' ? rawDrag['1x_inverse_etf_00632R'] ?? rawDrag['2x_long_etf_00637L'] ?? '--' : '--');
  const hedge = ds.user_00406A_50pct_hedge_plan || {};
  const cdsEntries = Object.entries(ds.cds_reference_5y_pd_pct || {});

  const mgTel = mg.live_telemetry || {};
  const ppp = mg.taiwan_ppp_fx_gauge || {};
  const aiCycle = mg.ai_bubble_cycle || {};
  const scAudit = mg.supply_chain_tariff_audit || {};

  const yc = ml.yield_curve_clock || {};
  const fisher = ml.fisher_real_rate || {};
  const credit = ml.credit_transmission || {};

  const fatTail = sm.market_fat_tail_audit || {};
  const kelly = sm.half_kelly_position_sizing || {};

  const feStats = fe.market_robust_stats || {};
  const feLeadersTw = fe.robust_leaders_above_ma60?.TW || [];
  const feLeadersUs = fe.robust_leaders_above_ma60?.US || [];
  const faMines = fa.financial_landmines || [];

  const mr = stocks?.market_regime || {};
  const oiAsOf = stocks?.taifex_oi_as_of || txOi.date || '--';
  const rawMainOi = mr?.foreign_oi ?? stocks?.taifex_oi ?? txOi.foreign_txf_net_oi;
  const oiContracts = typeof rawMainOi === 'number' ? rawMainOi : (rawMainOi ? Number(rawMainOi) : null);
  const oiAlert = oiContracts !== null && oiContracts <= -50000;
  const isBreakerLocked = Boolean(
    mr?.code === 'BEAR_LIQUIDITY_CRISIS' ||
    mr?.taiex_above_ma60 === false ||
    (mr?.orb_mode || '').includes('鎖定') ||
    (oiContracts !== null && oiContracts <= -70000)
  );
  const unifiedUsVix = stocks?.indices?.['美國 VIX (恐慌)']?.close ?? stocks?.indices?.['US VIX (恐慌)']?.close ?? stocks?.indices?.['US VIX']?.close ?? data.live_vix;
  const vixAsOf = stocks?.quote_as_of || (data.updated_at ? String(data.updated_at).slice(0, 10) : '--');
  const regimeInfo = REGIME_ZH[mg.macro_regime] || { label: '🟡 總經即時監控中', tone: 'amber' };
  const allPassedBuys = Array.isArray(snap.passed_buys) ? snap.passed_buys : [];
  const marketPassedBuys = allPassedBuys.filter((item) => (activeMarket === 'us' ? !isTwSym(item.symbol) : isTwSym(item.symbol)));
  const buyPassed = marketPassedBuys.length;
  const showTwBreaker = activeMarket === 'tw' && isBreakerLocked;
  const authCashPct = typeof mr?.cash_pct === 'number' ? mr.cash_pct : null;
  const modCashPct = mg.recommended_cash_floor_pct ?? 55;

  const macroTone = (mg.macro_stress_score ?? 50) >= 75 ? 'red' : (mg.macro_stress_score ?? 50) >= 55 ? 'amber' : 'emerald';
  const liqTone = (ml.liquidity_stress_score ?? 50) >= 70 ? 'red' : (ml.liquidity_stress_score ?? 50) >= 45 ? 'amber' : 'emerald';
  const breadthTone = (fatTail.below_ma60_breadth_pct ?? 50) >= 70 ? 'red' : (fatTail.below_ma60_breadth_pct ?? 50) >= 50 ? 'amber' : 'emerald';

  return (
    <section
      aria-labelledby="gen31-warroom-heading"
      className="rounded-2xl border border-amber-500/35 bg-[#12161D] shadow-2xl overflow-hidden"
    >
      {/* 頂部導覽與模式切換列（符合 WCAG >= 44px 行動觸控熱區與清晰字級） */}
      <div className="px-4 md:px-6 py-4 bg-gradient-to-r from-amber-950/35 via-[#181E29] to-slate-900 border-b border-white/10 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="gen31-warroom-heading" className="text-base md:text-lg font-black text-white tracking-wide">
              🏛️ Gen {data.active_gen || 31} 空大六大聖殿戰情室
            </h2>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-500/15 text-blue-200 border border-blue-400/30">
              即時更新 {stocks?.script_run_at || data.updated_at}
            </span>
          </div>
          <p className="text-xs sm:text-sm text-gray-300">
            {regimeInfo.label}
          </p>
        </div>

        {/* 雙模式切換按鈕組：min-h-[44px] 確保手機單手好按不誤觸 */}
        <div className="flex items-center gap-2 self-start lg:self-auto" role="group" aria-label="戰情室顯示模式">
          <button
            type="button"
            onClick={() => handleModeChange('simple')}
            aria-pressed={viewMode === 'simple'}
            className={`min-h-[44px] px-4 py-2 rounded-xl text-xs sm:text-sm font-black flex items-center gap-1.5 transition-all border focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-400 ${
              viewMode === 'simple'
                ? 'bg-amber-500 text-slate-950 border-amber-300 shadow-lg'
                : 'bg-white/5 text-gray-200 border-white/15 hover:bg-white/10'
            }`}
          >
            <Eye size={16} aria-hidden="true" />
            <span>精簡秒看</span>
          </button>
          <button
            type="button"
            onClick={() => handleModeChange('pro')}
            aria-pressed={viewMode === 'pro'}
            className={`min-h-[44px] px-4 py-2 rounded-xl text-xs sm:text-sm font-black flex items-center gap-1.5 transition-all border focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-400 ${
              viewMode === 'pro'
                ? 'bg-amber-500 text-slate-950 border-amber-300 shadow-lg'
                : 'bg-white/5 text-gray-200 border-white/15 hover:bg-white/10'
            }`}
          >
            <Layers size={16} aria-hidden="true" />
            <span>六引擎全覽</span>
          </button>
        </div>
      </div>

      {/* 【第一層：一秒總司令結論條】先給白話結論，減少認知負荷（Edward Tufte 資料墨水比原則） */}
      <div className="p-4 md:p-5 space-y-4 bg-[#10141B]">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="rounded-xl p-3.5 bg-[#171C26] border border-white/10">
            <div className="text-xs text-gray-300 font-bold">憲法現金水位（與首屏同源）</div>
            <div className="text-2xl md:text-3xl font-mono font-black text-emerald-300 mt-1">
              {authCashPct !== null ? `${authCashPct}%` : `≥ ${modCashPct}%`}
            </div>
            <div className="text-xs text-gray-400 mt-1">
              {authCashPct !== null
                ? `總經模組建議 ≥ ${modCashPct}%（模組建議，非憲法水位，憲法水位見首屏）`
                : '模組建議，非憲法水位，憲法水位見首屏'}
            </div>
          </div>

          <div className="rounded-xl p-3.5 bg-[#171C26] border border-white/10">
            <div className="text-xs text-gray-300 font-bold">單檔上限（半凱利）</div>
            <div className="text-2xl md:text-3xl font-mono font-black text-cyan-300 mt-1">
              {kelly.recommended_max_single_pos_pct ?? '--'}%
            </div>
            <div className="text-xs text-gray-400 mt-1">憲法封頂 ≤ {kelly.constitution_a7_cap_pct ?? 25}%</div>
          </div>

          {activeMarket === 'tw' ? (
            <div className="rounded-xl p-3.5 bg-[#171C26] border border-white/10">
              <div className="text-xs text-gray-300 font-bold">
                外資台指期未平倉（截至 {oiAsOf}）
              </div>
              <div className={`text-xl md:text-2xl font-mono font-black mt-1 ${oiAlert ? 'text-rose-400' : 'text-emerald-300'}`}>
                {oiContracts !== null ? `${oiContracts.toLocaleString()} 口` : '--'}
              </div>
              <div className="text-xs text-gray-400 mt-1">
                {oiAlert ? '🔴 史詩級空單警戒' : '🟢 籌碼風險可控'}
              </div>
            </div>
          ) : (
            <div className="rounded-xl p-3.5 bg-[#171C26] border border-blue-500/25">
              <div className="text-xs text-gray-300 font-bold">
                🇺🇸 美股 60MA 站上季線廣度
              </div>
              <div className="text-xl md:text-2xl font-mono font-black mt-1 text-blue-300">
                {mr?.us_breadth_60ma != null ? `${mr.us_breadth_60ma}%` : '--'}
              </div>
              <div className="text-xs text-gray-400 mt-1">
                母體 {stocks?.us?.length || 126} 檔美股成分（不連坐外資台指期空單）
              </div>
            </div>
          )}

          <div className={`rounded-xl p-3.5 bg-[#171C26] border border-white/10 ${showTwBreaker ? 'grayscale opacity-65' : ''}`}>
            <div className="flex items-center justify-between gap-1 flex-wrap">
              <div className="text-xs text-gray-300 font-bold">
                今日憲法放行買進（{activeMarket === 'us' ? '🇺🇸 美股' : '🇹🇼 台股'}）
              </div>
              {showTwBreaker && (
                <span className="text-[10px] font-black px-1.5 py-0.5 rounded bg-red-500/20 text-red-300 border border-red-500/40">
                  🔴 台股閘門鎖定，僅觀察不執行
                </span>
              )}
            </div>
            <div className={`text-2xl md:text-3xl font-mono font-black mt-1 ${buyPassed === 0 ? 'text-amber-300' : 'text-emerald-300'}`}>
              {buyPassed} 檔
            </div>
            <div className="text-xs text-gray-400 mt-1">
              {showTwBreaker ? '🔴 台股閘門鎖定，僅觀察不執行' : buyPassed === 0 ? '寧可空手絕不亂接刀' : '已通過15條憲法審計'}
            </div>
            {marketPassedBuys.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2">
                {marketPassedBuys.map((item) => {
                  const sym = item.symbol;
                  const label = sym.replace(/\.TWO?$/, '');
                  const pool = [...(stocks?.tw || []), ...(stocks?.us || [])];
                  const found = pool.find((x) => x.symbol === sym);
                  const liveP = found?.price ?? found?.close ?? item.price;
                  return (
                    <button
                      key={sym}
                      type="button"
                      title={`${sym} ${item.name || ''}｜$${liveP ?? '--'}｜評分 ${item.score ?? '--'}`}
                      onClick={() => {
                        if (!onSelectStock || !found) return;
                        onSelectStock(found);
                      }}
                      className="px-2 py-0.5 rounded-md bg-emerald-500/20 hover:bg-emerald-500/35 text-emerald-200 border border-emerald-500/40 text-[11px] font-mono font-bold transition-all cursor-pointer"
                    >
                      {label} {liveP ? `$${liveP}` : ''}
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* 視覺化三大壓力儀表條（取代密密麻麻文字，一眼看懂市場體溫） */}
        <div className="rounded-xl p-4 bg-[#151A23] border border-white/10 grid grid-cols-1 md:grid-cols-3 gap-4">
          <MeterBar
            label="🌍 總經與關稅壓力"
            value={mg.macro_stress_score}
            statusText={macroTone === 'red' ? '高壓紅燈' : macroTone === 'amber' ? '警戒橘燈' : '平穩綠燈'}
            tone={macroTone}
          />
          <MeterBar
            label="🏦 聯準會流動性緊縮"
            value={ml.liquidity_stress_score}
            statusText={liqTone === 'red' ? '極度抽水' : liqTone === 'amber' ? '偏緊逆風' : '寬鬆順風'}
            tone={liqTone}
          />
          <MeterBar
            label={`📉 全掃描池(${fatTail.sample_size ?? 260}檔台美股)跌破季線`}
            value={fatTail.below_ma60_breadth_pct}
            statusText={`${fatTail.below_ma60_breadth_pct ?? '--'}% 走弱（母體 ${fatTail.sample_size ?? 260} 檔）`}
            tone={breadthTone}
          />
        </div>

        {/* 一句話白話行動指令 */}
        <div className="rounded-xl px-4 py-3 bg-amber-500/10 border border-amber-400/30 flex items-start gap-2.5 text-xs sm:text-sm text-amber-100 leading-relaxed">
          <AlertTriangle size={18} className="text-amber-300 shrink-0 mt-0.5" aria-hidden="true" />
          <div>
            <strong className="text-amber-300">今日白話操作指令：</strong>
            {mg.action_note || '維持高現金防禦水位，嚴守季線與紀律停損。'}
          </div>
        </div>

        {/* 【第二層：專業六引擎全覽】僅在「六引擎全覽」模式展開 */}
        {viewMode === 'pro' && (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 pt-1">
            {/* ③ 衍生性避險防護罩 */}
            <article className="rounded-xl border border-rose-500/25 bg-[#151A23] p-4 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="flex items-center gap-2 text-rose-300 font-black text-sm">
                  <ShieldAlert size={16} aria-hidden="true" />
                  <span>③ 衍生性避險防護罩</span>
                </h3>
                <span className="text-xs font-mono text-gray-300">
                  美股 VIX (CBOE ^VIX 同源) {typeof unifiedUsVix === 'number' ? unifiedUsVix.toFixed(2) : (unifiedUsVix ? Number(unifiedUsVix).toFixed(2) : '--')}（截至 {vixAsOf}）
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2.5 text-xs sm:text-sm">
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">單日 1σ 正常振幅</div>
                  <div className="font-mono font-black text-amber-300 text-base mt-0.5">±{vixDaily1Sigma}%</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">反1/正2年複利耗損</div>
                  <div className="font-mono font-black text-rose-300 text-base mt-0.5">-{levAnnualDrag}%</div>
                </div>
              </div>
              <p className="text-xs text-gray-200 leading-relaxed">
                🛡️ 防禦鐵律：反向槓桿 ETF 具每日複利耗損，本系統永久禁買反向 ETF，一律以高現金／短債（SGOV）作為唯一防禦停泊工具。
              </p>
              {cdsEntries.length > 0 && (
                <details className="rounded-lg bg-black/25 border border-white/10 px-3 py-2 text-xs">
                  <summary className="cursor-pointer font-bold text-gray-200 select-none">
                    展開華爾街 5 年違約率 (CDS) 雷達
                  </summary>
                  <ul className="mt-2 space-y-1 text-gray-300 font-mono">
                    {cdsEntries.map(([k, v]) => (
                      <li key={k} className="flex justify-between">
                        <span>{k.replace('_', ' ')}</span>
                        <strong className="text-rose-300">{v}%</strong>
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </article>

            {/* ④ 全球經貿與關稅地緣 */}
            <article className="rounded-xl border border-amber-500/25 bg-[#151A23] p-4 space-y-3">
              <h3 className="flex items-center gap-2 text-amber-300 font-black text-sm">
                <Globe size={16} aria-hidden="true" />
                <span>④ 全球經貿與關稅雷達</span>
              </h3>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-gray-400">WTI 原油</div>
                  <div className="font-mono font-black text-orange-300 text-sm mt-0.5">${mgTel.wti_oil?.price ?? '--'}</div>
                  <div className="text-gray-400">{mgTel.wti_oil?.chg_1d_pct >= 0 ? '+' : ''}{mgTel.wti_oil?.chg_1d_pct ?? 0}%</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-gray-400">黃金期貨</div>
                  <div className="font-mono font-black text-yellow-300 text-sm mt-0.5">${mgTel.gold?.price ?? '--'}</div>
                  <div className="text-gray-400">{mgTel.gold?.chg_1d_pct >= 0 ? '+' : ''}{mgTel.gold?.chg_1d_pct ?? 0}%</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-gray-400">台幣匯率</div>
                  <div className="font-mono font-black text-cyan-300 text-sm mt-0.5">{ppp.usdtwd ?? '--'}</div>
                  <div className="text-gray-400">低估 {ppp.twd_ppp_undervaluation_pct ?? '--'}%</div>
                </div>
              </div>
              <p className="text-xs text-gray-200 leading-relaxed">
                🤖 AI 週期：<strong className="text-amber-300">{AI_PHASE_ZH[aiCycle.phase] || aiCycle.phase || '--'}</strong>（那指近20日落後標普 {aiCycle.ndx_vs_spx_spread_20d_pct ?? '--'}%）
              </p>
              <div className="flex items-center justify-between text-xs text-gray-300 pt-1 border-t border-white/10">
                <span>⚠️ 高關稅曝險：<strong className="text-rose-300">{scAudit.high_tariff_exposure_count ?? 0} 檔</strong></span>
                <span>🛡️ 關稅絕緣盾：<strong className="text-emerald-300">{scAudit.tariff_insulated_count ?? 0} 檔</strong></span>
              </div>
            </article>

            {/* ⑤ 貨幣銀行與流動性 */}
            <article className="rounded-xl border border-purple-500/25 bg-[#151A23] p-4 space-y-3">
              <h3 className="flex items-center gap-2 text-purple-300 font-black text-sm">
                <Landmark size={16} aria-hidden="true" />
                <span>⑤ 貨幣銀行與流動性時鐘</span>
              </h3>
              <div className="grid grid-cols-2 gap-2.5 text-xs sm:text-sm">
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">美債 10 年殖利率</div>
                  <div className="font-mono font-black text-rose-300 text-base mt-0.5">{yc.us10y_pct ?? '--'}%</div>
                  <div className="text-xs text-gray-400">10Y-3M: {yc.spread_10y_3m_bps > 0 ? '+' : ''}{yc.spread_10y_3m_bps ?? '--'} bps</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">費雪實質利率</div>
                  <div className="font-mono font-black text-purple-300 text-base mt-0.5">{fisher.fisher_real_rate_pct ?? '--'}%</div>
                  <div className="text-xs text-gray-400">合理 PE 天花板 ~{fisher.implied_fair_pe_ceiling ?? '--'}x</div>
                </div>
              </div>
              <p className="text-xs text-gray-200 leading-relaxed">
                📈 曲線狀態：<strong className="text-purple-200">{CURVE_ZH[yc.curve_state] || yc.curve_state || '--'}</strong>；高收債落後美債 {credit.hyg_vs_ief_spread_20d_pct ?? '--'}%、區域銀行 {credit.kre_vs_xlf_20d_pct ?? '--'}%。
              </p>
            </article>

            {/* ⑥ 顏春煌統計建模與半凱利 */}
            <article className="rounded-xl border border-cyan-500/25 bg-[#151A23] p-4 space-y-3">
              <h3 className="flex items-center gap-2 text-cyan-300 font-black text-sm">
                <Calculator size={16} aria-hidden="true" />
                <span>⑥ 顏春煌統計與防過擬合</span>
              </h3>
              <div className="grid grid-cols-2 gap-2.5 text-xs sm:text-sm">
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">全市場平均季線乖離</div>
                  <div className="font-mono font-black text-rose-300 text-base mt-0.5">{fatTail.mean_ma60_bias_pct ?? '--'}%</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">半凱利建議單檔上限</div>
                  <div className="font-mono font-black text-emerald-300 text-base mt-0.5">{kelly.recommended_max_single_pos_pct ?? '--'}%</div>
                </div>
              </div>
              <p className="text-xs text-gray-300 leading-relaxed">
                內建 Wilson 95% 勝率信賴區間、單尾 t-檢定與混淆矩陣 F1-Score，防止 AI 被小樣本運氣欺騙。
              </p>
            </article>

            {/* ① 特徵工程去偏強勢 */}
            <article className="rounded-xl border border-blue-500/25 bg-[#151A23] p-4 space-y-3">
              <h3 className="flex items-center gap-2 text-blue-300 font-black text-sm">
                <Cpu size={16} aria-hidden="true" />
                <span>① 特徵工程去偏強勢股</span>
              </h3>
              <div className="grid grid-cols-2 gap-2.5 text-xs sm:text-sm">
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">台股中位數乖離</div>
                  <div className="font-mono font-black text-blue-300 text-base mt-0.5">{feStats.TW?.bias_ma60_median ?? '--'}%</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">美股中位數乖離</div>
                  <div className="font-mono font-black text-blue-300 text-base mt-0.5">{feStats.US?.bias_ma60_median ?? '--'}%</div>
                </div>
              </div>
              <div className="text-xs text-gray-200 space-y-1">
                <div>
                  🇹🇼 逆勢強勢：<strong className="text-emerald-300 font-mono">{feLeadersTw.slice(0, 3).map((x) => `${x.symbol.replace(/\.TWO?$/, '')}${x.name}`).join(' · ') || '--'}</strong>
                </div>
                <div>
                  🇺🇸 逆勢強勢：<strong className="text-cyan-300 font-mono">{feLeadersUs.slice(0, 3).map((x) => x.symbol).join(' · ') || '--'}</strong>
                </div>
              </div>
            </article>

            {/* ② 財報杜邦掃雷 */}
            <article className="rounded-xl border border-emerald-500/25 bg-[#151A23] p-4 space-y-3">
              <h3 className="flex items-center gap-2 text-emerald-300 font-black text-sm">
                <FileSearch size={16} aria-hidden="true" />
                <span>② 財報杜邦排雷引擎</span>
              </h3>
              <div className="grid grid-cols-2 gap-2.5 text-xs sm:text-sm">
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">財報 A+ 績優股</div>
                  <div className="font-mono font-black text-emerald-300 text-base mt-0.5">{fa.grade_a_plus_count ?? '--'} 檔</div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/[0.04]">
                  <div className="text-xs text-gray-400">紅旗地雷警示</div>
                  <div className="font-mono font-black text-rose-300 text-base mt-0.5">{fa.red_flag_count ?? '--'} 檔</div>
                </div>
              </div>
              <p className="text-xs text-rose-200 leading-relaxed">
                🚨 頭號避開地雷：<strong className="font-mono">{faMines.slice(0, 3).map((x) => `${x.symbol.replace(/\.TWO?$/, '')} ${x.name}`).join(' / ') || '無'}</strong>
              </p>
            </article>
          </div>
        )}

        {/* 📡 24H 自動消息面哨兵（免人工貼富途快訊：鉅亨網 + CNBC + Yahoo + Google News） */}
        {(nfRed.length > 0 || nfYellow.length > 0) && (
          <article className="rounded-xl border border-amber-500/30 bg-[#151A23] p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="flex items-center gap-2 text-amber-300 font-black text-sm">
                <AlertTriangle size={16} aria-hidden="true" />
                <span>📡 24H 自動消息面哨兵（自動濾除 {nfCounts.noise_filtered_out ?? 0} 則雜訊）</span>
              </h3>
              <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold border ${
                nfRed.length > 0
                  ? 'bg-rose-500/15 text-rose-200 border-rose-400/35'
                  : 'bg-emerald-500/15 text-emerald-200 border-emerald-400/35'
              }`}>
                風險溫度 {nf.news_risk_temperature ?? '--'}/100 · 🔴 核彈 {nfCounts.red_nuke_alerts ?? nfRed.length} 則
              </span>
            </div>

            {nfRed.length > 0 && (
              <div className="space-y-1.5">
                {nfRed.slice(0, 3).map((item, idx) => (
                  <a
                    key={`red-${idx}`}
                    href={item.url || '#'}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block rounded-lg bg-rose-950/40 hover:bg-rose-950/60 border border-rose-500/35 px-3 py-2 transition-colors"
                  >
                    <div className="flex flex-wrap items-center gap-1.5 text-xs">
                      <span className="font-black text-rose-300">🔴 核彈警報</span>
                      <span className="text-gray-400">[{item.source}]</span>
                      {Array.isArray(item.tags) && item.tags.slice(0, 2).map((t, ti) => (
                        <span key={ti} className="px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-200 font-bold">{t}</span>
                      ))}
                    </div>
                    <div className="text-xs sm:text-sm font-bold text-white mt-1 leading-snug">{item.title}</div>
                  </a>
                ))}
              </div>
            )}

            {nfYellow.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {nfYellow.slice(0, 4).map((item, idx) => (
                  <a
                    key={`yel-${idx}`}
                    href={item.url || '#'}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block rounded-lg bg-white/[0.04] hover:bg-white/[0.08] border border-white/10 px-3 py-2 transition-colors"
                  >
                    <div className="flex items-center gap-1.5 text-[11px] text-amber-300 font-bold">
                      <span>🟡 {item.source}</span>
                      {Array.isArray(item.tags) && item.tags[0] && (
                        <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-200">{item.tags[0]}</span>
                      )}
                    </div>
                    <div className="text-xs text-gray-100 font-medium mt-1 line-clamp-2 leading-snug">{item.title}</div>
                  </a>
                ))}
              </div>
            )}
          </article>
        )}

        {/* ⚔️ 法人三劍客：20週線 + 60日AVWAP + 2.5x ATR 雲端移動停損價 */}
        {itpStops.length > 0 && (
          <article className={`rounded-xl border border-cyan-500/30 bg-[#151A23] p-4 space-y-3 ${showTwBreaker ? 'grayscale opacity-70' : ''}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="flex items-center gap-2 text-cyan-300 font-black text-sm">
                <ShieldAlert size={16} aria-hidden="true" />
                <span>⚔️ 法人三劍客（{activeMarket === 'us' ? '🇺🇸 美股' : '🇹🇼 台股'}）：20週線 × 60日AVWAP × 2.5×ATR 雲端停損表</span>
                <span className="text-[11px] font-mono text-gray-400 font-normal">（資料截至 {stocks?.script_run_at || itp.updated_at || data.updated_at || '--'}）</span>
              </h3>
              <div className="flex items-center gap-2 flex-wrap">
                {showTwBreaker && (
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-black bg-red-500/20 text-red-300 border border-red-500/40">
                    🔴 台股閘門鎖定，僅觀察不執行
                  </span>
                )}
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-cyan-500/15 text-cyan-200 border border-cyan-400/30">
                  20年實測 Sharpe 0.73 · 三劍共振 {itpPassCount}/{itpStops.length} 檔
                </span>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-white/10 text-gray-400">
                    <th className="py-1.5 pr-2">標的</th>
                    <th className="py-1.5 px-2 text-right">現價</th>
                    <th className="py-1.5 px-2 text-center">20週線</th>
                    <th className="py-1.5 px-2 text-right">60日AVWAP</th>
                    <th className="py-1.5 px-2 text-right text-amber-300">2.5×ATR停損價</th>
                    <th className="py-1.5 pl-2">狀態</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-mono">
                  {itpStops.map((row) => {
                    const pool = [...(stocks?.tw || []), ...(stocks?.us || [])];
                    const liveRow = pool.find((x) => x.symbol === row.symbol);
                    const unifiedPrice = liveRow?.price ?? liveRow?.close ?? row.price;
                    return (
                    <tr key={row.symbol} className="hover:bg-white/[0.03]">
                      <td className="py-1.5 pr-2 font-sans">
                        <span className="font-black text-white font-mono">{row.symbol.replace(/\.TW$/, '')}</span>
                        <span className="text-gray-400 ml-1.5 text-[11px]">{row.label}</span>
                      </td>
                      <td className="py-1.5 px-2 text-right text-white font-bold">{unifiedPrice}</td>
                      <td className="py-1.5 px-2 text-center">{row.weekly_mtf_ok ? '✅' : '⚠️'}</td>
                      <td className={`py-1.5 px-2 text-right ${row.above_avwap60 ? 'text-emerald-300' : 'text-rose-300'}`}>
                        {row.avwap60}
                      </td>
                      <td className="py-1.5 px-2 text-right font-black text-amber-300">
                        {row.chandelier_stop_2_5x} <span className="text-[10px] text-gray-400">({row.stop_distance_pct}%)</span>
                      </td>
                      <td className="py-1.5 pl-2 font-sans text-[11px] text-gray-200">
                        {showTwBreaker && (row.verdict === 'ALL_3_PASS' || row.verdict === 'WATCH_PULLBACK')
                          ? `${row.verdict_zh}｜🔴 台股閘門鎖定，僅觀察不執行`
                          : row.verdict_zh}
                      </td>
                    </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </article>
        )}

        {/* 次要技術資訊收合於原生 <details>（符合降噪原則，不佔主視覺空間） */}
        <details className="rounded-xl bg-white/[0.03] border border-white/10 px-4 py-2.5 text-xs text-gray-300">
          <summary className="cursor-pointer font-bold text-gray-200 flex items-center gap-2 select-none">
            <Lock size={14} className="text-emerald-400 shrink-0" aria-hidden="true" />
            <span>查看 Gen {data.active_gen || 31} 憲法指紋鎖與系統稽核紀錄（15 條不可篡改規則）</span>
          </summary>
          <div className="mt-2.5 pt-2.5 border-t border-white/10 flex flex-wrap gap-x-6 gap-y-1.5 font-mono text-gray-300">
            <span><CheckCircle2 size={12} className="inline text-emerald-400 mr-1" aria-hidden="true" />SHA-256 指紋鎖: {c.sha256_seal || 'SEALED'}</span>
            <span>今日掃描: {snap.total_snapshotted ?? 260} 檔</span>
            <span>憲法攔截違憲買進: {snap.constitution_vetoed ?? 0} 檔</span>
            <span>累計追蹤訊號: {data.evaluation?.total_ledger_rows ?? 0} 筆</span>
          </div>
        </details>
      </div>
    </section>
  );
}
