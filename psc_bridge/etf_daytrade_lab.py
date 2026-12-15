#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 紙上當沖實驗室 (00981A 做多 vs 00632R 做空大盤)
- 嚴格遵守憲法：100% 虛擬紙上模擬，絕不碰券商密碼與自動下單
- 雙數據源融合：優先讀取本機統一金贏島 psc_all_quotes.json (內外盤+均價) + TWSE MIS 官方即時五檔 10 秒補幀
- A/B 對照組實測：
  * Group A [閃電開盤派 09:05 ORB+OBI]：09:00-09:05 抓開盤區間，09:05 起即可出手
  * Group B [學院30分派 09:30 VWAP+OBI]：09:00-09:30 只觀戰，09:30 後才進場
- 嚴格扣費：每筆來回實扣 0.25% (ETF 證交稅 0.10% + 手續費折讓來回 0.10% + 滑價 0.05%)
"""

import os
import sys
import csv
import json
import time
import ssl
import urllib.request
from datetime import datetime

PSC_QUOTES_PATH = r"C:\Users\manpo\.gemini\antigravity\scratch\m0904103.github.io\psc_bridge\psc_all_quotes.json"
LAB_DIR = r"D:\PSC_Quant_DB\DayTrade_Lab"
os.makedirs(LAB_DIR, exist_ok=True)

TODAY_STR = datetime.now().strftime("%Y%m%d")
TICK_CSV = os.path.join(LAB_DIR, f"ticks_{TODAY_STR}.csv")
STATUS_JSON = os.path.join(LAB_DIR, f"live_status_{TODAY_STR}.json")
LOG_MD = os.path.join(LAB_DIR, f"daytrade_log_{TODAY_STR}.md")

# 交易成本設定 (ETF 證交稅 0.10% + 來回手續費 0.10% + 滑價 0.05% = 來回 0.25%)
BUY_COST_RATE = 0.00075    # 買進手續費 + 半邊滑價
SELL_COST_RATE = 0.00175   # 賣出證交稅 0.10% + 手續費 + 半邊滑價
INITIAL_CAPITAL = 200000.0 # 每組獨立 20 萬虛擬資金

SSL_CTX = ssl._create_unverified_context()


def parse_float(v, default=0.0):
    try:
        if v is None or v == "-" or v == "":
            return default
        return float(str(v).replace(",", ""))
    except Exception:
        return default


def sum_5levels(s):
    if not s or s == "-":
        return 0
    total = 0
    for x in str(s).split("_"):
        if x.strip():
            try:
                total += int(float(x))
            except Exception:
                pass
    return total


def first_level(s):
    if not s or s == "-":
        return 0.0
    parts = [x for x in str(s).split("_") if x.strip()]
    return parse_float(parts[0], 0.0) if parts else 0.0


def fetch_psc_quotes():
    """讀取本機統一金贏島最新快照（零衝突）"""
    res = {}
    if not os.path.exists(PSC_QUOTES_PATH):
        return res
    try:
        with open(PSC_QUOTES_PATH, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        ts = data.get("timestamp", "")
        for q in data.get("quotes", []):
            sym = q.get("symbol", "")
            if sym in ("00981A.TW", "00632R.TW", "0050.TW"):
                res[sym] = {
                    "source": f"PSC({ts})",
                    "price": parse_float(q.get("price")),
                    "pre_close": parse_float(q.get("pre_close")),
                    "open": parse_float(q.get("open")),
                    "high": parse_float(q.get("high")),
                    "low": parse_float(q.get("low")),
                    "avg_price": parse_float(q.get("avg_price")),
                    "bid1": parse_float(q.get("bid1")),
                    "ask1": parse_float(q.get("ask1")),
                    "bid5_vol": int(parse_float(q.get("bid5_vol"))),
                    "ask5_vol": int(parse_float(q.get("ask5_vol"))),
                    "in_size": int(parse_float(q.get("in_size"))),
                    "out_size": int(parse_float(q.get("out_size"))),
                    "total_vol": int(parse_float(q.get("total_vol"))),
                }
    except Exception:
        pass
    return res


def fetch_twse_mis():
    """向證交所 MIS 即時五檔 API 進行 10 秒級補幀"""
    url = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch=tse_00981A.tw|tse_00632R.tw|tse_0050.tw&json=1&delay=0"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    res = {}
    try:
        with urllib.request.urlopen(req, timeout=5, context=SSL_CTX) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        for item in raw.get("msgArray", []):
            code = item.get("c", "")
            if not code:
                continue
            sym = f"{code}.TW"
            bid1 = first_level(item.get("b"))
            ask1 = first_level(item.get("a"))
            z = parse_float(item.get("z"))
            if z <= 0:
                z = bid1 if bid1 > 0 else ask1
            res[sym] = {
                "price": z,
                "pre_close": parse_float(item.get("y")),
                "open": parse_float(item.get("o")),
                "high": parse_float(item.get("h")),
                "low": parse_float(item.get("l")),
                "bid1": bid1,
                "ask1": ask1,
                "bid5_vol": sum_5levels(item.get("g")),
                "ask5_vol": sum_5levels(item.get("f")),
                "total_vol": int(parse_float(item.get("v"))),
                "mis_time": item.get("t", ""),
            }
    except Exception:
        pass
    return res


class PaperDayTrader:
    def __init__(self, name, start_hhmm):
        self.name = name
        self.start_hhmm = start_hhmm
        self.cash = INITIAL_CAPITAL
        self.position = None  # {"symbol", "shares", "entry_price", "peak_price", "stop_price", "entry_time", "reason"}
        self.trades = []
        self.trade_count = 0
        self.max_trades_per_day = 2
        self.halted = False
        self.halt_reason = ""

    def equity(self, quotes):
        eq = self.cash
        if self.position:
            sym = self.position["symbol"]
            px = quotes.get(sym, {}).get("bid1") or quotes.get(sym, {}).get("price") or self.position["entry_price"]
            eq += self.position["shares"] * px * (1.0 - SELL_COST_RATE)
        return eq

    def enter(self, sym, price, ts_str, reason):
        if self.position or self.halted or self.trade_count >= self.max_trades_per_day:
            return
        if price <= 0:
            return
        # 每次最多投入 100% 虛擬測試金（約 20 萬，整張 1000 股為單位）
        unit_cost = price * 1000.0 * (1.0 + BUY_COST_RATE)
        lots = int(self.cash // unit_cost)
        if lots <= 0:
            return
        shares = lots * 1000
        gross = shares * price
        fee = gross * BUY_COST_RATE
        self.cash -= (gross + fee)
        self.position = {
            "symbol": sym,
            "shares": shares,
            "lots": lots,
            "entry_price": price,
            "peak_price": price,
            "stop_price": round(price * 0.993, 2),  # 單筆硬停損 -0.70%
            "trailing_active": False,
            "entry_time": ts_str,
            "entry_fee": round(fee, 1),
            "reason": reason,
        }
        self.trade_count += 1
        self.trades.append({
            "time": ts_str,
            "action": "BUY",
            "symbol": sym,
            "lots": lots,
            "price": price,
            "fee": round(fee, 1),
            "pnl": 0.0,
            "reason": reason,
        })

    def exit(self, price, ts_str, reason):
        if not self.position or price <= 0:
            return
        p = self.position
        gross_out = p["shares"] * price
        fee_out = gross_out * SELL_COST_RATE
        net_out = gross_out - fee_out
        gross_in = p["shares"] * p["entry_price"]
        pnl = net_out - (gross_in + p["entry_fee"])
        pnl_pct = (pnl / (gross_in + p["entry_fee"])) * 100.0
        self.cash += net_out
        self.trades.append({
            "time": ts_str,
            "action": "SELL",
            "symbol": p["symbol"],
            "lots": p["lots"],
            "price": price,
            "fee": round(fee_out, 1),
            "pnl": round(pnl, 1),
            "pnl_pct": round(pnl_pct, 2),
            "reason": reason,
        })
        self.position = None

        # 風控：單日虧損達 -1.0% 或賺錢達 +1.0% 強制停機（防 Liu 2010 午後吐錢）
        tot_ret = (self.cash - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100.0
        if tot_ret <= -1.0:
            self.halted = True
            self.halt_reason = f"觸發單日虧損停機線 ({tot_ret:.2f}%)"
        elif tot_ret >= 1.0:
            self.halted = True
            self.halt_reason = f"達標鎖利收工 ({tot_ret:+.2f}%)"

    def on_tick(self, hhmm, ts_str, quotes, orb_stats):
        # 13:20 強制平倉
        if hhmm >= 1320:
            if self.position:
                sym = self.position["symbol"]
                px = quotes.get(sym, {}).get("bid1") or quotes.get(sym, {}).get("price") or self.position["entry_price"]
                self.exit(px, ts_str, "13:20 尾盤強制平倉結算")
            return

        # 持倉風控監控（停損 / 移動停利）
        if self.position:
            sym = self.position["symbol"]
            q = quotes.get(sym, {})
            px = q.get("bid1") or q.get("price") or 0.0
            if px > 0:
                if px > self.position["peak_price"]:
                    self.position["peak_price"] = px
                ret_from_entry = (px - self.position["entry_price"]) / self.position["entry_price"]
                # 獲利達 +0.80% 啟動移動停利（回落 0.35% 鎖利）
                if ret_from_entry >= 0.008:
                    self.position["trailing_active"] = True
                    trail_stop = round(self.position["peak_price"] * 0.9965, 2)
                    if trail_stop > self.position["stop_price"]:
                        self.position["stop_price"] = trail_stop
                # 檢查是否跌破停損/移動停利
                if px <= self.position["stop_price"]:
                    tag = "移動停利鎖利" if self.position["trailing_active"] else "觸發 -0.7% 硬停損"
                    self.exit(px, ts_str, f"{tag} (出場價 {px} <= 停損 {self.position['stop_price']})")
            return

        # 未達進場時間窗或已停機
        if hhmm < self.start_hhmm or hhmm >= 1300 or self.halted:
            return

        q981 = quotes.get("00981A.TW", {})
        q632 = quotes.get("00632R.TW", {})
        orb981 = orb_stats.get("00981A.TW", {})
        orb632 = orb_stats.get("00632R.TW", {})

        p981 = q981.get("price", 0.0)
        vwap981 = q981.get("vwap", 0.0)
        obi981 = q981.get("obi", 0.0)
        p632 = q632.get("price", 0.0)
        vwap632 = q632.get("vwap", 0.0)
        obi632 = q632.get("obi", 0.0)

        if p981 <= 0 or p632 <= 0 or not orb981.get("ready"):
            return

        # 多方訊號：00981A 站穩當日 VWAP + 突破前 5 分高點 (ORB High) + 五檔委買失衡 OBI > +0.10
        if p981 >= orb981["high"] and p981 >= vwap981 and obi981 >= 0.10:
            entry_px = q981.get("ask1") if q981.get("ask1", 0) > 0 else p981
            self.enter(
                "00981A.TW",
                entry_px,
                ts_str,
                f"做多00981A：突破ORB高({orb981['high']})且站上VWAP({vwap981:.2f}), 五檔OBI={obi981:+.2f}",
            )
            return

        # 空方大盤訊號（買進 00632R）：00981A 跌破 ORB 低點且跌破 VWAP + 00632R 站上 VWAP 且五檔買盤 OBI >= +0.05
        if p981 <= orb981["low"] and p981 < vwap981 and p632 >= vwap632 and obi632 >= 0.05:
            entry_px = q632.get("ask1") if q632.get("ask1", 0) > 0 else p632
            self.enter(
                "00632R.TW",
                entry_px,
                ts_str,
                f"做空大盤(買00632R)：00981A破ORB低({orb981['low']})與VWAP, 00632R站上VWAP({vwap632:.2f}) OBI={obi632:+.2f}",
            )


def write_markdown_report(group_a, group_b, quotes, orb_stats, now_str):
    eq_a = group_a.equity(quotes)
    eq_b = group_b.equity(quotes)
    ret_a = (eq_a - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100.0
    ret_b = (eq_b - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100.0

    lines = [
        f"# ⚡ AI 紙上當沖 A/B 實戰日誌（{TODAY_STR}）",
        "",
        f"> **最後更新**：`{now_str}`｜**標的**：`00981A`（多）vs. `00632R`（空大盤）｜**實扣成本**：來回 `0.25%`（含 0.1% ETF 稅）",
        "",
        "## 一、即時報價與五檔微結構（統一金贏島＋TWSE 五檔融合）",
        "| 代號 | 現價 | 昨收 | 漲跌幅 | 當日均價 VWAP | 委買一 / 委賣一 | 五檔買量 vs 賣量 | 五檔失衡 OBI | 5分 ORB 區間 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for sym in ("00981A.TW", "00632R.TW", "0050.TW"):
        q = quotes.get(sym, {})
        orb = orb_stats.get(sym, {})
        chg = ((q.get("price", 0) - q.get("pre_close", 1)) / q.get("pre_close", 1) * 100.0) if q.get("pre_close", 0) > 0 else 0.0
        orb_str = f"{orb.get('low', 0):.2f} ~ {orb.get('high', 0):.2f}" if orb.get("ready") else "統計中"
        lines.append(
            f"| **{sym}** | `{q.get('price', 0):.2f}` | {q.get('pre_close', 0):.2f} | `{chg:+.2f}%` | "
            f"`{q.get('vwap', 0):.2f}` | {q.get('bid1', 0):.2f} / {q.get('ask1', 0):.2f} | "
            f"{q.get('bid5_vol', 0)} vs {q.get('ask5_vol', 0)} | **`{q.get('obi', 0):+.2f}`** | {orb_str} |"
        )

    lines += [
        "",
        "## 二、A/B 對照組即時戰績（獨立 20 萬虛擬測試金）",
        "| 實驗組別 | 開放進場時間 | 目前淨值 | 扣費報酬率 | 目前持倉 | 狀態 |",
        "| :--- | :---: | :---: | :---: | :--- | :--- |",
        f"| **🅰️ Group A（閃電 5 分鐘 ORB）** | `09:05` | **`{eq_a:,.0f}`** | **`{ret_a:+.2f}%`** | {group_a.position['symbol'] + ' ' + str(group_a.position['lots']) + '張 @' + str(group_a.position['entry_price']) if group_a.position else '空手'} | {'已停機: ' + group_a.halt_reason if group_a.halted else '監控中'} |",
        f"| **🅱️ Group B（學院 30 分鐘濾網）** | `09:30` | **`{eq_b:,.0f}`** | **`{ret_b:+.2f}%`** | {group_b.position['symbol'] + ' ' + str(group_b.position['lots']) + '張 @' + str(group_b.position['entry_price']) if group_b.position else '空手'} | {'已停機: ' + group_b.halt_reason if group_b.halted else '監控中'} |",
        "",
        "## 三、交易明細",
    ]
    for grp in (group_a, group_b):
        lines.append(f"### {grp.name}")
        if not grp.trades:
            lines.append("- 尚無成交紀錄。")
        else:
            for t in grp.trades:
                pnl_s = f" | 淨損益 `{t['pnl']:+,.0f}` 元 (`{t.get('pnl_pct', 0):+.2f}%`)" if t["action"] == "SELL" else ""
                lines.append(f"- `{t['time']}` **{t['action']}** `{t['symbol']}` {t['lots']} 張 @ `{t['price']}` (費用 {t['fee']} 元){pnl_s} — {t['reason']}")
        lines.append("")

    with open(LOG_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    group_a = PaperDayTrader("Group A (09:05 閃電 ORB+OBI)", 905)
    group_b = PaperDayTrader("Group B (09:30 學院 30分+OBI)", 930)

    orb_stats = {
        "00981A.TW": {"high": 0.0, "low": 999999.0, "ready": False},
        "00632R.TW": {"high": 0.0, "low": 999999.0, "ready": False},
        "0050.TW": {"high": 0.0, "low": 999999.0, "ready": False},
    }
    # 用於估計即時 VWAP（若金贏島 avg_price 尚未更新時）
    vwap_acc = {s: {"pv": 0.0, "v": 0, "last_v": 0} for s in ("00981A.TW", "00632R.TW", "0050.TW")}

    if not os.path.exists(TICK_CSV):
        with open(TICK_CSV, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["timestamp", "symbol", "price", "pre_close", "vwap", "bid1", "ask1", "bid5_vol", "ask5_vol", "obi", "total_vol", "in_size", "out_size", "source"])

    # 若今日已有存檔狀態，自動無縫續接 ORB 與 A/B 持倉
    if os.path.exists(STATUS_JSON):
        try:
            with open(STATUS_JSON, "r", encoding="utf-8") as f:
                prev = json.load(f)
            if prev.get("orb_stats"):
                orb_stats.update(prev["orb_stats"])
            for grp, key in ((group_a, "group_A"), (group_b, "group_B")):
                pg = prev.get(key) or {}
                if pg.get("trades"):
                    grp.trades = pg["trades"]
                    grp.trade_count = sum(1 for t in grp.trades if t.get("action") == "BUY")
                grp.position = pg.get("position")
                grp.halted = bool(pg.get("halted", False))
                grp.halt_reason = pg.get("halt_reason", "")
                if grp.position:
                    p = grp.position
                    grp.cash = INITIAL_CAPITAL - (p["shares"] * p["entry_price"] + p.get("entry_fee", 0.0))
                elif pg.get("equity"):
                    grp.cash = float(pg["equity"])
            print("[DayTradeLab] 已無縫續接既有今日 ORB 與 A/B 持倉狀態！", flush=True)
        except Exception as e:
            print(f"[DayTradeLab] 續接略過: {e}", flush=True)

    print(f"[DayTradeLab] 啟動成功！輸出目錄: {LAB_DIR}", flush=True)

    while True:
        now = datetime.now()
        hhmm = now.hour * 100 + now.minute
        ts_str = now.strftime("%H:%M:%S")
        now_full = now.strftime("%Y-%m-%d %H:%M:%S")

        psc = fetch_psc_quotes()
        mis = fetch_twse_mis()

        merged = {}
        for sym in ("00981A.TW", "00632R.TW", "0050.TW"):
            p = psc.get(sym, {})
            m = mis.get(sym, {})
            price = m.get("price") or p.get("price") or 0.0
            pre_close = m.get("pre_close") or p.get("pre_close") or 0.0
            bid1 = m.get("bid1") or p.get("bid1") or 0.0
            ask1 = m.get("ask1") or p.get("ask1") or 0.0
            bid5 = m.get("bid5_vol") if m.get("bid5_vol", 0) > 0 else p.get("bid5_vol", 0)
            ask5 = m.get("ask5_vol") if m.get("ask5_vol", 0) > 0 else p.get("ask5_vol", 0)
            tot_vol = max(m.get("total_vol", 0), p.get("total_vol", 0))
            obi = (bid5 - ask5) / (bid5 + ask5) if (bid5 + ask5) > 0 else 0.0

            # 累積 VWAP 計算（若有金贏島 avg_price > 0 優先參考，否則以成交量增量計算）
            acc = vwap_acc[sym]
            if hhmm >= 900 and price > 0 and tot_vol > acc["last_v"]:
                dv = tot_vol - acc["last_v"]
                acc["pv"] += price * dv
                acc["v"] += dv
                acc["last_v"] = tot_vol
            est_vwap = (acc["pv"] / acc["v"]) if acc["v"] > 0 else (p.get("avg_price") if p.get("avg_price", 0) > 0 else price)
            vwap = p.get("avg_price") if (p.get("avg_price", 0) > 0 and hhmm >= 900) else est_vwap

            merged[sym] = {
                "price": price,
                "pre_close": pre_close,
                "vwap": round(vwap, 4),
                "bid1": bid1,
                "ask1": ask1,
                "bid5_vol": bid5,
                "ask5_vol": ask5,
                "obi": round(obi, 4),
                "total_vol": tot_vol,
                "in_size": p.get("in_size", 0),
                "out_size": p.get("out_size", 0),
                "source": "MIS+PSC" if (m and p) else ("MIS" if m else "PSC"),
            }

            # 更新 09:00-09:05 前 5 分鐘開盤區間 (ORB)
            if 900 <= hhmm < 905 and price > 0:
                if price > orb_stats[sym]["high"]:
                    orb_stats[sym]["high"] = price
                if price < orb_stats[sym]["low"]:
                    orb_stats[sym]["low"] = price
            elif hhmm >= 905 and not orb_stats[sym]["ready"]:
                # 若啟動晚於 09:05，以當日高低點或現價補齊
                h_val = m.get("high") or p.get("high") or price
                l_val = m.get("low") or p.get("low") or price
                if orb_stats[sym]["high"] <= 0:
                    orb_stats[sym]["high"] = h_val
                if orb_stats[sym]["low"] >= 999999.0:
                    orb_stats[sym]["low"] = l_val
                orb_stats[sym]["ready"] = True

        # 寫入原始 Tick CSV
        if hhmm >= 855:
            try:
                with open(TICK_CSV, "a", newline="", encoding="utf-8-sig") as f:
                    w = csv.writer(f)
                    for sym, q in merged.items():
                        w.writerow([now_full, sym, q["price"], q["pre_close"], q["vwap"], q["bid1"], q["ask1"], q["bid5_vol"], q["ask5_vol"], q["obi"], q["total_vol"], q["in_size"], q["out_size"], q["source"]])
            except Exception:
                pass

        # 執行 A/B 兩組紙上交易邏輯
        if hhmm >= 900:
            group_a.on_tick(hhmm, ts_str, merged, orb_stats)
            group_b.on_tick(hhmm, ts_str, merged, orb_stats)

        # 寫入即時 JSON 與 Markdown 日誌（防 Windows 檔案鎖崩潰）
        status_payload = {
            "updated_at": now_full,
            "quotes": merged,
            "orb_stats": orb_stats,
            "group_A": {
                "name": group_a.name,
                "equity": round(group_a.equity(merged), 1),
                "return_pct": round((group_a.equity(merged) - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100.0, 2),
                "position": group_a.position,
                "halted": group_a.halted,
                "halt_reason": group_a.halt_reason,
                "trades": group_a.trades,
            },
            "group_B": {
                "name": group_b.name,
                "equity": round(group_b.equity(merged), 1),
                "return_pct": round((group_b.equity(merged) - INITIAL_CAPITAL) / INITIAL_CAPITAL * 100.0, 2),
                "position": group_b.position,
                "halted": group_b.halted,
                "halt_reason": group_b.halt_reason,
                "trades": group_b.trades,
            },
        }
        try:
            tmp_json = STATUS_JSON + ".tmp"
            with open(tmp_json, "w", encoding="utf-8") as f:
                json.dump(status_payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_json, STATUS_JSON)
        except Exception:
            pass

        try:
            write_markdown_report(group_a, group_b, merged, orb_stats, now_full)
        except Exception:
            pass

        if hhmm >= 1326:
            print(f"[DayTradeLab] 13:26 收盤結算完畢，程式結束。", flush=True)
            break

        time.sleep(10)


if __name__ == "__main__":
    main()
