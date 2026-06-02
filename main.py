import os
import requests
from bs4 import BeautifulSoup
import datetime

LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")

# 監視対象の12銘柄リスト
TOKENS = [
    "6920", "8035", "6857", "8306", "8316", "9984", 
    "9501", "9502", "9503", "8058", "8001", "4568"
]

def fetch_realtime_stock(code):
    """Yahoo!ファイナンスのページから、本物の最新4本値を泥臭く引っこ抜く関数"""
    url = f"https://finance.yahoo.co.jp/quote/{code}.T"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        response = requests.get(url, headers=headers)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 画面のHTMLから、株価や前日比が書かれている場所をピンポイントで特定して抽出
        price = soup.find('span', {'class': '_3rXWJKFI'}).text
        change = soup.find('span', {'class': '_3vsn79ne'}).text
        
        # 詳細な4本値のテーブルを取得
        table = soup.find('dl', {'class': '_1m6Z9g6U'})
        dds = table.find_all('dd')
        
        open_p  = dds[0].text # 始値
        high_p  = dds[1].text # 高値
        low_p   = dds[2].text # 安値
        close_p = price       # 現在値（終値）
        
        return f"【{code}】株価:{price} (前日比:{change}) | 始:{open_p} 高:{high_p} 安:{low_p}"
    except Exception as e:
        return f"【{code}】データの抽出に失敗しました"

# 12銘柄ぶん、一瞬でネットから数字の山を回収します
report_lines = []
for code in TOKENS:
    result = fetch_realtime_stock(code)
    report_lines.append(result)

# LINEに送るメッセージを組み立て
now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
message = f"🤖【データ抽出実験】\n実行時刻: {now_str}\n" + "\n".join(report_lines)

# LINEへ送信
url = "https://api.line.me/v2/bot/message/broadcast"
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
payload = {"messages": [{"type": "text", "text": message}]}
requests.post(url, headers=headers, json=payload)

print("LINEへのデータ送信が完了しました。")
