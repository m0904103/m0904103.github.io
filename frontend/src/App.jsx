import React, { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import { 
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, AreaChart, Area, BarChart, Bar,
  Cell, PieChart, Pie
} from 'recharts';
import { 
  TrendingUp, TrendingDown, AlertCircle, CheckCircle2, Search, RefreshCcw, 
  ChevronRight, BarChart3, PieChart as PieChartIcon, Activity, Wind, CloudRain,
  ShieldCheck, Zap, AlertTriangle, ShieldAlert, Navigation2, Target, Sword, Crosshair, HelpCircle,
  Menu, X, ExternalLink, Globe, LayoutDashboard, History, Settings, Info, Bell, MessageSquare,
  Lock, ArrowRight, MousePointer2, Thermometer, Droplets, Sun, Moon, Clock, Quote,
  Building2, LineChart as LineChartIcon, FileText, Coins, BookOpen, Calendar, Heart, Calculator, Cpu
} from 'lucide-react';
import InvestmentChecklist from './components/InvestmentChecklist';
import SectorHeatmap from './components/SectorHeatmap';
import StrategyBoard from './components/StrategyBoard';
import TradingChart from './components/TradingChart';
import SectorStrategyMap from './components/SectorStrategyMap';
import WinRateScorecard, { calculateWinRateScore } from './components/WinRateScorecard';
import PatternWarningCard from './components/PatternWarningCard';
import KellyCalculator from './components/KellyCalculator';
import FibonacciLevels from './components/FibonacciLevels';
import QuickFilterBar from './components/QuickFilterBar';
import ComparativeChart from './components/ComparativeChart';
import KeyPriceCalculator from './components/KeyPriceCalculator';
import DualStopLossGuard from './components/DualStopLossGuard';
import InstitutionalRadar from './components/InstitutionalRadar';
import SeasonalityCalendar from './components/SeasonalityCalendar';
import RetirementCorePortfolio from './components/RetirementCorePortfolio';
import AIQuantAdvisor from './components/AIQuantAdvisor';
import Gen31AcademicDashboard from './components/Gen31AcademicDashboard';
import Gen35CoreSatellitePanel from './components/Gen35CoreSatellitePanel';
import MobileThreeLayerCommand from './components/MobileThreeLayerCommand';

const AI_ALGO_MAP = {
  'VTI':   { tag: '🇺🇸 美股底倉 25%', cls: 'bg-blue-500/20 text-blue-300 border-blue-500/40' },
  'AVGO':  { tag: '🇺🇸 ASIC霸主 15%', cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' },
  'GOOGL': { tag: '🇺🇸 TPU低估 15%', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40' },
  'TSM':   { tag: '🇺🇸 代工總司令 12%', cls: 'bg-amber-500/20 text-amber-300 border-amber-500/40' },
  'ETN':   { tag: '⚡ 電網基建 10%', cls: 'bg-purple-500/20 text-purple-300 border-purple-500/40' },
  'CEG':   { tag: '⚛️ 核能電力 8%', cls: 'bg-teal-500/20 text-teal-300 border-teal-500/40' },
  'BE':    { tag: '🔋 離網燃料 Alpha', cls: 'bg-lime-500/20 text-lime-300 border-lime-500/40' },
  'ASML':  { tag: '🏗️ 設備賣鏟人 12%', cls: 'bg-sky-500/20 text-sky-300 border-sky-500/40' },
  'MU':    { tag: '🧠 HBM超級週期 6%', cls: 'bg-pink-500/20 text-pink-300 border-pink-500/40' },
  'VRT':   { tag: '❄️ 液冷基建 4~10%', cls: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40' },
  'NVDA':  { tag: '⚠️ 治理降權 5%', cls: 'bg-yellow-500/20 text-yellow-300 border-yellow-500/40' },
  'SPCX':  { tag: '🚀 衛星獲利拔檔', cls: 'bg-orange-500/20 text-orange-300 border-orange-500/40' },
  '2330':  { tag: '🏆 台股壓艙 15%', cls: 'bg-amber-500/20 text-amber-300 border-amber-500/40' },
  '2454':  { tag: '🚀 TPU重估 15%', cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' },
  '2317':  { tag: '⭐ 機櫃整合 8%', cls: 'bg-blue-500/20 text-blue-300 border-blue-500/40' },
  '3017':  { tag: '⭐ 水冷精選 8%', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40' },
  '2383':  { tag: '⭐ 高階CCL 追蹤', cls: 'bg-purple-500/20 text-purple-300 border-purple-500/40' },
  '00406A':{ tag: '💰 收益長抱領息', cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' },
  '3324':  { tag: '🚨 破季線剔除 0%', cls: 'bg-red-500/20 text-red-400 border-red-500/50' },
  '6669':  { tag: '⚠️ 剔除同質 0%', cls: 'bg-red-500/20 text-red-400 border-red-500/50' }
};

const IS_PROD = window.location.hostname.includes('github.io');
const API_BASE = IS_PROD ? '.' : (import.meta.env.VITE_API_URL || "http://localhost:8000");
const RENDER_API_URL = "https://m0904103-github-io.onrender.com";

function App() {
  const [stocks, setStocks] = useState({ tw: [], us: [] });
  const [indices, setIndices] = useState({});
  const [taifexOi, setTaifexOi] = useState(-69847);
  const [loading, setLoading] = useState(true);
  const [selectedStock, setSelectedStock] = useState(null);
  const [historyData, setHistoryData] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [lastUpdated, setLastUpdated] = useState(new Date());
  const [dataLastUpdatedStr, setDataLastUpdatedStr] = useState("");
  const [dataAgeMinutes, setDataAgeMinutes] = useState(0);
  const [systemStatus, setSystemStatus] = useState("online");
  const [cloudStatus, setCloudStatus] = useState("connecting"); 
  const [activeMarket, setActiveMarket] = useState(() => {
    try {
      const twNow = new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Taipei' }));
      const mins = twNow.getHours() * 60 + twNow.getMinutes();
      return (mins >= 21 * 60 + 30 || mins <= 4 * 60) ? "us" : "tw";
    } catch (_) {
      return "tw";
    }
  });
  const [activeTab, setActiveTab] = useState("regular"); 
  const [selectedSector, setSelectedSector] = useState(null);
  const [activeQuickFilter, setActiveQuickFilter] = useState("all");
  const [activeMainTab, setActiveMainTab] = useState("algo");
  const [layer3Expanded, setLayer3Expanded] = useState(() => (typeof window !== 'undefined' ? window.innerWidth >= 768 : true));

  useEffect(() => {
    fetchData();
    checkCloudStatus();
    const interval = setInterval(fetchData, 30000);
    const cloudInterval = setInterval(checkCloudStatus, 60000);
    return () => {
      clearInterval(interval);
      clearInterval(cloudInterval);
    };
  }, []);

  const checkCloudStatus = async () => {
    try {
      await axios.get(`${RENDER_API_URL}/health`, { timeout: 5000 });
      setCloudStatus("online");
    } catch (e) {
      setCloudStatus("offline");
    }
  };

  const fetchData = async () => {
    setSystemStatus("connecting");
    try {
      const timestamp = new Date().getTime();
      const scanUrl = IS_PROD ? `${API_BASE}/scan_results.json?t=${timestamp}` : `${API_BASE}/scan`;

      const scanRes = await axios.get(scanUrl);

      let stockData = scanRes.data;
      // Calculate data age - handles both UTC ISO format ("2026-06-03T12:01:00Z") and legacy ("2026-06-03 12:01")
      if (stockData.last_updated) {
        const rawStr = String(stockData.last_updated).trim();
        let dataTime;
        if (rawStr.endsWith('Z') || /[+-]\d{2}:\d{2}$/.test(rawStr)) {
          dataTime = new Date(rawStr);
        } else {
          // script_run_at / last_updated 本身為台灣時間 (UTC+8)，補上 +08:00 避免被誤認 UTC 而重複加 8 小時
          dataTime = new Date(rawStr.replace(' ', 'T') + '+08:00');
        }
        const ageMs = new Date() - dataTime;
        const ageMin = Math.floor(ageMs / 60000);
        setDataAgeMinutes(ageMin);
        const displayStr = isNaN(dataTime.getTime())
          ? rawStr
          : dataTime.toLocaleString('zh-TW', { timeZone: 'Asia/Taipei', hour12: false });
        setDataLastUpdatedStr(displayStr);
      }
      if (stockData && stockData.stocks) {
        const tw = stockData.stocks.filter(s => s.market === 'tw');
        const us = stockData.stocks.filter(s => s.market === 'us');
        const oiAsOfVal = stockData.taifex_oi_as_of || stockData.quote_as_of || '';
        stockData = {
          tw,
          us,
          indices: stockData.indices,
          market_regime: stockData.market_regime,
          quant_advisor: stockData.quant_advisor,
          rsi_loop: stockData.rsi_loop,
          tri_resonance_summary: stockData.tri_resonance_summary,
          taifex_oi: stockData.taifex_oi,
          taifex_oi_as_of: oiAsOfVal,
          quote_as_of: stockData.quote_as_of || '',
          script_run_at: stockData.script_run_at || '',
        };
      } else if (!stockData || !stockData.tw) {
        // Fallback to prevent TypeError in render if data is corrupted
        stockData = { tw: [], us: [], indices: {} };
      }
      setStocks(stockData);
      setIndices(stockData.indices || {});
      setTaifexOi(scanRes.data.indices?.["外資台指淨未平倉 (口)"]?.close || scanRes.data.indices?.["外資台指期未平倉"]?.close || scanRes.data.taifex_oi || -89522);
      setLastUpdated(new Date());
      setSystemStatus("online");
    } catch (error) {
      setSystemStatus("offline");
    } finally {
      setLoading(false);
    }
  };

  const handleSelectStock = async (stock) => {
    if (stock.market && stock.market !== activeMarket) setActiveMarket(stock.market);
    setSelectedStock(stock);
    setTimeout(() => {
      const element = document.getElementById('trading-chart');
      if (element) element.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 100);

    try {
      const historyUrl = IS_PROD ? `${API_BASE}/assets/history_${stock.symbol}.json?t=${new Date().getTime()}` : `${API_BASE}/history/${stock.symbol}`;
      const res = await axios.get(historyUrl);
      setHistoryData(res.data || []);
    } catch (e) {
      setHistoryData([]);
    }
  };

  const handleSelectSector = (sectorName) => {
    if (!sectorName) { setSelectedSector(null); return; }
    const trimmedSector = sectorName.trim();
    setSelectedSector(trimmedSector);
    const currentMarketStocks = activeMarket === 'tw' ? stocks.tw : stocks.us;
    const hasInCurrent = currentMarketStocks.some(s => s.sector?.trim() === trimmedSector);
    if (!hasInCurrent) {
      const otherMarket = activeMarket === 'tw' ? 'us' : 'tw';
      const hasInOther = (otherMarket === 'tw' ? stocks.tw : stocks.us).some(s => s.sector?.trim() === trimmedSector);
      if (hasInOther) setActiveMarket(otherMarket);
    }
  };

  const renderWeatherStation = () => {
    const usVix = indices["US VIX (恐慌)"]?.close || indices["US VIX"]?.close || 14.97;
    const twVix = indices["台指 VIX (波動率)"]?.close || indices["台指VIX (波動率)"]?.close || 28.25;
    const retailSmall = indices["散戶小台多空比"]?.close || indices["小台散戶多空比"]?.close || 33.30;
    const putCall = indices["全市場 P/C Ratio"]?.close || indices["全市場Put/Call Ratio"]?.close || 64.46;
    const retailMicro = indices["微台散戶多空比"]?.close || indices["散戶微台多空比"]?.close || 47.57;
    
    let suggestedCash = indices.suggested_cash || 30;
    
    // Dynamic Cash Suggestion based on max VIX
    const maxVix = Math.max(usVix, twVix);
    if (maxVix > 25) suggestedCash = 50;
    if (maxVix > 35) suggestedCash = 70;

    let wisdom = "大格局看大勢，耐心等待屬於您的擊球區。";
    if (twVix > 35) wisdom = "【極端預警】台指 VIX 突破 38，這是一場生存遊戲。嚴格執行 70% 現金水位，保護救命錢。";

    // TAIFEX Alert Logic (方案 C：2026-12-17 3年實證升級，季線上 -50k 黃燈限半倉 / -70k 紅燈全鎖；季線下全鎖)
    let taifexAlertText = "🟢 方案C 綠燈：外資空單可控";
    let taifexAlertClass = "bg-green-600/20 text-green-400 border-green-500/30";
    if (taifexOi <= -70000) {
      taifexAlertText = "🔴 【方案C 紅燈全鎖】外資淨空突破 7 萬口！嚴禁追高！";
      taifexAlertClass = "bg-red-600/30 text-red-400 border-red-500/50 animate-pulse";
    } else if (taifexOi <= -50000) {
      taifexAlertText = "🟡 【方案C 黃燈限半倉】外資淨空 5～7 萬口（季線上減半操作）";
      taifexAlertClass = "bg-yellow-600/20 text-yellow-400 border-yellow-500/30";
    }

    return (
      <div className="space-y-4 mb-6">
        {/* Level 3: TAIFEX Weather Radar Banner */}
        <div className={`w-full p-3 sm:py-2.5 sm:px-4 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 sm:gap-4 font-black text-sm transition-all shadow-lg ${taifexAlertClass}`}>
          <div className="flex items-center gap-2 min-w-0">
            <ShieldCheck size={18} className="shrink-0 text-red-400" />
            <span className="truncate sm:whitespace-normal font-bold">
              阿村伯期貨防護罩：外資台指期未平倉{stocks?.taifex_oi_as_of ? `（截至 ${stocks.taifex_oi_as_of}）` : ''}
            </span>
          </div>
          <div className="flex items-center justify-between sm:justify-end gap-2 text-right shrink-0">
            <span className="text-xs opacity-75 sm:hidden font-normal">淨空單：</span>
            <span className="text-xl sm:text-2xl font-mono tracking-wider font-extrabold text-red-400 whitespace-nowrap drop-shadow">
              {taifexOi.toLocaleString()} 口
            </span>
          </div>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="glass rounded-2xl p-4 border-l-4 border-l-blue-400">
            <span className="text-[10px] font-black text-gray-500 uppercase tracking-widest">美國 VIX (CBOE ^VIX)</span>
            <div className="text-2xl font-black mt-1 flex items-center text-blue-400">
               {Number(usVix).toFixed(2)}
            </div>
          </div>
          <div className={`glass rounded-2xl p-4 border-l-4 ${twVix > 35 ? 'border-l-purple-600 bg-purple-600/5' : 'border-l-red-500'}`}>
            <span className="text-[10px] font-black text-gray-500 uppercase tracking-widest">台指 VIX (期交所 TAIFEX)</span>
            <div className="text-2xl font-black mt-1 flex items-center text-purple-500">
               {Number(twVix).toFixed(2)} {twVix > 35 && <span className="ml-2 text-[10px] font-bold text-red-500">極端恐慌</span>}
            </div>
          </div>
          <div className="glass rounded-2xl p-4 border-l-4 border-l-cyan-500">
            <span className="text-[10px] font-black text-gray-500 uppercase tracking-widest">散戶小台多空比</span>
            <div className={`text-2xl font-black mt-1 ${Number(retailSmall) < 0 ? 'text-green-400' : 'text-cyan-400'}`}>
              {Number(retailSmall) > 0 ? `+${retailSmall}` : retailSmall}%
            </div>
          </div>
          <div className="glass rounded-2xl p-4 border-l-4 border-l-orange-500">
            <span className="text-[10px] font-black text-gray-500 uppercase tracking-widest">全市場 P/C Ratio</span>
            <div className="text-2xl font-black mt-1 text-orange-400">{putCall}%</div>
          </div>
        </div>
        <div className="bg-white/5 p-4 rounded-2xl border border-white/10 italic text-sm text-gray-300">
          <Quote size={14} className="inline mr-2 text-yellow-500" /> {wisdom}
        </div>
      </div>
    );
  };

  const signalRank = { 'Strong Buy': 0, 'Buy': 1, 'Hold': 2, 'Sell': 3, 'Strong Sell': 4, 'Avoid': 5 };

  const allStocksCombined = useMemo(() => [...(stocks.tw || []), ...(stocks.us || [])], [stocks]);
  const globalSearchMatches = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return [];
    return allStocksCombined.filter(s =>
      (s.symbol && s.symbol.toLowerCase().includes(q)) ||
      (s.name && s.name.toLowerCase().includes(q)) ||
      (s.sector && s.sector.toLowerCase().includes(q))
    ).slice(0, 8);
  }, [allStocksCombined, searchTerm]);

  const currentMarketStocks = useMemo(() => {
    const base = (activeMarket === 'tw' ? stocks.tw : stocks.us) || [];
    const q = searchTerm.trim().toLowerCase();
    if (!q) return base;
    const hasInCurrent = base.some(s => s.symbol.toLowerCase().includes(q) || s.name.toLowerCase().includes(q));
    return hasInCurrent ? base : allStocksCombined;
  }, [activeMarket, stocks, searchTerm, allStocksCombined]);

  const quickFilterCounts = useMemo(() => {
    const counts = { all: currentMarketStocks.length, star5: 0, sweet: 0, foreign: 0, three_rates: 0, below_ma60: 0 };
    currentMarketStocks.forEach(s => {
      const close = Number(s.close || s.price || 0);
      const ma60 = Number(s.ma60 || s.plan?.sl || 0);
      const aboveMa60 = close >= ma60 && s.signal !== 'Avoid';
      const biasPct = ma60 > 0 ? ((close - ma60) / ma60) * 100 : -99;
      const winRateScore = calculateWinRateScore(s, indices).score;
      const btWr = Number(s.backtest?.win_rate ?? 0);
      const btTrades = Number(s.backtest?.trade_count ?? 0);
      const instOk = Boolean(s.chips?.foreign_buy);

      if (aboveMa60 && winRateScore >= 85 && btWr >= 65 && btTrades >= 5 && instOk) counts.star5++;
      if (aboveMa60 && biasPct >= 0.0 && biasPct <= 5.0) counts.sweet++;
      if (aboveMa60 && s.chips?.foreign_buy) counts.foreign++;
      if (aboveMa60 && s.fundamentals?.three_rates_rising) counts.three_rates++;
      if (close < ma60 || s.signal === 'Avoid') counts.below_ma60++;
    });
    return counts;
  }, [currentMarketStocks, indices]);

  const [sortMode, setSortMode] = useState('formal_winrate'); // 'formal_winrate' (正式預設不變) | 'shadow_expectancy' (一週影子對照)

  const calcShadowExpectancy = (s) => {
    const bt = s.backtest || {};
    const n = Number(bt.trade_count ?? 0);
    const totRet = bt.total_return != null ? Number(bt.total_return) : null;
    const isTw = s.market === 'tw' || String(s.symbol || '').endsWith('.TW') || String(s.symbol || '').endsWith('.TWO');
    const roundTripCostPct = isTw ? 0.471 : 0.20; // 嚴格對齊帳本：台股 0.0855%+0.3855%=0.471%，美股 0.10%*2=0.20%
    if (n <= 0 || totRet === null) {
      return { n, netExp: null, sufficient: false, costPct: roundTripCostPct };
    }
    const netExp = totRet / n - roundTripCostPct;
    return { n, netExp: Number(netExp.toFixed(2)), sufficient: n >= 30, costPct: roundTripCostPct };
  };

  const displayStocks = currentMarketStocks.filter(s => {
    const matchSearch = s.symbol.toLowerCase().includes(searchTerm.toLowerCase()) || s.name.includes(searchTerm);
    const matchSector = selectedSector ? s.sector === selectedSector : true;
    
    let matchFilter = true;
    const close = Number(s.close || s.price || 0);
    const ma60 = Number(s.ma60 || s.plan?.sl || 0);
    const aboveMa60 = close >= ma60 && s.signal !== 'Avoid';
    const biasPct = ma60 > 0 ? ((close - ma60) / ma60) * 100 : -99;
    const winRateScore = calculateWinRateScore(s, indices).score;
    const btWr = Number(s.backtest?.win_rate ?? 0);
    const btTrades = Number(s.backtest?.trade_count ?? 0);
    const instOk = Boolean(s.chips?.foreign_buy);

    if (activeQuickFilter === 'star5') matchFilter = aboveMa60 && winRateScore >= 85 && btWr >= 65 && btTrades >= 5 && instOk;
    else if (activeQuickFilter === 'sweet') matchFilter = aboveMa60 && biasPct >= 0.0 && biasPct <= 5.0;
    else if (activeQuickFilter === 'foreign') matchFilter = aboveMa60 && Boolean(s.chips?.foreign_buy);
    else if (activeQuickFilter === 'three_rates') matchFilter = aboveMa60 && Boolean(s.fundamentals?.three_rates_rising);
    else if (activeQuickFilter === 'below_ma60') matchFilter = close < ma60 || s.signal === 'Avoid';

    return searchTerm.trim() ? matchSearch : (matchSearch && matchSector && matchFilter);
  }).sort((a, b) => {
    if (sortMode === 'shadow_expectancy') {
      const exA = calcShadowExpectancy(a);
      const exB = calcShadowExpectancy(b);
      if (exA.sufficient !== exB.sufficient) return exB.sufficient ? 1 : -1;
      const valA = exA.netExp ?? -999;
      const valB = exB.netExp ?? -999;
      if (valB !== valA) return valB - valA;
    }
    const scoreA = calculateWinRateScore(a, indices).score;
    const scoreB = calculateWinRateScore(b, indices).score;
    const btWrA = a.backtest?.win_rate != null ? Number(a.backtest.win_rate) : 50.0;
    const btWrB = b.backtest?.win_rate != null ? Number(b.backtest.win_rate) : 50.0;

    // 0. Tier 0 Priority: Stocks triggering >=90 Score AND >=65% RSI Backtest Win Rate get #1 Top Priority!
    const isTopTriggerA = (scoreA >= 90 && btWrA >= 65) ? 1 : 0;
    const isTopTriggerB = (scoreB >= 90 && btWrB >= 65) ? 1 : 0;
    if (isTopTriggerB !== isTopTriggerA) return isTopTriggerB - isTopTriggerA;

    // 1. Dual-Factor Composite Score: TINs Score (50%) + RSI Backtest Win Rate (50%)
    const compositeA = scoreA * 0.5 + btWrA * 0.5;
    const compositeB = scoreB * 0.5 + btWrB * 0.5;

    // Prioritize composite score descending
    if (Math.abs(compositeB - compositeA) > 0.5) {
      return compositeB - compositeA;
    }

    // 2. Sort by signal strength (Strong Buy first)
    const rankDiff = (signalRank[a.signal] ?? 9) - (signalRank[b.signal] ?? 9);
    if (rankDiff !== 0) return rankDiff;

    // 3. Within same tier: prioritize stocks in -0.8%~5.0% sweet zone over overbought ones
    const biasA = a.ma60 > 0 ? ((a.close - a.ma60) / a.ma60) * 100 : -99;
    const biasB = b.ma60 > 0 ? ((b.close - b.ma60) / b.ma60) * 100 : -99;
    const inSweetA = biasA >= 0.0 && biasA <= 5.0 ? 1 : 0;
    const inSweetB = biasB >= 0.0 && biasB <= 5.0 ? 1 : 0;
    if (inSweetB !== inSweetA) return inSweetB - inSweetA;

    // 4. MA60 deviation ascending
    const deviationA = a.ma60 > 0 ? Math.abs((a.close - a.ma60) / a.ma60) : 999;
    const deviationB = b.ma60 > 0 ? Math.abs((b.close - b.ma60) / b.ma60) : 999;
    return deviationA - deviationB;
  });

  return (
    <div className="min-h-screen bg-[#0B0E11] text-gray-100 font-['Inter', 'Noto Sans TC', sans-serif]">
      {/* 🟢 數據新鮮度警衛 - 永遠清晰標示最後更新時間與即時分鐘數 */}
      {dataAgeMinutes > 120 ? (
        <div className="w-full bg-amber-900/90 text-amber-100 py-1.5 px-4 flex items-center justify-center gap-2 text-xs font-bold z-[100] sticky top-0 border-b border-amber-500/30">
          <AlertTriangle size={15} className="text-amber-400 shrink-0" />
          <span>⚠️ 數據最新同步時間：{dataLastUpdatedStr}（距今 {dataAgeMinutes} 分鐘前）</span>
        </div>
      ) : (
        <div className="w-full bg-emerald-800/90 text-emerald-100 py-1.5 px-4 flex items-center justify-center gap-2 text-xs font-bold z-[100] sticky top-0 border-b border-emerald-500/30">
          <span className="inline-block w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>🟢 雲端數據同步正常 — 最新更新時間：{dataLastUpdatedStr}（{dataAgeMinutes <= 0 ? '剛剛' : `${dataAgeMinutes} 分鐘前`}）</span>
        </div>
      )}
      <header className="px-4 md:px-8 py-4 border-b border-white/5 bg-[#0B0E11]/80 backdrop-blur-xl sticky top-0 z-50 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center space-x-3">
          <div className="bg-red-600 p-2 rounded-xl shadow-lg shadow-red-600/20">
            <ShieldCheck className="text-white" size={24} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg md:text-xl font-black tracking-tighter uppercase leading-none">正規軍量化交易終端</h1>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-black bg-amber-500/20 text-amber-300 border border-amber-500/40 tracking-wider">V4-Yen 雙師認證</span>
            </div>
            <span className="text-[9px] font-black text-red-500 uppercase tracking-widest opacity-80">Regular Army V4-Yen Command (11.2Y Big Data)</span>
          </div>
        </div>

        <div className="w-full lg:flex-1 max-w-md order-3 lg:order-none mt-2 lg:mt-0">
          <div className="relative group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 group-focus-within:text-red-500 transition-colors" size={16} />
            <input 
              type="text" 
              placeholder="搜尋代號或名稱 (如 2330、NVDA，按 Enter 直達圖表)..." 
              className="w-full bg-[#161A1E] border border-white/10 rounded-2xl py-2 pl-10 pr-10 text-sm focus:outline-none focus:border-red-500 transition-all font-bold text-white"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && globalSearchMatches.length > 0) {
                  handleSelectStock(globalSearchMatches[0]);
                }
              }}
            />
            {searchTerm && (
              <button 
                onClick={() => setSearchTerm("")}
                className="absolute right-3 top-1/2 -translate-y-1/2 p-1 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-all flex items-center justify-center cursor-pointer"
                title="一鍵清除搜尋"
              >
                <X size={14} />
              </button>
            )}

            {/* Instant Global Search Dropdown */}
            {searchTerm.trim() !== "" && (
              <div className="absolute left-0 right-0 top-full mt-2 bg-[#12161B] border border-red-500/40 rounded-2xl shadow-2xl overflow-hidden z-[200] max-h-96 overflow-y-auto">
                <div className="px-3 py-1.5 bg-red-950/40 border-b border-white/10 flex justify-between items-center text-[10px] text-amber-300 font-bold">
                  <span>🔍 跨市場即時搜尋結果 ({globalSearchMatches.length} 檔)</span>
                  <span>點選或按 Enter 直達 K 線診斷圖表 ↵</span>
                </div>
                {globalSearchMatches.length === 0 ? (
                  <div className="p-4 text-center text-xs text-gray-400">
                    找不到符合「{searchTerm}」的標的
                  </div>
                ) : (
                  globalSearchMatches.map((item) => {
                    const sc = calculateWinRateScore(item, indices).score;
                    return (
                      <div
                        key={item.symbol}
                        onClick={() => {
                          handleSelectStock(item);
                          setSearchTerm("");
                        }}
                        className="px-4 py-2.5 hover:bg-red-600/20 border-b border-white/5 last:border-0 flex items-center justify-between cursor-pointer transition-colors"
                      >
                        <div>
                          <div className="text-sm font-black text-white flex items-center gap-2">
                            <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-white/10 text-amber-300">
                              {item.market === 'tw' ? '🇹🇼 台股' : '🇺🇸 美股'}
                            </span>
                            <span>{item.symbol.replace(/\.TWO?$/, '')}</span>
                            <span className="text-gray-300">{item.name}</span>
                          </div>
                          <div className="text-[10px] text-gray-400 mt-0.5">
                            產業：{item.sector || '核心資產'} ｜ 季線 MA60：{item.ma60}
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-sm font-mono font-black text-emerald-400">
                            ${item.close}
                          </div>
                          <div className="text-[10px] font-bold text-amber-300">
                            TINs {sc}分 ({item.signal})
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center space-x-4">
          {/* Quick Links */}
          <div className="flex space-x-2">
            <a href="https://m0904103.github.io/youtube-stock-tracker/" target="_blank" rel="noopener noreferrer" className="flex items-center space-x-1 px-2 md:px-3 py-1.5 bg-[#161A1E] hover:bg-gray-800 border border-white/10 rounded-lg text-xs font-bold text-gray-300 transition-colors">
              <ExternalLink size={14} className="text-blue-400" />
              <span className="hidden sm:inline">YT 追蹤器</span>
              <span className="sm:hidden">YT</span>
            </a>
            <a href="https://m0904103.github.io/trump-advisory/" target="_blank" rel="noopener noreferrer" className="flex items-center space-x-1 px-2 md:px-3 py-1.5 bg-[#161A1E] hover:bg-gray-800 border border-white/10 rounded-lg text-xs font-bold text-gray-300 transition-colors">
              <ExternalLink size={14} className="text-red-400" />
              <span className="hidden sm:inline">川普顧問</span>
              <span className="sm:hidden">川普</span>
            </a>
          </div>

          {/* Cloud Signal Indicator */}
          <div className={`flex items-center space-x-2 px-3 py-1.5 rounded-full border transition-all ${
            cloudStatus === 'online' ? 'bg-green-500/10 border-green-500/30 text-green-400' :
            'bg-red-500/10 border-red-500/30 text-red-400'
          }`}>
            <div className={`w-2 h-2 rounded-full ${cloudStatus === 'online' ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
            <span className="text-[10px] font-black uppercase tracking-widest whitespace-nowrap">
              {cloudStatus === 'online' ? 'Render Cloud Active' : 'Local Backup Mode'}
            </span>
          </div>

          <div className="flex bg-[#161A1E] p-1 rounded-xl border border-white/5">
            <button onClick={() => setActiveMarket("tw")} className={`px-4 py-1.5 text-xs font-black rounded-lg ${activeMarket === 'tw' ? 'bg-red-600 text-white' : 'text-gray-500'}`}>TAIWAN</button>
            <button onClick={() => setActiveMarket("us")} className={`px-4 py-1.5 text-xs font-black rounded-lg ${activeMarket === 'us' ? 'bg-blue-600 text-white' : 'text-gray-500'}`}>USA</button>
          </div>
        </div>
      </header>

      <main className="p-4 md:p-8 max-w-[1600px] mx-auto w-full space-y-8">
        {/* 📱 三層資訊架構：首屏四卡片 + 持股警示 + 細節折疊控制 */}
        <MobileThreeLayerCommand
          stocks={stocks}
          indices={indices}
          taifexOi={taifexOi}
          screenMode={activeMarket}
          onChangeScreenMode={setActiveMarket}
          layer3Expanded={layer3Expanded}
          onToggleLayer3={() => setLayer3Expanded((v) => !v)}
        />

        {/* 🌤️ 第三層：全息大盤與期現貨籌碼雷達（手機預設折疊、桌面預設展開） */}
        {layer3Expanded && (
        <section id="weather-station" className="space-y-4">
          {renderWeatherStation()}
          <InstitutionalRadar indices={indices} taifexOi={taifexOi} oiAsOf={stocks?.taifex_oi_as_of} />
          <Gen31AcademicDashboard onSelectStock={handleSelectStock} stocks={stocks} activeMarket={activeMarket} />
        </section>
        )}

        {/* 🚨 2026 演算法升級直通推薦條 (動態大盤狀態與 Gen18 RSI 閉環) */}
        {(() => {
          const mr = stocks?.market_regime;
          const rsiInfo = stocks?.rsi_loop;
          const regimeLabel = mr?.label || '空頭流動性危機警戒';
          const regimeConf = mr?.confidence ?? 67.5;
          const cashLim = mr?.cash_pct ?? 60.0;
          const orbStr = mr?.orb_mode || '買進風險閘門鎖定 (0%)';
          const isBull = mr?.tone === 'emerald';
          const isWarn = mr?.tone === 'red' || !mr;
          const bannerBg = isBull
            ? 'from-emerald-950/90 via-[#101C18] to-teal-950/90 border-emerald-500/50'
            : isWarn
              ? 'from-red-950/90 via-[#1C1217] to-amber-950/90 border-red-500/50'
              : 'from-blue-950/90 via-[#121821] to-amber-950/80 border-blue-500/50';
          return (
            <div 
              onClick={() => setActiveMainTab("algo")}
              className={`w-full p-4 rounded-2xl bg-gradient-to-r ${bannerBg} hover:border-amber-400/80 transition-all cursor-pointer shadow-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 group border`}
            >
              <div className="flex items-center gap-3">
                <div className={`p-2.5 rounded-xl ${isBull ? 'bg-emerald-600/30 text-emerald-400' : 'bg-red-600/30 text-red-400'} group-hover:scale-110 transition-transform shrink-0`}>
                  <Cpu size={22} className="text-amber-300 animate-pulse" />
                </div>
                <div>
                  <div className="text-sm font-black text-amber-300 flex items-center gap-2 flex-wrap">
                    <span>
                      {isBull ? '🟢' : '🚨'}【Gen {rsiInfo?.gen_version || 18} RSI 閉環實戰】當前市場狀態：{regimeLabel} ({regimeConf}% 置信度)
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] bg-emerald-600 text-white font-mono">
                      Gen{rsiInfo?.gen_version || 18}-RSI
                    </span>
                  </div>
                  <p className="text-xs text-gray-300 mt-1">
                    早盤 ORB：{orbStr} ｜ 現金下限 {cashLim.toFixed(1)}% ｜ 台股站上季線 {mr?.tw_breadth_60ma ?? '--'}%
                    {rsiInfo ? ` ｜ 帳本累計 ${rsiInfo.total_logged} 檔追蹤` : ''}。點此查看「動態風險平價」最新推薦配比 👉
                  </p>
                </div>
              </div>
              <div className="flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-red-600 to-amber-600 text-white text-xs font-black group-hover:from-red-500 group-hover:to-amber-500 transition-all shrink-0 shadow-lg shadow-red-600/30">
                <span>查看 2027 推薦參考</span>
                <ArrowRight size={14} />
              </div>
            </div>
          );
        })()}
        {/* 📡 Gen27 雙師三週期多空共振溫度計 (阿村伯 週/日/60分K × 顏老師尾盤確認) */}
        {(() => {
          const tri = stocks?.tri_resonance_summary;
          if (!tri) return null;
          const twBull = (tri.tw?.tri_bull || 0) + (tri.tw?.dual_bull || 0);
          const twBear = (tri.tw?.tri_bear || 0) + (tri.tw?.dual_bear || 0);
          const usBull = (tri.us?.tri_bull || 0) + (tri.us?.dual_bull || 0);
          const usBear = (tri.us?.tri_bear || 0) + (tri.us?.dual_bear || 0);
          const isBearDom = (twBear + usBear) > (twBull + usBull) * 2;
          return (
            <div className={`w-full p-4 rounded-2xl border shadow-xl ${isBearDom ? 'bg-[#171119]/95 border-rose-500/40' : 'bg-[#10191C]/95 border-cyan-500/40'}`}>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-black text-cyan-300">
                    📡 【Gen27 雙師三週期共振溫度計】週 K × 日 K × 60 分 K
                  </span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-cyan-500/20 text-cyan-300 border border-cyan-500/40">
                    阿村伯音叉共振 × 顏老師 13:15 尾盤確認
                  </span>
                </div>
                <span className="text-[11px] text-gray-400 font-mono">
                  掃描時間：{tri.updated_at || '--'}
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-black/30 border border-white/10">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="font-bold text-gray-200">🇹🇼 台股三週期共振比</span>
                    <span className="font-mono font-black">
                      <span className="text-emerald-400">多頭 {twBull} 檔</span>
                      <span className="text-gray-500 mx-1.5">vs</span>
                      <span className="text-rose-400">空頭 {twBear} 檔</span>
                    </span>
                  </div>
                  <div className="text-[11px] text-gray-400">
                    🟢 多頭共振：{tri.tw?.bull_list?.length ? tri.tw.bull_list.slice(0, 5).map(x => `${x.symbol.replace('.TW','')} ${x.name}`).join('、') : '目前 0 檔（全面防禦）'}
                  </div>
                  <div className="text-[11px] text-rose-300/80 mt-1 truncate">
                    🔴 空頭防雷（禁買）：{tri.tw?.bear_list?.length ? tri.tw.bear_list.slice(0, 6).map(x => `${x.symbol.replace('.TW','')} ${x.name}`).join('、') : '無'}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-black/30 border border-white/10">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="font-bold text-gray-200">🇺🇸 美股三週期共振比</span>
                    <span className="font-mono font-black">
                      <span className="text-emerald-400">多頭 {usBull} 檔</span>
                      <span className="text-gray-500 mx-1.5">vs</span>
                      <span className="text-rose-400">空頭 {usBear} 檔</span>
                    </span>
                  </div>
                  <div className="text-[11px] text-gray-400">
                    🟢 多頭共振：{tri.us?.bull_list?.length ? tri.us.bull_list.slice(0, 5).map(x => `${x.symbol}`).join('、') : '目前 0 檔（全面防禦）'}
                  </div>
                  <div className="text-[11px] text-rose-300/80 mt-1 truncate">
                    🔴 空頭防雷（禁買）：{tri.us?.bear_list?.length ? tri.us.bear_list.slice(0, 6).map(x => `${x.symbol}`).join('、') : '無'}
                  </div>
                </div>
              </div>
              <div className="mt-2.5 text-[11px] text-amber-300/90 flex items-center gap-1.5">
                <span>🛡️ 雙師鐵律：凡「週K＋日K 雙空頭共振」系統一票否決禁買；60 分 K 僅作確認燈號，波段進場仍嚴守顏老師 13:15 尾盤確認與買進日低點停損！</span>
              </div>
            </div>
          );
        })()}
        
        {/* 🧭 雙師戰略指揮中心導覽列 */}
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="text-red-500" size={18} />
              <h2 className="text-sm font-black text-gray-300 uppercase tracking-widest">
                雙師戰略指揮中心 <span className="text-[10px] text-gray-500 font-normal ml-2">Yen & Tsun Master Control</span>
              </h2>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 p-1.5 bg-[#161A1E] rounded-2xl border border-white/10">
            <button
              onClick={() => setActiveMainTab("algo")}
              className={`px-3.5 py-2 rounded-xl text-xs font-black transition-all flex items-center gap-1.5 cursor-pointer ${
                activeMainTab === 'algo' ? 'bg-gradient-to-r from-red-600 to-amber-600 text-white shadow-lg shadow-red-600/40 ring-1 ring-amber-400/50' : 'text-amber-400 bg-amber-500/10 hover:bg-amber-500/20'
              }`}
            >
              <Cpu size={14} className="text-amber-300" /> 🤖 2027 演算法推薦
              <span className="px-1.5 py-0.2 rounded-full text-[9px] bg-red-500 text-white font-black">NEW</span>
            </button>
            <button
              onClick={() => setActiveMainTab("map")}
              className={`px-3.5 py-2 rounded-xl text-xs font-black transition-all flex items-center gap-1.5 cursor-pointer ${
                activeMainTab === 'map' ? 'bg-red-600 text-white shadow-lg shadow-red-600/30' : 'text-gray-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Globe size={14} /> 🗺️ 美台產業地圖
            </button>
            <button
              onClick={() => setActiveMainTab("board")}
              className={`px-3.5 py-2 rounded-xl text-xs font-black transition-all flex items-center gap-1.5 cursor-pointer ${
                activeMainTab === 'board' ? 'bg-red-600 text-white shadow-lg shadow-red-600/30' : 'text-gray-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <LayoutDashboard size={14} /> 🎯 戰略特攻板
            </button>
            <button
              onClick={() => setActiveMainTab("retirement")}
              className={`px-3.5 py-2 rounded-xl text-xs font-black transition-all flex items-center gap-1.5 cursor-pointer ${
                activeMainTab === 'retirement' ? 'bg-emerald-600 text-white shadow-lg shadow-emerald-600/30' : 'text-gray-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Heart size={14} /> 🌾 退休核心防禦池
            </button>
            <button
              onClick={() => setActiveMainTab("calendar")}
              className={`px-3.5 py-2 rounded-xl text-xs font-black transition-all flex items-center gap-1.5 cursor-pointer ${
                activeMainTab === 'calendar' ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/30' : 'text-gray-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Calendar size={14} /> 📅 20年季節大數據
            </button>
            <button
              onClick={() => setActiveMainTab("key_price")}
              className={`px-3.5 py-2 rounded-xl text-xs font-black transition-all flex items-center gap-1.5 cursor-pointer ${
                activeMainTab === 'key_price' ? 'bg-amber-600 text-white shadow-lg shadow-amber-600/30' : 'text-gray-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Target size={14} /> 🧮 開盤關鍵價試算
            </button>
          </div>

          {/* Tab Views */}
          {activeMainTab === 'algo' && layer3Expanded && (
            <div className="space-y-6">
              <Gen35CoreSatellitePanel onSelectStock={handleSelectStock} stocks={stocks} />
              <AIQuantAdvisor onSelectStock={handleSelectStock} stocks={stocks} activeMarket={activeMarket} />
            </div>
          )}

          {activeMainTab === 'map' && (
            <SectorStrategyMap stocks={stocks} onSelectStock={handleSelectStock} />
          )}

          {activeMainTab === 'board' && (
            <div>
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-black text-gray-400 uppercase tracking-widest flex items-center">
                  <LayoutDashboard size={16} className="mr-2" /> 戰略特攻板
                  <span className="ml-3 px-2 py-0.5 bg-red-600/20 text-red-400 rounded-md text-[10px]">
                    鎖定至 2026 年 8 月底
                  </span>
                </h2>
              </div>
              <StrategyBoard 
                onSelectStock={handleSelectStock} 
                stocks={activeMarket === 'tw' ? stocks.tw : stocks.us} 
              />
            </div>
          )}

          {activeMainTab === 'retirement' && (
            <RetirementCorePortfolio onSelectStock={handleSelectStock} />
          )}

          {activeMainTab === 'calendar' && (
            <SeasonalityCalendar />
          )}

          {activeMainTab === 'key_price' && (
            <KeyPriceCalculator selectedStock={selectedStock} />
          )}
        </section>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          <aside className="lg:col-span-4 glass rounded-3xl overflow-hidden border border-white/5 h-[600px] flex flex-col">
             <div className="p-4 bg-[#161A1E] border-b border-white/5 space-y-3">
                <div className="flex justify-between items-center gap-2 flex-wrap">
                  <span className="text-xs font-black text-gray-400 uppercase tracking-widest">市場診斷名單</span>
                  <span className="text-[10px] text-gray-500 font-mono">
                    資料日期：{stocks?.quote_as_of || '--'} · 同步 {dataLastUpdatedStr || lastUpdated.toLocaleTimeString('zh-TW', { hour12: false })}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-1.5 text-[10px]">
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => setSortMode('formal_winrate')}
                      className={`px-2 py-0.5 rounded font-bold border transition-all ${sortMode === 'formal_winrate' ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' : 'bg-white/5 text-gray-400 border-white/10'}`}
                    >
                      正式：勝率排序
                    </button>
                    <button
                      type="button"
                      onClick={() => setSortMode('shadow_expectancy')}
                      className={`px-2 py-0.5 rounded font-bold border transition-all ${sortMode === 'shadow_expectancy' ? 'bg-amber-500/20 text-amber-300 border-amber-500/40' : 'bg-white/5 text-gray-400 border-white/10'}`}
                    >
                      影子：扣成本期望值（樣本≥30）
                    </button>
                  </div>
                  <span className="text-gray-500 hidden sm:inline">影子並列一週</span>
                </div>
                {/* ⚡ Quick Filter Chips */}
                <QuickFilterBar 
                  activeFilter={activeQuickFilter} 
                  onSelectFilter={setActiveQuickFilter} 
                  counts={quickFilterCounts} 
                />
             </div>
             <div className="flex-1 overflow-y-auto p-2 space-y-2">
                {displayStocks.length === 0 ? (
                  <div className="my-6 mx-2 p-6 rounded-2xl bg-[#161A1E]/90 border border-white/10 text-center space-y-3 shadow-lg">
                    <div className="text-3xl animate-bounce">🛡️</div>
                    <div className="text-base font-black text-amber-400">
                      {activeQuickFilter === 'star5' ? '【 🏆 目前無符合 5 星高勝率之標的 】' : '【 目前無符合此篩選條件之標的 】'}
                    </div>
                    <p className="text-xs text-gray-400 leading-relaxed max-w-xs mx-auto">
                      {activeQuickFilter === 'star5' 
                        ? '這代表當前市場處於多空震盪整理期，系統嚴格風控中（無個股達 85 分頂級追擊標準），網頁運作一切正常！' 
                        : '當前市場無符合此特定技術面之股票，建議點選下方按鈕查看全部 138 檔標的。'}
                    </p>
                    <div className="pt-2">
                      <button 
                        onClick={() => setActiveQuickFilter('all')} 
                        className="px-4 py-2 rounded-xl bg-gradient-to-r from-red-600/30 to-amber-600/30 hover:from-red-600/50 hover:to-amber-600/50 text-amber-300 text-xs font-black border border-amber-500/40 transition-all cursor-pointer shadow-md"
                      >
                        ⚡ 一鍵切換回「全部標的」
                      </button>
                    </div>
                  </div>
                ) : (
                  displayStocks.map(stock => (
                    <div key={stock.symbol} onClick={() => handleSelectStock(stock)} className={`p-3 rounded-2xl cursor-pointer transition-all border ${selectedStock?.symbol === stock.symbol ? 'bg-red-600/10 border-red-600/30' : 'bg-white/5 border-transparent hover:border-white/10'}`}>
                      <div className="flex justify-between items-start">
                        <div className="flex flex-col">
                          <div className="font-black flex items-center gap-2 flex-wrap">
                            <span>{stock.symbol.replace(/\.TWO?$/, '')} {stock.name}</span>
                            {stock.esg_elite && <span className="px-1.5 py-0.5 rounded text-[9px] bg-esg-gold/20 text-esg-gold border border-esg-gold/30 tracking-widest">🌱 ESG護城河</span>}
                            {(() => {
                              const liveCross = stocks?.quant_advisor?.cross || [];
                              const liveUs = stocks?.quant_advisor?.us || [];
                              const matchedErc = [...liveCross, ...liveUs].find(r => r.symbol === stock.symbol);
                              const w = matchedErc?.weightPct || stock.erc_weight || 0;
                              if (w > 0 && stock.signal !== 'Avoid') {
                                return (
                                  <span className="px-1.5 py-0.5 rounded text-[9px] font-black border bg-emerald-500/20 text-emerald-300 border-emerald-500/40">
                                    ⭐ Gen{stocks?.rsi_loop?.gen_version || 23}配置 {w}%
                                  </span>
                                );
                              }
                              return null;
                            })()}
                            {stock.signal?.includes('Buy') && stock.auto_order?.key_price > 0 && (
                              stock.auto_order.gate_status === 'WAIT_PULLBACK_MA60' ? (
                                <span className="px-1.5 py-0.5 rounded text-[9px] font-bold border bg-amber-500/25 text-amber-200 border-amber-400/50">
                                  {stock.auto_order.gate_label || `🟡 初穿季線勿追高 (待回測季線 ${stock.auto_order.sl_price})`}
                                </span>
                              ) : stock.auto_order.above_key_price ? (
                                <span className="px-1.5 py-0.5 rounded text-[9px] font-black border bg-cyan-500/20 text-cyan-300 border-cyan-500/40">
                                  🟢 三閘全過 (已站上關鍵價 {stock.auto_order.key_price})
                                </span>
                              ) : (
                                <span className="px-1.5 py-0.5 rounded text-[9px] font-bold border bg-amber-500/20 text-amber-300 border-amber-500/40">
                                  🟡 二閘待命 (待破關鍵價 {stock.auto_order.key_price})
                                </span>
                              )
                            )}
                          </div>
                          <div className="flex flex-wrap gap-1 mt-1">
                            {activeMarket === 'tw' ? (
                              <>
                                {stock.fundamentals?.three_rates_rising && (
                                  <span className="text-[9px] px-1.5 py-0.5 rounded bg-green-500/20 text-green-400 border border-green-500/30">
                                    🟢 三率三升{stock.fundamentals?.rev_yoy != null ? ` (YoY ${stock.fundamentals.rev_yoy > 0 ? '+' : ''}${Number(stock.fundamentals.rev_yoy).toFixed(0)}%)` : ''}
                                  </span>
                                )}
                                {stock.chips?.foreign_buy && (
                                  <span className="text-[9px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-500/30">
                                    🔵 {stock.chips?.inst_streak >= 2 ? `連買${stock.chips.inst_streak}日` : '5日買超'}
                                    {stock.chips?.inst_5d_lots != null
                                      ? ` (${stock.chips.inst_5d_lots > 0 ? '+' : ''}${Math.round(stock.chips.inst_5d_lots)}張${stock.chips?.inst_5d_amount_m >= 50 ? `/${(stock.chips.inst_5d_amount_m / 100).toFixed(1)}億` : ''})`
                                      : stock.chips?.total_inst_lots != null
                                        ? ` (${stock.chips.total_inst_lots > 0 ? '+' : ''}${Math.round(stock.chips.total_inst_lots)}張)`
                                        : ''}
                                  </span>
                                )}
                                {stock.chips?.margin_surge && (
                                  <span className="text-[9px] px-1.5 py-0.5 rounded bg-red-500/20 text-red-400 border border-red-500/30">
                                    🚨 資增法人賣
                                  </span>
                                )}
                                {stock.chips?.tdcc_1000_pct != null && Number(stock.chips.tdcc_1000_pct) >= 60 && (
                                  <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                                    🐋 千張大戶 {Number(stock.chips.tdcc_1000_pct).toFixed(0)}%
                                  </span>
                                )}
                                {stock.psc_live?.out_in_ratio >= 1.15 && (
                                  <span className="text-[9px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30">
                                    🔥 金銀島外盤 {Number(stock.psc_live.out_in_ratio).toFixed(2)}x
                                  </span>
                                )}
                                {stock.technicals?.bb_lower_touch && <span className="text-[9px] px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-400 border border-purple-500/30">🔴 布林觸底</span>}
                              </>
                            ) : (
                              <>
                                {stock.chips?.foreign_buy && (
                                  <span className="text-[9px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-500/30">
                                    💵 機構吃貨 (CMF {stock.technicals?.cmf_20 >= 0 ? '+' : ''}{Number(stock.technicals?.cmf_20 ?? 0).toFixed(2)} / 量比 {Number(stock.technicals?.up_down_vol_ratio ?? 1).toFixed(2)}x)
                                  </span>
                                )}
                              </>
                            )}
                          </div>
                          {/* Level 2 & 3: V4-Yen, Gap, K-Line, and Volume Surge Badges */}
                          <div className="flex flex-wrap gap-1 mt-1">
                            {stock.technicals?.v4_trigger && <span className="text-[9px] px-1.5 py-0.5 rounded bg-red-500/30 text-red-300 border border-red-400/50 tracking-wider font-black">🚨 V4-Yen狙擊</span>}
                            {stock.technicals?.v4_watch && !stock.technicals?.v4_trigger && <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/25 text-amber-300 border border-amber-400/40 tracking-wider font-bold">👀 V4-Yen候選</span>}
                            {stock.vol_surge && <span className="text-[9px] px-1.5 py-0.5 rounded bg-orange-500/20 text-orange-400 border border-orange-500/30 tracking-widest font-bold">🌊 爆量突破</span>}
                            {stock.gap_up && <span className="text-[9px] px-1.5 py-0.5 rounded bg-yellow-500/20 text-yellow-400 border border-yellow-500/30 tracking-widest font-bold">🚀 向上缺口</span>}
                            {stock.k_pattern === 'Engulfing' && <span className="text-[9px] px-1.5 py-0.5 rounded bg-green-500/20 text-green-400 border border-green-500/30 tracking-widest font-bold">🔄 吞噬反轉</span>}
                            {stock.k_pattern === 'Harami' && <span className="text-[9px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-400 border border-blue-500/30 tracking-widest font-bold">🤰 母子醞釀</span>}
                          </div>
                          {/* Pattern badges for all markets */}
                          {(() => {
                            const pat = stock.patterns || {};
                            const badges = [];
                            if (pat.triple_bottom) badges.push({ label: '🏔️ 三重底', cls: 'bg-orange-500/20 text-orange-300 border-orange-500/30' });
                            if (pat.w_bottom) badges.push({ label: '〰️ W底', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30' });
                            if (pat.abc_wave?.pattern_en === 'ABC_BOTTOM') badges.push({ label: '🔄 ABC底完成', cls: 'bg-violet-500/20 text-violet-300 border-violet-500/30' });
                            if (pat.abc_wave?.pattern_en === 'ABC_FALLING') badges.push({ label: '⚠️ C波下跌', cls: 'bg-red-500/20 text-red-400 border-red-500/30' });
                            return badges.length > 0 ? (
                              <div className="flex flex-wrap gap-1 mt-1">
                                {badges.map(b => <span key={b.label} className={`text-[9px] px-1.5 py-0.5 rounded border ${b.cls}`}>{b.label}</span>)}
                              </div>
                            ) : null;
                          })()}
                         </div>
                         <div className="flex flex-col items-end gap-1 shrink-0">
                            <span className={`px-2 py-0.5 rounded-lg text-[10px] font-black ${
                              stock.signal === 'Strong Buy'
                                ? 'bg-emerald-500/25 text-emerald-300 border border-emerald-400/50 shadow-sm shadow-emerald-500/20'
                                : stock.signal === 'Buy'
                                  ? 'bg-red-600/20 text-red-400 border border-red-500/30'
                                  : stock.signal === 'Avoid'
                                    ? 'bg-red-950/40 text-red-500/70 border border-red-900/40'
                                    : 'bg-gray-800 text-gray-400'
                            }`}>{stock.signal}</span>
                            <span className="text-[10px] font-mono font-bold text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/30">
                              勝率 {stock.backtest?.win_rate != null ? `${stock.backtest.win_rate}%（${stock.backtest?.trade_count ?? 0}次）` : '65%'}
                            </span>
                            {(() => {
                              const ex = calcShadowExpectancy(stock);
                              const mrSide = stocks?.market_regime;
                              const isTwCard = stock.market === 'tw' || String(stock.symbol || '').endsWith('.TW') || String(stock.symbol || '').endsWith('.TWO');
                              const isTwLockedSide = Boolean(mrSide?.code === 'BEAR_LIQUIDITY_CRISIS' || mrSide?.taiex_above_ma60 === false || (typeof mrSide?.foreign_oi === 'number' && mrSide.foreign_oi <= -70000));
                              // 灰化拆台美：美股卡不因台指期紅燈灰化，僅看自身季線
                              const cardGray = isTwCard ? isTwLockedSide : (Number(stock.close || stock.price || 0) < Number(stock.ma60 || 0));
                              if (!ex.sufficient) {
                                return (
                                  <span
                                    title={`扣成本單筆期望值 ${ex.netExp !== null ? `${ex.netExp}%` : '--'}（扣來回成本 ${ex.costPct}%｜截至 ${stocks?.quote_as_of || '--'}），樣本 ${ex.n} < 30 次不進影子前段`}
                                    className={`text-[9px] font-mono px-1.5 py-0.5 rounded border border-gray-600/40 text-gray-400 bg-gray-800/40 ${cardGray ? 'grayscale' : ''}`}
                                  >
                                    影子：樣本不足({ex.n}次){ex.netExp !== null ? ` ${ex.netExp >= 0 ? '+' : ''}${ex.netExp}%` : ''}
                                  </span>
                                );
                              }
                              return (
                                <span
                                  title={`扣來回成本 ${ex.costPct}%｜樣本 ${ex.n} 次｜截至 ${stocks?.quote_as_of || '--'}`}
                                  className={`text-[9px] font-mono font-bold px-1.5 py-0.5 rounded border ${cardGray ? 'grayscale opacity-70 border-gray-500/40 text-gray-300 bg-gray-800/50' : ex.netExp >= 0 ? 'border-amber-500/40 text-amber-300 bg-amber-500/15' : 'border-rose-500/40 text-rose-300 bg-rose-500/10'}`}
                                >
                                  影子期望 {ex.netExp >= 0 ? '+' : ''}{ex.netExp}%（{ex.n}次）{isTwCard && isTwLockedSide ? ' · 僅觀察' : ''}
                                </span>
                              );
                            })()}
                          </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
           </aside>

          <section id="trading-chart" className="lg:col-span-8 space-y-6">
            {selectedStock ? (
              <div className="glass rounded-3xl p-6 border border-white/5 space-y-6">
                 <div className="flex justify-between items-start">
                    <div>
                      <div className="flex items-center gap-3 flex-wrap">
                        <h2 className="text-3xl font-black tracking-tighter">{selectedStock.symbol.replace(/\.TWO?$/, '')} {selectedStock.name}</h2>
                        {selectedStock.esg_elite && <span className="px-2 py-1 rounded text-xs font-black bg-esg-gold/20 text-esg-gold border border-esg-gold/30 tracking-widest">🌱 ESG護城河</span>}
                        <span className="px-2.5 py-1 rounded-lg text-xs font-mono font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 flex items-center gap-1">
                          📊 歷史回測勝率: {selectedStock.backtest?.win_rate != null ? `${selectedStock.backtest.win_rate}%` : '65.0%'}
                          <span className="text-emerald-300/60 ml-1">| 總報酬: {(selectedStock.backtest?.total_return ?? 25.4) >= 0 ? `+${selectedStock.backtest?.total_return ?? 25.4}%` : `${selectedStock.backtest?.total_return}%`}</span>
                        </span>
                      </div>
                      <p className="text-sm text-gray-400 font-bold mt-1">{selectedStock.tactic}</p>
                    </div>
                    <div className="text-right">
                      <span className="text-xs text-gray-500 font-black uppercase">目前股價</span>
                      <div className="text-3xl font-mono font-bold">${selectedStock.close || selectedStock.price || 0}</div>
                    </div>
                 </div>
                 <div className="h-[400px] w-full rounded-2xl overflow-hidden">
                    {historyData && historyData.length > 0 ? (
                      <TradingChart 
                        data={historyData} 
                        symbol={selectedStock.symbol.replace(/\.TWO?$/, '')} 
                        buyPrice={selectedStock.plan?.entry}
                        stopLoss={selectedStock.plan?.sl}
                        takeProfit={selectedStock.plan?.tp}
                        currentPrice={selectedStock.close}
                        stock={selectedStock}
                      />
                    ) : (
                      <div className="w-full h-full bg-[#161A1E] border border-white/5 flex items-center justify-center text-gray-500 italic">
                        [ 圖表載入中... 正在獲取 {selectedStock.symbol.replace(/\.TWO?$/, '')} 的歷史數據 ]
                      </div>
                    )}
                 </div>

                 {/* 🚨 Pattern Warning Card (e.g. C-Wave Fall Alert) */}
                 <PatternWarningCard stock={selectedStock} />

                 {/* 🛡️ 雙師雙層停損風控守衛 (阿村伯 5/10MA + 顏老師 60MA) */}
                 <DualStopLossGuard selectedStock={selectedStock} stocks={currentMarketStocks} />

                 {/* 🧮 阿村伯開盤關鍵價即時試算 */}
                 <KeyPriceCalculator selectedStock={selectedStock} />

                 {/* 📊 TINs Win-Rate & Risk Scorecard */}
                 <WinRateScorecard stock={selectedStock} globalIndices={indices} />

                 {/* 🧮 Kelly Criterion Position Sizing Calculator */}
                 <KellyCalculator stock={selectedStock} globalIndices={indices} />

                 {/* 📐 Fibonacci Retracement Levels Calculator */}
                 <FibonacciLevels stock={selectedStock} historyData={historyData} />

                 {/* ⚖️ Relative Strength Comparison vs Market */}
                 <ComparativeChart stock={selectedStock} globalIndices={indices} />
                 
                 {/* Pattern Analysis Card */}
                  {selectedStock?.patterns && Object.keys(selectedStock.patterns || {}).filter(k => k !== 'summary').length > 0 && (
                    <div className="bg-[#1a1f25] border border-white/5 rounded-2xl p-4">
                      <div className="text-xs font-black text-gray-400 uppercase tracking-widest mb-3">🧠 阿村伯型態診斷</div>
                      <div className="flex flex-wrap gap-3">
                        {selectedStock.patterns.triple_bottom && (
                          <div className="flex-1 min-w-[180px] bg-orange-500/10 border border-orange-500/20 rounded-xl p-3">
                            <div className="text-orange-300 font-black text-sm mb-1">🏔️ 三重底</div>
                            <div className="text-xs text-gray-400 space-y-0.5">
                              <div>頸線壓力：<span className="text-white font-bold">${selectedStock.patterns.triple_bottom.neckline}</span></div>
                              <div>強力支撐：<span className="text-green-400 font-bold">${selectedStock.patterns.triple_bottom.support}</span></div>
                              <div>突破目標：<span className="text-orange-300 font-bold">${selectedStock.patterns.triple_bottom.target}</span></div>
                              <div className={`mt-1 font-black ${selectedStock.patterns.triple_bottom.strength === 'strong' ? 'text-green-400' : 'text-yellow-400'}`}>
                                {selectedStock.patterns.triple_bottom.strength === 'strong' ? '✅ 已突破頸線' : '🟡 型態形成中'}
                              </div>
                            </div>
                          </div>
                        )}
                        {selectedStock.patterns.w_bottom && (
                          <div className="flex-1 min-w-[180px] bg-cyan-500/10 border border-cyan-500/20 rounded-xl p-3">
                            <div className="text-cyan-300 font-black text-sm mb-1">〰️ W底（雙底）</div>
                            <div className="text-xs text-gray-400 space-y-0.5">
                              <div>頸線壓力：<span className="text-white font-bold">${selectedStock.patterns.w_bottom.neckline}</span></div>
                              <div>強力支撐：<span className="text-green-400 font-bold">${selectedStock.patterns.w_bottom.support}</span></div>
                              <div>突破目標：<span className="text-cyan-300 font-bold">${selectedStock.patterns.w_bottom.target}</span></div>
                              <div className={`mt-1 font-black ${selectedStock.patterns.w_bottom.strength === 'strong' ? 'text-green-400' : 'text-yellow-400'}`}>
                                {selectedStock.patterns.w_bottom.strength === 'strong' ? '✅ 已突破頸線' : '🟡 型態形成中'}
                              </div>
                            </div>
                          </div>
                        )}
                        {selectedStock.patterns.abc_wave && (
                          <div className={`flex-1 min-w-[180px] border rounded-xl p-3 ${
                            selectedStock.patterns.abc_wave.pattern_en === 'ABC_FALLING'
                              ? 'bg-red-500/10 border-red-500/20'
                              : 'bg-violet-500/10 border-violet-500/20'
                          }`}>
                            <div className={`font-black text-sm mb-1 ${selectedStock.patterns.abc_wave.pattern_en === 'ABC_FALLING' ? 'text-red-400' : 'text-violet-300'}`}>
                              {selectedStock.patterns.abc_wave.pattern_en === 'ABC_FALLING' ? '⚠️ ABC下跌中（C波）' : '🔄 ABC底部完成'}
                            </div>
                            <div className="text-xs text-gray-400 space-y-0.5">
                              <div>A波頂：<span className="text-white font-bold">${selectedStock.patterns.abc_wave.wave_top}</span></div>
                              <div>A波跌幅：<span className="text-red-400 font-bold">{selectedStock.patterns.abc_wave.a_drop_pct}%</span></div>
                              <div>B波反彈：<span className="text-yellow-400 font-bold">{selectedStock.patterns.abc_wave.b_rebound_pct}%</span></div>
                              {selectedStock.patterns.abc_wave.fib_target_618 && <div>費氏目標(0.618)：<span className="text-violet-300 font-bold">${selectedStock.patterns.abc_wave.fib_target_618}</span></div>}
                              {selectedStock.patterns.abc_wave.warning && <div className="text-red-400 font-black mt-1">{selectedStock.patterns.abc_wave.warning}</div>}
                            </div>
                          </div>
                        )}
                        {selectedStock.patterns.summary && (
                          <div className="w-full bg-white/5 border border-white/10 rounded-xl p-3 flex items-center justify-between">
                            <div>
                              <div className="text-sm font-black">{selectedStock.patterns.summary.verdict}</div>
                              <div className="text-xs text-gray-400 mt-0.5">偵測訊號：{selectedStock.patterns.summary.signals.join('、')}</div>
                            </div>
                            <div className="text-2xl font-black text-white/30">#{selectedStock.patterns.summary.score}</div>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                 {/* Restore Checklist containing the Quotes */}
                 <InvestmentChecklist stock={selectedStock} />
              </div>
            ) : (
              <div className="h-full flex items-center justify-center glass rounded-3xl border border-dashed border-white/10 text-gray-500 italic">
                請從上方地圖或左側名單選取個股進行診斷
              </div>
            )}
          </section>
        </div>

        {/* 顏老師量化武器庫 (Yen's Quant Toolbox) */}
        <section className="mt-12">
          <div className="flex items-center mb-6">
            <BookOpen size={20} className="text-blue-400 mr-3" />
            <h2 className="text-lg font-black text-white uppercase tracking-widest">
              顏老師量化武器庫 <span className="text-gray-500 text-xs ml-2">Yen's Recommended Resources</span>
            </h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
            <a href="https://mops.twse.com.tw/" target="_blank" rel="noopener noreferrer" className="glass rounded-2xl p-5 border border-white/5 hover:border-blue-500/50 hover:bg-blue-500/5 transition-all group">
              <Search className="text-blue-400 mb-3 group-hover:scale-110 transition-transform" size={28} />
              <h3 className="font-black text-lg mb-2">公開資訊觀測站 (MOPS)</h3>
              <p className="text-xs text-gray-400 leading-relaxed">
                由政府與相關機構提供，當我們需要「更及時或者是更精確的企業訊息與公告」時，這是一個最具權威性的必備網站。
              </p>
            </a>
            
            <a href="https://statementdog.com/" target="_blank" rel="noopener noreferrer" className="glass rounded-2xl p-5 border border-white/5 hover:border-green-500/50 hover:bg-green-500/5 transition-all group">
              <FileText className="text-green-400 mb-3 group-hover:scale-110 transition-transform" size={28} />
              <h3 className="font-black text-lg mb-2">財報狗 (Statementdog)</h3>
              <p className="text-xs text-gray-400 leading-relaxed">
                這個網站以「基本面選股」為主要特色，並提供「股票健診」功能。建議同學即使不付費登入，也可以嘗試使用它的健診結果來驗證自己的投資知識。
              </p>
            </a>

            <a href="https://www.cmoney.tw/" target="_blank" rel="noopener noreferrer" className="glass rounded-2xl p-5 border border-white/5 hover:border-yellow-500/50 hover:bg-yellow-500/5 transition-all group">
              <Coins className="text-yellow-400 mb-3 group-hover:scale-110 transition-transform" size={28} />
              <h3 className="font-black text-lg mb-2">CMoney 理財寶</h3>
              <p className="text-xs text-gray-400 leading-relaxed">
                提供多元的理財資訊與財經網站，裡面包含了非常多投資理財方面的軟體、籌碼分析與相關雜誌資訊。
              </p>
            </a>

            <a href="https://tw.stock.yahoo.com/" target="_blank" rel="noopener noreferrer" className="glass rounded-2xl p-5 border border-white/5 hover:border-purple-500/50 hover:bg-purple-500/5 transition-all group">
              <LineChartIcon className="text-purple-400 mb-3 group-hover:scale-110 transition-transform" size={28} />
              <h3 className="font-black text-lg mb-2">Yahoo 奇摩股市</h3>
              <p className="text-xs text-gray-400 leading-relaxed">
                除了豐富財經新聞，課程中也教導如何使用 Python 套件串接 Yahoo Finance 的 API 來下載交易資料並繪製 K 線圖。
              </p>
            </a>

            <a href="https://www.twse.com.tw/" target="_blank" rel="noopener noreferrer" className="glass rounded-2xl p-5 border border-white/5 hover:border-red-500/50 hover:bg-red-500/5 transition-all group">
              <Building2 className="text-red-400 mb-3 group-hover:scale-110 transition-transform" size={28} />
              <h3 className="font-black text-lg mb-2">台灣證券交易所</h3>
              <p className="text-xs text-gray-400 leading-relaxed">
                在進行「量化金融資料處理」時，透過 Python 去證交所抓取上市櫃公司的基本資料與每日交易數據，是量化分析的基石。
              </p>
            </a>
          </div>
        </section>
      </main>
    </div>
  );
}

export default App;
