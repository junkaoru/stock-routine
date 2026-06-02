import os
import requests
import datetime

LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")

TOKENS = [
    "6920", "8035", "6857", "8306", "8316", "9984", 
    "9501", "9502", "9503", "8058", "8001", "4568"
]

def fetch_stock_live(code):
    """完全に新しい通信経路で、日本株のリアルタイムデータを1発で引っこ抜く"""
    # キャッシュを破壊するために、URLの末尾に実行時刻の数字をくっつけて毎回完全に新鮮な通信にします
    timestamp = int(datetime.datetime.now().timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{code}.T?interval=1d&range=1d&_={timestamp}"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache"
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        data = response.json()
        
        result = data['chart']['result'][0]
        quote = result['indicators']['quote'][0]
        meta = result['meta']
        
        price = meta['regularMarketPrice']
        prev_close = meta['chartPreviousClose']
        change_pct = ((price - prev_close) / prev_close) * 100
        
        open_p = quote['open'][0]
        high_p = quote['high'][0]
        low_p = quote['low'][0]
        
        return f"📈【{code}】株価: {price:,.1f}円 ({change_pct:+.2f}%) | 始: {open_p:,.1f} 高: {high_p:,.1f} 安: {low_p:,.1f}"
    except Exception as e:
        return f"❌【{code}】データ抽出失敗"

# 12銘柄ぶんの生データをその場で回収
report_lines = []
for code in TOKENS:
    report_lines.append(fetch_stock_live(code))

# 過去のアノマリーテキストの変数は完全に消去され、存在すらしていません。
now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
final_message = f"🤖【本物のデータ抽出：完全リフレッシュ】\n実行時刻: {now_str}(JST)\n--------------------\n" + "\n".join(report_lines)

# LINEへの一斉放送
url = "https://api.line.me/v2/bot/message/broadcast"
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
payload = {"messages": [{"type": "text", "text": final_message}]}
requests.post(url, headers=headers, json=payload)

print("キャッシュを破壊して完全送信しました。")
