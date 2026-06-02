import yfinance as yf
import pandas as pd
import datetime
import warnings
import requests
import json
import os

# 警告抑制
warnings.simplefilter(action='ignore', category=FutureWarning)

# LINEのトークンをGitHubのシークレットから取得
LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")

print("1. 【GitHub自動実行版】システムを起動します...")

# 監視対象
monitor_stocks = {
    "6920.T": "レーザーテック", "8035.T": "東京エレクトロン", "6857.T": "アドバンテスト",
    "8306.T": "三菱UFJ", "8316.T": "三井住友", "9984.T": "ソフトバンクG",
    "9501.T": "東京電力", "9502.T": "中部電力", "9503.T": "関西電力",
    "8058.T": "三菱商事", "8001.T": "伊藤忠", "4568.T": "第一三共"
}

current_date = datetime.datetime.now()
today_str = current_date.strftime("%Y-%m-%d")
start_date = "2024-01-01" 
current_month = current_date.month

anomaly_calendar = {
    1: {"傾向": "行く年来る年・新春相場", "警戒度": "LOW", "推奨セクター": ["情報・通信"]},
    2: {"傾向": "節分天井・彼岸底に向かう時期", "警戒度": "MID", "推奨セクター": ["ディフェンシブ"]},
    3: {"傾向": "配当取り・権利確定月で堅調", "警戒度": "LOW", "推奨セクター": ["高配当株"]},
    4: {"傾向": "新年度入り・海外勢の買いが入りやすい", "警戒度": "LOW", "推奨セクター": ["電気機器", "機械"]},
    5: {"傾向": "セル・イン・メイ（5月に売れ）警戒", "警戒度": "HIGH", "推奨セクター": ["商社"]},
    6: {"傾向": "5月高・6月売られがち（セル・イン・メイのズレ込み）", "警戒度": "MID", "推奨セクター": ["電力", "医薬品"]},
    7: {"傾向": "夏枯れ相場前、小動きになりやすい", "警戒度": "MID", "推奨セクター": ["小売"]},
    8: {"傾向": "お盆枯れ相場・ジャクソンホール波乱注意", "警戒度": "HIGH", "推奨セクター": ["内需"]},
    9: {"傾向": "新月・満月アノマリー、波乱の9月", "警戒度": "HIGH", "推奨セクター": ["陸運"]},
    10: {"傾向": "10月効果・年間最安値をつけやすい絶好の買い場", "警戒度": "LOW", "推奨セクター": ["自動車"]},
    11: {"傾向": "年末高（ラリー）に向けた仕込み時", "警戒度": "LOW", "推奨セクター": ["鉄鋼", "化学"]},
    12: {"傾向": "掉尾の一振（とうびのいっしん）・年末高", "警戒度": "LOW", "推奨セクター": ["金融"]}
}

def send_line_broadcast(text_message):
    url = "https://api.line.me/v2/bot/message/broadcast"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"
    }
    payload = {"messages": [{"type": "text", "text": text_message}]}
    requests.post(url, headers=headers, data=json.dumps(payload))

def analyze_stock(ticker, name):
    try:
        df = yf.download(ticker, start=start_date, end=today_str, progress=False, auto_adjust=True)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if len(df) < 75: return None
        
        df['SMA5'] = df['Close'].rolling(window=5).mean()
        df['SMA25'] = df['Close'].rolling(window=25).mean()
        is_trend = (df['SMA5'].iloc[-1] > df['SMA25'].iloc[-1])
        
        df['Next_Open'] = df['Open'].shift(-1)
        df['Next_High'] = df['High'].shift(-1)
        df['Next_Close'] = df['Close'].shift(-1)
        df['Return_Late'] = ((df['Next_High'] + df['Next_Close'])/2 - (df['Next_Open'] * 1.002)) / (df['Next_Open'] * 1.002)
        
        past_trades_late = df[df['SMA5'] > df['SMA25']]['Return_Late'].dropna()
        win_rate_l = (len(past_trades_late[past_trades_late > 0]) / len(past_trades_late)) * 100 if len(past_trades_late) > 0 else 0.0
        recent_return_l = df['Return_Late'].iloc[-2] * 100 if len(df) > 1 else 0.0
        
        return {
            "コード": ticker, "銘柄名": name,
            "後出し勝率 (%)": round(win_rate_l, 1),
            "直近リターン(%)": round(recent_return_l, 2),
            "セクター": "電力" if "電力" in name else "医薬品" if "三共" in name else "その他"
        }
    except:
        return None

all_results = [analyze_stock(t, n) for t, n in monitor_stocks.items()]
all_results = [r for r in all_results if r]
df_all = pd.DataFrame(all_results)
month_info = anomaly_calendar.get(current_month, {"傾向": "通常相場", "警戒度": "LOW", "推奨セクター": []})

line_text = f"🗺️ {current_month}月アノマリー: {month_info['傾向']} ({month_info['警戒度']})\n--------------------\n"
for _, row in df_all.sort_values(by="後出し勝率 (%)", ascending=False).head(5).iterrows():
    line_text += f"・{row['銘柄名']}: 勝率{row['後出し勝率 (%)']}%\n"

print("送信内容:", line_text)
send_line_broadcast(line_text)

