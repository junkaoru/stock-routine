import os
import requests
import datetime

LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")

# 監視対象の12銘柄
TOKENS = [
    "6920", "8035", "6857", "8306", "8316", "9984", 
    "9501", "9502", "9503", "8058", "8001", "4568"
]

def fetch_stock_live(code):
    """日本株のリアルタイムデータ中継所から4本値を確実に引っこ抜く"""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?interval=1d&range=1d"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        data = response.json()
        
        result = data['chart']['result'][0]
        quote = result['indicators']['quote'][0]
        meta = result['meta']
        
        price = meta['regularMarketPrice'] # 現在値
        prev_close = meta['chartPreviousClose'] # 前日終値
        change_pct = ((price - prev_close) / prev_close) * 100 # 前日比%
        
        open_p = quote['open'][0]
        high_p = quote['high'][0]
        low_p = quote['low'][0]
        
        return f"📈【{code}】株価: {price:,.1f}円 ({change_pct:+.2f}%) | 始: {open_p:,.1f} 高: {high_p:,.1f} 安: {low_p:,.1f}"
    except Exception as e:
        return f"❌【{code}】データ抽出失敗"

# 12銘柄ぶんの「本物の今の数字」を配列に回収
report_lines = []
for code in TOKENS:
    report_lines.append(fetch_stock_live(code))

# 【ここが修正点】前の古い作文をすべて消去し、引っこ抜いた「生データだけ」をメッセージにセットします
now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
final_message = f"🤖【本物のリアルタイム株価データ抽出】\n実行時刻: {now_str}(JST)\n--------------------\n" + "\n".join(report_lines)

# LINEへの一斉放送
url = "https://api.line.me/v2/bot/message/broadcast"
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
payload = {"messages": [{"type": "text", "text": final_message}]}
requests.post(url, headers=headers, json=payload)

print("LINEへの最新データ直撃送信が完了しました。")
