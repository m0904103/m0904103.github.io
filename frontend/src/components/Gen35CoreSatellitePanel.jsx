import React, { useEffect, useState } from 'react';
import axios from 'axios';
import { ShieldCheck, Sparkles, TrendingUp, Calendar, AlertCircle, CheckCircle2, Flame } from 'lucide-react';

const Gen35CoreSatellitePanel = ({ onSelectStock, stocks }) => {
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
        載入 Gen 35 極簡雙引擎（DM2 核心 ＋ M3 營收驚喜衛星）...
      </div>
    );
  }

  if (err || !data) return null;

  const dm2 = data.dm2_core || {};
  const m3 = data.m3_pead_satellite || {};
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

  return (
    <section className="rounded-3xl bg-gradient-to-br from-[#121821] via-[#151B24] to-[#10151C] border border-amber-500/30 p-4 sm:p-5 shadow-2xl space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/10">
        <div className="flex items-center gap-2.5 flex-wrap">
          <span className="px-2.5 py-1 rounded-lg bg-gradient-to-r from-amber-500 to-orange-600 text-black text-[11px] font-black tracking-wide shadow">
            🏆 Gen 35 極簡雙引擎
          </span>
          <h3 className="text-sm sm:text-base font-black text-white">
            80% DM2 跨資產雙動能 ＋ 20% M3 營收驚喜衛星
          </h3>
        </div>
        <span className="text-[11px] text-gray-400 font-mono">
          更新：{data.updated_at?.slice(0, 16) || '--'}
        </span>
      </div>

      {/* Two Compact Side-by-Side Modules */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Module 1: 80% Core DM2 */}
        <div className="rounded-2xl bg-black/35 border border-emerald-500/25 p-4 flex flex-col justify-between space-y-3">
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-1.5 text-xs font-black text-emerald-400">
                <ShieldCheck size={15} />
                <span>模組一｜80% 核心：DM2 月末雙動能（4 檔 ETF）</span>
              </div>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-mono">
                21Y +12.12%｜DSR 98%
              </span>
            </div>

            {/* One-line Executive Directive */}
            <div className={`p-3 rounded-xl border text-xs font-black ${
              dm2.regime === 'DEFENSIVE_CASH'
                ? 'bg-amber-500/10 border-amber-500/40 text-amber-300'
                : 'bg-emerald-500/10 border-emerald-500/40 text-emerald-300'
            }`}>
              <div>{dm2.headline || '計算中...'}</div>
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

            {/* 4-ETF Compact Ranking Table */}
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
                        <td className="py-1.5 px-2 text-right text-gray-200">${a.price}</td>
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
            <span>📌 56–60歲看 <strong className="text-emerald-300">DM2</strong>（年換 2.7 次）；高波動防禦參考 <strong className="text-amber-300">DM4</strong></span>
            <span>每月僅月末調整一次</span>
          </div>
        </div>

        {/* Module 2: 20% Satellite M3 PEAD Radar */}
        <div className="rounded-2xl bg-black/35 border border-cyan-500/25 p-4 flex flex-col justify-between space-y-3">
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-1.5 text-xs font-black text-cyan-400">
                <Flame size={15} />
                <span>模組二｜20% 衛星：台股 M3 營收驚喜雷達</span>
              </div>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-mono">
                20Y PF 3.04｜OOS 3.82
              </span>
            </div>

            {/* Window Status */}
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

            {/* Strict M3 Hits */}
            {strictHits.length > 0 ? (
              <div className="space-y-1.5">
                <div className="text-[11px] font-black text-emerald-300 flex items-center gap-1">
                  <CheckCircle2 size={13} />
                  嚴格亮燈標的（創20日高 ＋ 3日≥+5% ＋ 量≥1.8倍 ＋ 站上60MA）
                </div>
                <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                  {strictHits.map((h) => (
                    <button
                      key={h.symbol}
                      onClick={() => handleJumpStock(h.symbol)}
                      className="w-full text-left p-2 rounded-xl bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/30 transition-all flex items-center justify-between gap-2 text-[11px] cursor-pointer"
                    >
                      <div>
                        <span className="font-black text-white">{h.code} {h.name}</span>
                        <span className="ml-2 text-gray-400 font-mono">${h.close}</span>
                      </div>
                      <div className="flex items-center gap-2 font-mono">
                        <span className="text-emerald-300 font-black">+{h.ret3_pct}%</span>
                        <span className="text-amber-300">{h.vol_ratio}x量</span>
                        <span className="text-[10px] text-gray-400 hidden sm:inline">
                          守 {h.stop_half_entry_low}/{h.stop_half_ma60}
                        </span>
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

            {/* Near-Trigger Watchlist */}
            {nearList.length > 0 && (
              <div className="space-y-1">
                <div className="text-[10px] font-bold text-gray-400">
                  👀 準亮燈觀察池（多頭排列＋近3日強勢，待尾盤補量 ≥1.8x）：
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {nearList.slice(0, 6).map((w) => (
                    <button
                      key={w.symbol}
                      onClick={() => handleJumpStock(w.symbol)}
                      className="px-2 py-1 rounded-lg bg-white/5 hover:bg-cyan-500/15 border border-white/10 hover:border-cyan-500/40 text-[11px] transition-all cursor-pointer font-mono"
                    >
                      <span className="font-sans font-bold text-gray-200">{w.code} {w.name}</span>
                      <span className="ml-1.5 text-emerald-400">+{w.ret3_pct}%</span>
                      <span className="ml-1 text-gray-400">{w.vol_ratio}x</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="text-[10px] text-gray-400 pt-1 border-t border-white/5 flex items-center justify-between flex-wrap gap-1">
            <span>🛡️ 收盤雙軌出場：50% 買進日低點 / 50% 收盤破 60MA</span>
            <span>限 13:15 尾盤確認</span>
          </div>
        </div>
      </div>
    </section>
  );
};

export default Gen35CoreSatellitePanel;
