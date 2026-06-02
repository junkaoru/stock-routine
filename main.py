# 必要なライブラリの自動インストールと警告抑制
!pip install yfinance pandas tqdm requests

import yfinance as yf
import pandas as pd
import datetime
import warnings
import requests
import json

# yfinanceの仕様変更によるFutureWarningを非表示にする
warnings.simplefilter(action='ignore', category=FutureWarning)

# =========================================================================
# 🔑 LINEの設定：漆木さんのチャネルアクセストークンを設定済みです
# =========================================================================
LINE_ACCESS_TOKEN = "WicCIgj4llRQa1dg+iE7KGNOQvQdk3izInZdDEac/mGYOTuIg78BNSlxjDSVUDLDIzq2jo+khEd8bihxogFIWlhETau/0FWAl8pv2BRPqUbovIEgQIZPPavhoBai/yHOC2/09NyHUkXmFA3sj1lTiwdB04t89/1O/w1cDnyilFU="

print("1. 【LINE通知機能・リアルタイム修正版】システムを起動します...")

# 監視対象（大型株・主力セクター）
monitor_stocks = {
    "6920.T": "レーザーテック", "8035.T": "東京エレクトロン", "6857.T": "アドバンテスト",
    "8306.T": "三菱UFJ", "8316.T": "三井住友", "9984.T": "ソフトバンクG",
    "9501.T": "東京電力", "9502.T": "中部電力", "9503.T": "関西電力",
    "8058.T": "三菱商事", "8001.T": "伊藤忠", "4568.T": "第一三共"
}

# 💡 修正ポイント：未来の日付ではなく、「今日のリアルタイムな日付」を自動取得します
current_date = datetime.datetime.now()
today_str = current_date.strftime("%Y-%m-%d")
start_date = "2024-01-01"
current_month = current_date.month

# ちょる子流：年間カレンダーデータの定義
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
    """LINE公式アカウントを使って友だち（自分）にメッセージを送信する"""
    url = "https://api.line.me/v2/bot/message/broadcast"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"
    }
    payload = {
        "messages": [{"type": "text", "text": text_message}]
    }
    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload))
        if response.status_code == 200:
            print("\n🚀 LINEへの送信が成功しました！スマホのLINEを確認してください！")
        else:
            print(f"\n❌ LINE送信失敗: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"\n❌ LINE接続エラー: {e}")

def analyze_stock(ticker, name):
    try:
        # 今日の日付までの実データを正しく取得
        df = yf.download(ticker, start=start_date, end=today_str, progress=False, auto_adjust=True)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        if len(df) < 75: return None

        # 指標計算
        df['SMA5'] = df['Close'].rolling(window=5).mean()
        df['SMA25'] = df['Close'].rolling(window=25).mean()
        is_trend = (df['SMA5'].iloc[-1] > df['SMA25'].iloc[-1])
        trend_str = "上昇↑" if is_trend else "下降↓"

        # リターン計算
        df['Next_Open'] = df['Open'].shift(-1)
        df['Next_High'] = df['High'].shift(-1)
        df['Next_Close'] = df['Close'].shift(-1)

        df['Return_Normal'] = (df['Next_High'] - df['Next_Open']) / df['Next_Open']
        df['Return_Late'] = ((df['Next_High'] + df['Next_Close'])/2 - (df['Next_Open'] * 1.002)) / (df['Next_Open'] * 1.002)

        # 通常勝率
        past_trades_normal = df[df['SMA5'] > df['SMA25']]['Return_Normal'].dropna()
        win_rate_n = (len(past_trades_normal[past_trades_normal > 0]) / len(past_trades_normal)) * 100 if len(past_trades_normal) > 0 else 0.0

        # 後出し勝率
        past_trades_late = df[df['SMA5'] > df['SMA25']]['Return_Late'].dropna()
        win_rate_l = (len(past_trades_late[past_trades_late > 0]) / len(past_trades_late)) * 100 if len(past_trades_late) > 0 else 0.0
        recent_return_l = df['Return_Late'].iloc[-2] * 100 if len(df) > 1 else 0.0

        # --- ローソク足パターンの判定 ---
        patterns = []
        o, h, l, c = df['Open'].iloc[-1], df['High'].iloc[-1], df['Low'].iloc[-1], df['Close'].iloc[-1]
        o_prev, h_prev, l_prev, c_prev = df['Open'].iloc[-2], df['High'].iloc[-2], df['Low'].iloc[-2], df['Close'].iloc[-2]

        body = abs(c - o)
        total_range = h - l if (h - l) > 0 else 0.01

        high_25 = df['High'].iloc[-26:-1].max()
        low_25 = df['Low'].iloc[-26:-1].min()
        range_25 = high_25 - low_25 if (high_25 - low_25) > 0 else 0.01
        position = (c - low_25) / range_25

        if body / total_range < 0.1:
            zone = "【安値圏】" if position < 0.3 else "【高値圏】" if position > 0.7 else "【保ち合い】"
            patterns.append(f"＋ 十字線 {zone}")
        if max(o, c) < max(o_prev, c_prev) and min(o, c) > min(o_prev, c_prev):
            patterns.append("📥 はらみ線")
        if max(o, c) > max(o_prev, c_prev) and min(o, c) < min(o_prev, c_prev):
            patterns.append("陽の抱き線" if c > o else "陰の抱き線")
        avg_body = abs(df['Close'] - df['Open']).rolling(window=20).mean().iloc[-1]
        if body > (avg_body * 2) and c > o:
            patterns.append("🚀 大陽線出現")

        return {
            "コード": ticker, "銘柄名": name, "トレンド": trend_str,
            "過去の勝率 (%)": round(win_rate_n, 1), "後出し勝率 (%)": round(win_rate_l, 1),
            "直近リターン(%)": round(recent_return_l, 2),
            "シグナル": " / ".join(patterns) if patterns else "なし",
            "is_trend": is_trend,
            "セクター": "電力" if "電力" in name else "医薬品" if "三共" in name else "その他"
        }
    except:
        return None

# データ収集
all_results = []
for ticker, name in monitor_stocks.items():
    res = analyze_stock(ticker, name)
    if res: all_results.append(res)

month_info = anomaly_calendar.get(current_month, {"傾向": "通常相場", "警戒度": "LOW", "推奨セクター": []})

# --- 📱 LINE通知用テキストの組み立て ---
line_text = f"🗺️ 【相場の地図】 {current_month}月アノマリー（最新版）\n"
line_text += f"・傾向: {month_info['傾向']}\n"
line_text += f"・統計警戒度: [{month_info['警戒度']}]\n"
line_text += "====================\n\n"

df_all = pd.DataFrame(all_results)
df_signals = df_all[df_all['シグナル'] != "なし"]

# ---- ☀️ 朝8:50時点のセクション ----
line_text += f"☀️ 【朝8:50時点】スクリーニング結果 🏆\n"
if not df_signals.empty:
    line_text += "🔥 【最強シグナル点灯銘柄】\n"
    for _, row in df_signals.iterrows():
        line_text += f"・{row['コード']} {row['銘柄名']} ({row['トレンド']})\n"
        line_text += f"  勝率: {row['過去の勝率 (%)']}% | 型: {row['シグナル']}\n"
else:
    line_text += "⚠️ 【初期条件不適合の警告】 型の出現なし\n"
    line_text += "👉 【条件緩和モード】 過去の勝率上位3銘柄\n"
    df_backup = df_all[df_all['is_trend'] == True].sort_values(by="過去の勝率 (%)", ascending=False).head(3)
    if not df_backup.empty:
        for _, row in df_backup.iterrows():
            line_text += f"・{row['コード']} {row['銘柄名']} ({row['トレンド']}) 勝率: {row['過去の勝率 (%)']}%\n"
    else:
        line_text += "現在、すべての監視銘柄が下降トレンドです。朝イチ見送りを推奨。\n"

# ---- ⏱️ 9:30自動再実行セクション ----
line_text += "\n⚠️ 9:30まで静観がセオリー\n\n"

line_text += f"⏱️ 【9:30目安：歪み出遅れ株候補】\n"
if month_info['推奨セクター']:
    line_text += f"※今月の推奨セクター（{', '.join(month_info['推奨セクター'])}）優先\n"
line_text += "--------------------\n"

# 優先度ソート
df_all['優先度'] = df_all['セクター'].apply(lambda x: 0 if x in month_info['推奨セクター'] else 1)
df_late = df_all.sort_values(by=['優先度', '直近リターン(%)'], ascending=[True, True]).head(5)

for _, row in df_late.iterrows():
    line_text += f"・{row['コード']} {row['銘柄名']} ({row['トレンド']})\n"
    line_text += f"  後出勝率: {row['後出し勝率 (%)']}% | 直近リターン: {row['直近リターン(%)']}%\n"

line_text += "===================="

# 1. Colab画面に出力
print(line_text)

# 2. 🚀 LINEに自動送信！
send_line_broadcast(line_text)
