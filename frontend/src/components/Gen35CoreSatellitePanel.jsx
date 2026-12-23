import React, { useEffect, useState } from 'react';
import axios from 'axios';
import {
  ShieldCheck,
  Calendar,
  AlertCircle,
  CheckCircle2,
  Flame,
  Activity,
  AlertTriangle,
  Lock,
} from 'lucide-react';

const Gen35CoreSatellitePanel = ({ onSelectStock, stocks, activeMarket = 'tw' }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState(null);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const ts = Date.now();
        const res = await axios.get(`./gen35_signals.json?t=${ts}`, { timeout: 8000 });
        if (alive) {
          setData(res.data);
          setErr(null);
        }
      } catch (e) {
        if (alive) setErr('尚無 Gen 35 訊號檔');
      } finally {
        if (alive) setLoading(false);
      }
    };
    load();
    const timer = setInterval(load, 300000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  if (loading) {
    return (
      <div className="p-4 rounded-2xl bg-[#131820] border border-amber-500/20 text-xs text-gray-400">
        載入 Gen 35 / Gen 36 封箱實戰引擎（DM2 核心 ＋ M3 衛星 ＋ 尾部風險＆防呆雷達）...
      </div>
    );
  }

  if (err || !data) return null;

  const mr = stocks?.market_regime || {};
  const isBreakerLocked = activeMarket === 'tw' && Boolean(
    mr?.code === 'BEAR_LIQUIDITY_CRISIS' ||
    mr?.taiex_above_ma60 === false ||
    (mr?.orb_mode || '').includes('鎖定') ||
    (typeof mr?.foreign_oi === 'number' && mr.foreign_oi <= -70000)
  );
  const usList = stocks?.us || [];
  const spyRow = usList.find((s) => s?.symbol === 'SPY');
  const qqqRow = usList.find((s) => s?.symbol === 'QQQ');
  const spyBelowMa60 = Boolean(spyRow && Number(spyRow.ma60) > 0 && Number(spyRow.price || spyRow.close) < Number(spyRow.ma60));
  const qqqBelowMa60 = Boolean(qqqRow && Number(qqqRow.ma60) > 0 && Number(qqqRow.price || qqqRow.close) < Number(qqqRow.ma60));
  const belowMa60Names = [spyBelowMa60 ? 'SPY' : null, qqqBelowMa60 ? 'QQQ' : null].filter(Boolean);
  const usTrendCapped = belowMa60Names.length > 0;
  const dm2 = data.dm2_core || {};
  const m3 = data.m3_pead_satellite || {};
  const tailRadar = data.tail_risk_radar || null;
  const vrp = data.vrp_climate || null;
  const guardrails = data.short_term_guardrails || null;

  const ranked = dm2.ranked_assets || [];
  const dm2W = dm2.dm2_weights_pct || {};
  const dm4W = dm2.dm4_weights_pct || {};
  const strictHits = m3.strict_hits || [];
  const nearList = m3.near_watchlist || [];

  const handleJumpStock = (symbol) => {
    if (!onSelectStock || !stocks?.tw) return;
    const found = stocks.tw.find((s) => s.symbol === symbol);
    if (found) onSelectStock(found);
  };

  const renderMetaBadge = (tier, score) => {
    if (score === undefined || score === null) return null;
    if (tier === 'TOP_30_ALPHA') {
      return (
        <span className="ml-1 text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40 font-black">
          Meta {score} ★
        </span>
      );
    }
    if (tier === 'TOP_50_PASS') {
      return (
        <span className="ml-1 text-[10px] px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-bold">
          Meta {score}
        </span>
      );
    }
    return (
      <span className="ml-1 text-[10px] px-1.5 py-0.5 rounded bg-white/5 text-gray-400 border border-white/10">
        Meta {score}
      </span>
    );
  };

  const tailColor =
    tailRadar?.alert_level === 'RED_ALERT'
      ? 'border-rose-500/45 bg-rose-500/10 text-rose-200'
      : tailRadar?.alert_level === 'YELLOW_CAUTION'
        ? 'border-amber-500/45 bg-amber-500/10 text-amber-200'
        : 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200';

  const vrpColor =
    vrp?.regime === 'INVERTED_PANIC_VRP'
      ? 'border-rose-500/45 bg-rose-500/10 text-rose-200'
      : vrp?.regime === 'HIGH_VRP_BULLISH'
        ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
        : 'border-amber-500/35 bg-amber-500/10 text-amber-200';

  const rebalLock = guardrails?.etf_rebalance_lock || {};
  const leadLag = guardrails?.us_supply_chain_lead_lag || {};
  const attnTraps = guardrails?.attention_trap_alerts || [];

  return (
    <section className="rounded-3xl bg-gradient-to-br from-[#121821] via-[#151B24] to-[#10151C] border border-amber-500/30 p-4 sm:p-5 shadow-2xl space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/10">
        <div className="flex items-center gap-2.5 flex-wrap">
          <span className="px-2.5 py-1 rounded-lg bg-gradient-to-r from-amber-500 to-orange-600 text-black text-[11px] font-black tracking-wide shadow">
            🏆 Gen 35 / Gen 36 封箱實戰引擎
          </span>
          <h3 className="text-sm sm:text-base font-black text-white">
            80% DM2 雙動能 ＋ 20% M3 Meta-Labeling ＋ 尾部風險＆防呆雷達
          </h3>
        </div>
        <span className="text-[11px] text-gray-400 font-mono">
          更新：{(stocks?.script_run_at || data.updated_at)?.slice(0, 16) || '--'}（{activeMarket === 'us' ? '🇺🇸 美股模式' : '🇹🇼 台股模式'}）
        </span>
      </div>

      {/* Row 1: Two Core Side-by-Side Modules */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Module 1: 80% Core DM2 */}
        <div className={`rounded-2xl bg-black/35 border border-emerald-500/25 p-4 flex flex-col justify-between space-y-3 ${isBreakerLocked ? 'grayscale opacity-70' : ''}`}>
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-1.5 text-xs font-black text-emerald-400">
                <ShieldCheck size={15} />
                <span>模組一｜80% 核心：DM2 月末雙動能（4 檔 ETF）</span>
              </div>
              <div className="flex items-center gap-1.5 flex-wrap">
                {isBreakerLocked && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-red-500/20 text-red-300 border border-red-500/40 font-black">
                    🔴 閘門鎖定，僅觀察不執行
                  </span>
                )}
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-mono">
                  21Y +12.12%｜DSR 98%
                </span>
              </div>
            </div>

            <div className={`p-3 rounded-xl border text-xs font-black ${
              isBreakerLocked || dm2.regime === 'DEFENSIVE_CASH' || usTrendCapped
                ? 'bg-amber-500/10 border-amber-500/40 text-amber-300'
                : 'bg-emerald-500/10 border-emerald-500/40 text-emerald-300'
            }`}>
              <div>
                {(usTrendCapped && String(dm2.headline || '').includes('全力進攻'))
                  ? `🟡 DM2 12M 動能為正（但 ${belowMa60Names.join('/')} 仍在 60MA 季線下，觀察待站穩）`
                  : (dm2.headline || '計算中...')}
                {isBreakerLocked ? '（🔴 台股閘門鎖定，僅觀察不執行）' : ''}
              </div>
              <div className="text-[11px] font-normal text-gray-300 mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5">
                <span>月末定錨：{dm2.month_end_date || dm2.as_of}</span>
                <span>美債門檻(SGOV)：{dm2.sgov_hurdle_12m_pct > 0 ? `+${dm2.sgov_hurdle_12m_pct}%` : `${dm2.sgov_hurdle_12m_pct}%`}</span>
                <span>
                  {dm2.is_rebalance_window
                    ? '🔔 月末換倉視窗開啟'
                    : `⏳ 距月末調倉還有 ${dm2.days_to_month_end ?? '--'} 天`}
                </span>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-[11px] text-left">
                <thead>
                  <tr className="text-gray-400 border-b border-white/10">
                    <th className="py-1.5 pr-2">標的</th>
                    <th className="py-1.5 px-2 text-right">最新價</th>
                    <th className="py-1.5 px-2 text-right">月末12M</th>
                    <th className="py-1.5 px-2 text-right">21D波動</th>
                    <th className="py-1.5 pl-2 text-right">DM2 / DM4</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-mono">
                  {ranked.map((a) => {
                    const isCash = a.symbol === 'SGOV';
                    const w2 = dm2W[a.symbol] ?? 0;
                    const w4 = dm4W[a.symbol] ?? 0;
                    return (
                      <tr key={a.symbol} className={w2 > 0 ? 'bg-emerald-500/5' : ''}>
                        <td className="py-1.5 pr-2 font-sans">
                          <span className="font-black text-white">{a.symbol}</span>
                          {!isCash && (
                            <span className={`ml-1.5 text-[10px] px-1 rounded ${
                              a.pass_abs_hurdle ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'
                            }`}>
                              #{a.rank} {a.pass_abs_hurdle ? '過關' : '淘汰'}
                            </span>
                          )}
                          {isCash && (
                            <span className="ml-1.5 text-[10px] px-1 rounded bg-amber-500/20 text-amber-300">
                              基準
                            </span>
                          )}
                        </td>
                        <td className="py-1.5 px-2 text-right text-gray-200">${(usList.find((x) => x?.symbol === a.symbol)?.price ?? a.price)}</td>
                        <td className={`py-1.5 px-2 text-right font-bold ${
                          a.ret_12m_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                        }`}>
                          {a.ret_12m_pct >= 0 ? `+${a.ret_12m_pct}%` : `${a.ret_12m_pct}%`}
                        </td>
                        <td className="py-1.5 px-2 text-right text-gray-400">{a.rv21_pct}%</td>
                        <td className="py-1.5 pl-2 text-right">
                          <span className={w2 > 0 ? 'text-emerald-300 font-black' : 'text-gray-500'}>{w2}%</span>
                          <span className="text-gray-600 mx-1">/</span>
                          <span className={w4 > 0 ? 'text-amber-300 font-bold' : 'text-gray-500'}>{w4}%</span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <div className="text-[10px] text-gray-400 pt-1 border-t border-white/5 flex items-center justify-between flex-wrap gap-1">
            <span>📌 56–60歲看 <strong className="text-emerald-300">DM2</strong>（年換 2.7 次）；高波動防禦看 <strong className="text-amber-300">DM4 (A2控倉)</strong></span>
            <span>每月僅月末調整一次</span>
          </div>
        </div>

        {/* Module 2: 20% Satellite M3 PEAD + Meta-Labeling (TW only) */}
        {activeMarket === 'tw' ? (
        <div className="rounded-2xl bg-black/35 border border-cyan-500/25 p-4 flex flex-col justify-between space-y-3">
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-1.5 text-xs font-black text-cyan-400">
                <Flame size={15} />
                <span>模組二｜20% 衛星：M3 營收驚喜 × Meta-Labeling</span>
              </div>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-mono">
                OOS PF 3.82 → Top30 4.55
              </span>
            </div>

            <div className={`p-2.5 rounded-xl border text-xs font-bold flex items-center justify-between gap-2 flex-wrap ${
              m3.is_window_active
                ? 'bg-cyan-500/10 border-cyan-500/40 text-cyan-200'
                : 'bg-gray-800/60 border-white/10 text-gray-400'
            }`}>
              <span className="flex items-center gap-1.5">
                <Calendar size={14} />
                {m3.window_label}
              </span>
              <span className="text-[10px] font-mono text-gray-400">掃描 {m3.scanned_stocks} 檔</span>
            </div>

            {strictHits.length > 0 ? (
              <div className="space-y-1.5">
                <div className="text-[11px] font-black text-emerald-300 flex items-center gap-1">
                  <CheckCircle2 size={13} />
                  嚴格亮燈標的（創20日高 ＋ 3日≥+5% ＋ 量≥1.8x ＋ 站上60MA）
                </div>
                <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                  {strictHits.map((h) => (
                    <button
                      key={h.symbol}
                      onClick={() => handleJumpStock(h.symbol)}
                      className="w-full text-left p-2 rounded-xl bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/30 transition-all flex items-center justify-between gap-2 text-[11px] cursor-pointer"
                    >
                      <div className="flex items-center flex-wrap gap-y-0.5">
                        <span className="font-black text-white">{h.code} {h.name}</span>
                        <span className="ml-1.5 text-gray-400 font-mono">${(stocks?.tw || []).find((x) => x.symbol === h.symbol || x.symbol?.replace(/\.TWO?$/, '') === h.code)?.price ?? h.close}</span>
                        {renderMetaBadge(h.meta_tier, h.meta_score)}
                      </div>
                      <div className="flex items-center gap-2 font-mono shrink-0">
                        <span className="text-emerald-300 font-black">+{h.ret3_pct}%</span>
                        <span className="text-amber-300">{h.vol_ratio}x量</span>
                        {h.kelly_quarter_pct > 0 && (
                          <span className="text-[10px] text-cyan-300 hidden sm:inline">
                            倉≤{h.kelly_quarter_pct}%
                          </span>
                        )}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-[11px] text-gray-300 flex items-center gap-2">
                <AlertCircle size={14} className="text-amber-400 shrink-0" />
                <span>
                  昨日完整收盤 <strong className="text-amber-300">0 檔</strong> 符合嚴格 M3 爆量突破（≥1.8x量＋創20日高），嚴守紀律不硬追！
                </span>
              </div>
            )}

            {nearList.length > 0 && (
              <div className="space-y-1">
                <div className="text-[10px] font-bold text-gray-400">
                  👀 準亮燈觀察池（依 Meta-Labeling 品質排序，待尾盤補量 ≥1.8x）：
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {nearList.slice(0, 6).map((w) => (
                    <button
                      key={w.symbol}
                      onClick={() => handleJumpStock(w.symbol)}
                      className="px-2 py-1 rounded-lg bg-white/5 hover:bg-cyan-500/15 border border-white/10 hover:border-cyan-500/40 text-[11px] transition-all cursor-pointer font-mono flex items-center"
                    >
                      <span className="font-sans font-bold text-gray-200">{w.code} {w.name}</span>
                      <span className="ml-1.5 text-emerald-400">+{w.ret3_pct}%</span>
                      <span className="ml-1 text-gray-400">{w.vol_ratio}x</span>
                      {renderMetaBadge(w.meta_tier, w.meta_score)}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="text-[10px] text-gray-400 pt-1 border-t border-white/5 flex items-center justify-between flex-wrap gap-1">
            <span>🛡️ 出場：衛星守 60MA｜5% 短線倉顏教授雙軌 TP1 (+10%)</span>
            <span>單檔上限 1/4 Kelly (5.7%~7%)</span>
          </div>
        </div>
        ) : (
        <div className="rounded-2xl bg-black/25 border border-white/10 p-4 flex flex-col justify-center space-y-2 text-xs text-gray-400">
          <div className="font-black text-cyan-300">模組二｜20% 台股衛星（M3 營收驚喜）</div>
          <div>🇺🇸 美股模式已隱藏台股衛星與台股處置雷達；美股僅看左側 DM2 雙動能核心（QQQ / SPY / ACWX / SGOV）。</div>
        </div>
        )}
      </div>

      {/* Row 2: Gen 36 Grandmaster Risk Radars & 5% Short-Term Guardrails */}
      {(tailRadar || vrp || guardrails) && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 pt-1">
          {/* Card 3: Kelly & Jiang Tail Risk Radar (TW only) */}
          {activeMarket === 'tw' && tailRadar && (
            <div className="rounded-2xl bg-black/35 border border-rose-500/25 p-3.5 flex flex-col justify-between space-y-2.5">
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-black text-rose-400">
                    <AlertTriangle size={14} />
                    <span>模組三｜尾部風險雷達 (λ_t)</span>
                  </div>
                  <span className="text-[10px] font-mono text-gray-400">
                    {tailRadar.as_of || '--'}
                  </span>
                </div>

                <div className={`p-2.5 rounded-xl border text-[11px] font-bold leading-relaxed ${tailColor}`}>
                  <div className="flex items-center justify-between font-mono text-xs mb-1">
                    <span>5% 暴跌門檻 u_t：<strong>{tailRadar.u_t_5pct_drop_pct}%</strong></span>
                    <span>λ_t：{tailRadar.lambda_t}</span>
                  </div>
                  <div className="text-[11px] font-medium">{tailRadar.alert_label}</div>
                </div>
              </div>

              <div className="text-[10px] text-gray-400 pt-1 border-t border-white/5">
                Kelly &amp; Jiang (2014, RFS)｜17Y 台股高風險 60 日差 -4.63% (t=-3.69)
              </div>
            </div>
          )}

          {/* Card 4: VRP Options & Vol Climate (US only) */}
          {activeMarket === 'us' && vrp && vrp.status === 'OK' && (() => {
            const vrpAgeDays = vrp.as_of ? (Date.now() - new Date(`${vrp.as_of}T23:59:59`).getTime()) / 86400000 : 99;
            const isVrpStale = vrpAgeDays > 1.5;
            return (
            <div className={`rounded-2xl bg-black/35 border border-purple-500/25 p-3.5 flex flex-col justify-between space-y-2.5 ${isVrpStale ? 'grayscale opacity-75' : ''}`}>
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-black text-purple-300">
                    <Activity size={14} />
                    <span>模組四｜美股 VRP 波動氣候</span>
                  </div>
                  <span className={`text-[10px] font-mono ${isVrpStale ? 'text-amber-300 font-bold' : 'text-gray-400'}`}>
                    {vrp.as_of || '--'}{isVrpStale ? ' ⚠️ 資料落後' : ''}
                  </span>
                </div>

                <div className={`p-2.5 rounded-xl border text-[11px] font-bold leading-relaxed ${vrpColor}`}>
                  <div className="flex items-center justify-between font-mono text-xs mb-1">
                    {(() => {
                      const sharedUsVix = stocks?.indices?.['美國 VIX (恐慌)']?.close ?? stocks?.indices?.['US VIX (恐慌)']?.close ?? stocks?.indices?.['US VIX']?.close ?? vrp.vix;
                      const vixTxt = sharedUsVix != null ? Number(sharedUsVix).toFixed(2) : '--';
                      return <span>美股 VIX (CBOE 同源) {vixTxt} vs RV21 {vrp.spy_rv21_pct}%</span>;
                    })()}
                    <span>VRP {vrp.vrp > 0 ? `+${vrp.vrp}` : vrp.vrp}</span>
                  </div>
                  <div className="text-[11px] font-medium">{vrp.label}</div>
                </div>
              </div>

              <div className="text-[10px] text-gray-400 pt-1 border-t border-white/5">
                BTZ (2009) &amp; Israelov (2017)｜禁買 Put (年耗 8.82%)，以 A2 取代
              </div>
            </div>
            );
          })()}

          {/* Card 5: 5% Short-Term Guardrails + 07:00 US Lead-Lag (TW only) */}
          {activeMarket === 'tw' && guardrails && (
            <div className="rounded-2xl bg-black/35 border border-amber-500/25 p-3.5 flex flex-col justify-between space-y-2.5">
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-black text-amber-300">
                    <Lock size={14} />
                    <span>模組五｜5% 短線防呆 ＋ 美台 Lead-Lag</span>
                  </div>
                  <span className="text-[10px] font-mono text-gray-400">
                    換股：{rebalLock.next_rebal_friday || '--'}
                  </span>
                </div>

                {/* ETF Rebalance Friday Lock */}
                <div className={`px-2.5 py-1.5 rounded-lg border text-[11px] font-bold ${
                  rebalLock.is_rebal_friday_today
                    ? 'bg-rose-500/15 border-rose-500/45 text-rose-200'
                    : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                }`}>
                  {rebalLock.status_label}
                </div>

                {/* US Leaders Compact Chips */}
                {leadLag.leaders?.length > 0 && (
                  <div className="flex flex-wrap gap-1 font-mono text-[10px]">
                    {leadLag.leaders.map((l) => {
                      const hot = Math.abs(l.chg_1d_pct) >= 3.0;
                      return (
                        <span
                          key={l.symbol}
                          className={`px-1.5 py-0.5 rounded border ${
                            l.chg_1d_pct >= 3.0
                              ? 'bg-emerald-500/20 border-emerald-500/45 text-emerald-200 font-black'
                              : l.chg_1d_pct <= -3.0
                                ? 'bg-rose-500/20 border-rose-500/45 text-rose-200 font-black'
                                : 'bg-white/5 border-white/10 text-gray-300'
                          }`}
                        >
                          {l.symbol} {l.chg_1d_pct >= 0 ? `+${l.chg_1d_pct}%` : `${l.chg_1d_pct}%`}{hot ? ' 🎯' : ''}
                        </span>
                      );
                    })}
                  </div>
                )}

                {/* Active Sniper Alert */}
                {leadLag.active_sniper_alerts?.length > 0 ? (
                  <div className="text-[10px] text-amber-200 bg-amber-500/10 border border-amber-500/30 rounded-lg px-2 py-1 leading-snug">
                    🎯 觸發供應鏈（{Array.from(new Set(leadLag.active_sniper_alerts.flatMap((a) => a.targets))).join('、')}）：
                    <strong className="text-white">禁 09:00 追高，等 13:15 尾盤確認抱 5 日！</strong>
                  </div>
                ) : (
                  <div className="text-[10px] text-gray-400">
                    美股五大龍頭今日未觸發 ±3% Lead-Lag 狙擊門檻。
                  </div>
                )}

                {/* Attention Traps */}
                {attnTraps.length > 0 && (
                  <div className="text-[10px] text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg px-2 py-1">
                    ⚠️ 注意力陷阱 ({attnTraps.length} 檔 ≥4x天量，次日早盤禁追)：
                    {attnTraps.slice(0, 3).map((t) => `${t.code}${t.name}`).join('、')}
                  </div>
                )}
              </div>

              <div className="text-[10px] text-gray-400 pt-1 border-t border-white/5">
                禁空個股｜禁買 Put｜禁追 4x 天量＆換股週五尾盤
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
};

export default Gen35CoreSatellitePanel;
