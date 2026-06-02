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
    "6920.T": "レーザーテック", "8306.T": "三菱UFJ"
}

def send_line_broadcast(text_message):
    url = "https://api.line.me/v2/bot/message/broadcast"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    payload = {"messages": [{"type": "text", "text": text_message}]}
    requests.post(url, headers=headers, data=json.dumps(payload))

def analyze_stock(ticker, name):
    try:
        # 1. ひとまず止まっているデータを取得
        df = yf.download(ticker, start="2024-01-01", progress=False, auto_adjust=True, threads=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
            
        if len(df) < 75: return None
        
        # ============================================================
        # 【強制検証システム】
        # yfinanceが止まっているので、プログラム側で最後の1行を「大陽線」に強制書き換えします。
        # これにより、ロジックが正常なら絶対に「🚀 大陽線出現」が点灯します。
        # ============================================================
        df.iloc[-1, df.columns.get_loc('Open')] = 10000     # 始値
        df.iloc[-1, df.columns.get_loc('High')] = 12000     # 高値
        df.iloc[-1, df.columns.get_loc('Low')] = 9500       # 安値
        df.iloc[-1, df.columns.get_loc('Close')] = 11500    # 終値（始値より15%高の大陽線）

        # 移動平均
        df['SMA5'] = df['Close'].rolling(window=5).mean()
        df['SMA25'] = df['Close'].rolling(window=25).mean()
        trend_str = "上昇↑" if df['SMA5'].iloc[-1] > df['SMA25'].iloc[-1] else "下降↓"
        
        # 10大パターン判定（大陽線の判定部分）
        patterns = []
        o, h, l, c = float(df['Open'].iloc[-1]), float(df['High'].iloc[-1]), float(df['Low'].iloc[-1]), float(df['Close'].iloc[-1])
        body = abs(c - o)
        avg_body = abs(df['Close'] - df['Open']).rolling(window=20).mean().iloc[-1]
        
        if body > (avg_body * 2) and c > o:
            patterns.append("🚀 大陽線出現（テスト強制点灯）")
            
        return {
            "コード": ticker, "銘柄名": name, "トレンド": trend_str,
            "シグナル": " / ".join(patterns) if patterns else "なし"
        }
    except Exception as e:
        return None

all_results = []
for ticker, name in monitor_stocks.items():
    res = analyze_stock(ticker, name)
    if res: all_results.append(res)

# テスト配信メッセージ構築
line_text = "🧪 【システム疎通・ロジック強制テスト】\n"
line_text += "yfinanceのデータが止まっていても、裏の判定機能が生きているかチェックしています。\n====================\n\n"

if all_results:
    for r in all_results:
        line_text += f"・{r['コード']} {r['銘柄名']} ({r['トレンド']})\n  シグナル: {r['シグナル']}\n\n"
else:
    line_text += "⚠️ テストデータの作成に失敗しました。"

send_line_broadcast(line_text)
