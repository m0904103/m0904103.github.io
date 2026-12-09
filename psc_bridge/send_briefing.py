# -*- coding: utf-8 -*-
import json
import urllib.request
import urllib.error
import ssl

import re

CONFIG_PATH = r"C:\Users\manpo\.gemini\antigravity\scratch\m0904103.github.io\config\line_config.json"

def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def sanitize_line_text(text):
    """Strip domain suffixes that trigger unwanted LINE link previews."""
    return re.sub(r'\.(ai|io|co|tv|gg)\b', '', text, flags=re.IGNORECASE)

MESSAGE_TEXT = """【雙師實戰學院】2026/12/08 台股盤後戰情：千點洗盤翻紅背後的籌碼真相！

各位學員大家晚安，我是阿村伯（蔡鎮村博士）與顏春煌教授。

今日台股上演劇烈多空洗盤：早盤受美股科技股重挫拖累，一度大跌逾 642 點，隨後在低檔買盤承接下開低走高、上下震盪逾千點，終場小漲 +90.53 點（+0.23%），收在 38,976.81 點，成交量 6,077.08 億元。

很多同學看到今天翻紅收腳就想問：「是不是落底了？可以進場了嗎？」
兩位老師直接看數據說話——紅K之下，警報還沒有解除：

━━━━━━━━━━━━━━━━━━━━
📊 一、 今日台股盤後真實籌碼拆解
━━━━━━━━━━━━━━━━━━━━
1. 三大法人合計續賣 -281.84 億元：
   • 外資現貨連三賣，續砍 -249.46 億元
   • 投信賣超 -50.54 億元
   • 僅自營商轉買 +18.16 億元
2. 外資期貨空單依舊沉重：
   • 外資台指期全契約淨空單仍高達 -93,465 口（純台指期約 -96,978 口），遠高於阿村伯 3 萬口避險紅線。
3. 散戶依舊偏多接刀：
   • 散戶小台多空比 +33.3%、微台散戶多空比 +47.57%，反指標警訊尚未消除。

━━━━━━━━━━━━━━━━━━━━
🏛️ 二、 系統戰情體檢（12/08 16:35 最新同步）
━━━━━━━━━━━━━━━━━━━━
• 市場體制：維持紅燈「空頭流動性危機警戒」，建議現金水位 75%。
• 結構數據：台股僅 12.1% 站上 60 日季線（台積電收 2,130 元仍在季線 2,355 元之下；0050 收 91.3 元仍在季線 103.7 元之下），美股僅 30.2% 站上季線。
• 系統高勝率買進訊號：目前仍為「0 檔」（暫無 Strong Buy / Buy 標的）。

━━━━━━━━━━━━━━━━━━━━
🎯 三、 雙師今晚～明日操盤紀律（兩顆大炸彈倒數）
━━━━━━━━━━━━━━━━━━━━
1. 【不把反彈當回升】：
   • 顏春煌教授鐵律：全市場近九成個股仍在季線之下、外資期現貨同步站在賣方，今日翻紅視為震盪整理，嚴禁衝動追高或槓桿抄底。
2. 【鎖槍靜待本週兩大事件落地】：
   • 明晚 12/09 聯準會 FOMC 利率決議（市場定價升息一碼機率達 94.6%）
   • 週四 12/10 輝達黃仁勳國會聽證會
   • 在不確定性落地前，保留 75% 以上現金就是最強的防禦！
3. 【實戰心法複習 — 事件驅動紀律】：
   • 面對千點震盪盤，每一筆交易第一天就要寫清楚「為何買進、看什麼催化、何時停損與獲利出場」，做到不死抱、不凹單，把本金留給真正安全的多頭反攻日！

「多頭市場比誰賺得快，空頭市場比誰活得久！」
今晚好好休息，把子彈握在手上，我們一起等風暴過去！

—— 阿村伯 (蔡鎮村博士) × 顏春煌教授 敬上"""

def send_telegram(cfg, text):
    token = cfg.get("telegram_bot_token")
    chat_id = cfg.get("telegram_chat_id")
    if not token or not chat_id:
        print("[Telegram] Config missing token or chat_id")
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    ctx = ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
            print("[Telegram] Broadcast success! Status:", resp.getcode())
            return True
    except Exception as e:
        print("[Telegram] Failed to send:", e)
        return False

def send_line(cfg, text, mode="broadcast"):
    token = cfg.get("channel_access_token")
    user_id = cfg.get("user_id")
    if not token:
        print("[LINE] Config missing channel_access_token")
        return False
    clean_text = sanitize_line_text(text)
    if mode == "broadcast":
        url = "https://api.line.me/v2/bot/message/broadcast"
        body = {"messages": [{"type": "text", "text": clean_text}]}
    else:
        if not user_id:
            print("[LINE] Config missing user_id")
            return False
        url = "https://api.line.me/v2/bot/message/push"
        body = {"to": user_id, "messages": [{"type": "text", "text": clean_text}]}
    payload = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    })
    ctx = ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=10) as resp:
            print(f"[LINE] {mode.title()} success! Status:", resp.getcode())
            return True
    except Exception as e:
        print("[LINE] Failed to send:", e)
        return False

if __name__ == "__main__":
    cfg = load_config()
    print("Sending to Telegram...")
    send_telegram(cfg, MESSAGE_TEXT)
    print("Sending to LINE...")
    send_line(cfg, MESSAGE_TEXT)
