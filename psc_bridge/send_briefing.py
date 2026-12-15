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

MESSAGE_TEXT = """【雙師實戰學院】2026/12/15 台股盤後 × 美股盤前戰情通報

各位學員大家晚安，我是阿村伯（蔡鎮村博士）與顏春煌教授。

今日台股開低走低重挫 -926.11 點（-2.50%），收在 36,102.06 點（成交量 6,019.83 億元），台積電下跌 50 元收在 2,000 元整數關卡。面對千點級修正，請務必看清籌碼與雙師紀律，切勿盲目接刀：

━━━━━━━━━━━━━━━━━━━━
📊 一、 今日（12/15）台股盤後籌碼真相
━━━━━━━━━━━━━━━━━━━━
1. 三大法人合計賣超 -298.42 億元，內外資同步調節：
   • 外資及陸資：再度轉賣 -89.77 億元（終結前一日短暫回補）
   • 投信：大賣 -213.99 億元（今日主要殺盤力道）
   • 自營商：小買 +5.34 億元
2. 外資台指期淨空單維持高壓：
   • 留倉淨空單 93,429 口（較前一日增加約 1,497 口），明日（12/16）週三期指結算前仍處 9 萬口以上重空避險區。
3. 市場寬度亮紅燈：
   • 目前台股站上 60 日季線（生命線）比例僅剩約 9.2%，絕大多數個股仍處空頭排列，僅少數軍工無人機與機器人題材股逆勢表態。

━━━━━━━━━━━━━━━━━━━━
🌐 二、 美股盤前動向與風險指標
━━━━━━━━━━━━━━━━━━━━
1. 昨晚（12/14）美股三大指數收黑：
   • 道瓊 -1.01%（48,499.55）｜標普 500 -1.15%（6,984.58）｜那指 -1.18%（23,308.75）
   • 恐慌指數 VIX 跳升 +5.85% 至 24.61，市場持續消化 AI 基礎設施融資節奏與美國通膨／利率預期。
2. 今晚（12/15）盤前期指動向：
   • 受甲骨文（Oracle）亮眼雲端財報激勵，美股盤前期指出現技術性反彈試圖止穩；惟本週適逢 12 月期指換月轉倉期（12 月合約轉 3 月合約），震盪仍劇烈。

━━━━━━━━━━━━━━━━━━━━
🎯 三、 雙師今晚實戰操盤紀律
━━━━━━━━━━━━━━━━━━━━
1. 【維持 75% 高現金／短債防禦水位】：
   • 台美股均處高波動修正期（美股站上季線寬度僅約 17.5%），嚴禁在未站回季線前抄底搶反彈！
2. 【阿村伯空頭紀律叮嚀】：
   • 「多頭順勢操作，空頭調整策略，沒把握就保留現金！」反彈只視為弱勢反彈測試，未見量能與法人回補前，不追高、不攤平。
3. 【短線操作防線】：
   • 避開美股開盤前 30 分鐘與收盤前 30 分鐘劇烈洗盤，嚴守季線生命線與當日低點停損紀律。

祝各位學員今晚安心休息，把本金顧好，我們明天見！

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
