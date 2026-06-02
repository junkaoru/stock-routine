import yfinance as yf
import pandas as pd
import datetime
import warnings
import requests
import json
import os

warnings.simplefilter(action='ignore', category=FutureWarning)

LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")

monitor_stocks = {
    "6920.T": "レーザーテック", "8035.T": "東京エレクトロン", "6857.T": "アドバンテスト",
    "8306.T": "三菱UFJ", "8316.T": "三井住友", "9984.T": "ソフトバンクG",
    "9501.T": "東京電力", "9502.T": "中部電力", "9503.T": "関西電力",
    "8058.T": "三菱商事", "8001.T": "伊藤忠", "4568.T": "第一三共"
}

current_date = datetime.datetime.now()
current_month = current_date.month

anomaly_calendar = {
    6: {"傾向": "5月高・6月売られがち（セル・イン・メイのズレ込み）", "警戒度": "MID"}
}

def send_line_broadcast(text_message):
    url = "https://api.line.me/v2/bot/message/broadcast"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    payload = {"messages": [{"type": "text", "text": text_message}]}
    requests.post(url, headers=headers, data=json.dumps(payload))

def analyze_stock(ticker, name):
    try:
        # 強制的に最新データを取得するため threads=False を設定
        # periodを調整してデータ更新を促します
        df = yf.download(ticker, period="2y", progress=False, auto_adjust=True, threads=False)
        
        df['SMA5'] = df['Close'].rolling(window=5).mean()
        df['SMA25'] = df['Close'].rolling(window=25).mean()
        trend = "上昇↑" if df['SMA5'].iloc[-1] > df['SMA25'].iloc[-1] else "下降↓"
        
        df['Next_Open'] = df['Open'].shift(-1)
        df['Next_High'] = df['High'].shift(-1)
        df['Next_Close'] = df['Close'].shift(-1)
        df['Return_Late'] = ((df['Next_High'] + df['Next_Close'])/2 - df['Next_Open']) / df['Next_Open']
        
        past = df[df['SMA5'] > df['SMA25']]['Return_Late'].dropna()
        win_rate = (len(past[past > 0]) / len(past)) * 100 if len(past) > 0 else 0
        recent = df['Return_Late'].iloc[-2] * 100
        
        return f"・{ticker} {name} ({trend})\n後出勝率: {win_rate:.1f}% | 直近リターン: {recent:.2f}%"
    except: return None

month_info = anomaly_calendar.get(current_month, {"傾向": "通常相場", "警戒度": "LOW"})
line_text = f"🗺️ 【相場の地図】{current_month}月アノマリー\n・傾向: {month_info['傾向']}\n・統計警戒度: [{month_info['警戒度']}]\n====================\n\n"
line_text += "☀️ 【朝8:50時点】スクリーニング結果 🏆\n"
line_text += "⚠️ 9:30まで静観がセオリー\n\n"
line_text += "⏱️ 【9:30目安: 歪み出遅れ株候補】\n※今月の推奨セクター（電力、医薬品）優先\n--------------------\n"

results = [analyze_stock(t, n) for t, n in monitor_stocks.items()]
line_text += "\n".join([r for r in results if r])
# データ更新時刻を明示
line_text += f"\n\n(更新: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')})"

send_line_broadcast(line_text)
