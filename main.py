import yfinance as yf
import pandas as pd
import datetime
import warnings
import requests
import json
import os

# yfinanceの仕様変更によるFutureWarningを非表示にする
warnings.simplefilter(action='ignore', category=FutureWarning)

# LINE通知用のトークン取得
LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")

# 監視対象（大型株・主力セクター）
monitor_stocks = {
    "6920.T": "レーザーテック", "8035.T": "東京エレクトロン", "6857.T": "アドバンテスト",
    "8306.T": "三菱UFJ", "8316.T": "三井住友", "9984.T": "ソフトバンクG",
    "9501.T": "東京電力", "9502.T": "中部電力", "9503.T": "関西電力",
    "8058.T": "三菱商事", "8001.T": "伊藤忠", "4568.T": "第一三共"
}

# 実行時の日付を取得（自動運用のため現在日付に変更）
current_date = datetime.datetime.now()
today_str = current_date.strftime("%Y-%m-%d")
start_date = "2024-01-01" 
current_month = current_date.month

# ちょる子流：年間カレンダーデータの定義
anomaly_calendar = {
    6: {"傾向": "5月高・6月売られがち（セル・イン・メイは今や6月に）", "警戒度": "MID", "推奨セクター": ["電力", "医薬品"]}
}

# 朝の外部環境（先物の気配）
futures_is_bad = False  
market_is_panic = False  

def send_line_broadcast(text_message):
    url = "https://api.line.me/v2/bot/message/broadcast"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    payload = {"messages": [{"type": "text", "text": text_message}]}
    requests.post(url, headers=headers, data=json.dumps(payload))

def check_macro_events(date):
    alerts = []
    if date.weekday() == 4 and 1 <= date.day <= 7:
        alerts.append("🔴本日21:30【米雇用統計】発表日！失業率・失業保険受給者数に世界が注目。前場は突っ込み警戒、後出し徹底！")
    return alerts

def analyze_stock(ticker, name):
    try:
        # キャッシュ対策のため threads=False を指定して強制取得
        df = yf.download(ticker, start=start_date, end=today_str, progress=False, auto_adjust=True, threads=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
            
        if len(df) < 75: return None
        
        # 指標計算
        df['SMA5'] = df['Close'].rolling(window=5).mean()
        df['SMA25'] = df['Close'].rolling(window=25).mean()
        is_trend = (df['SMA5'].iloc[-1] > df['SMA25'].iloc[-1])
        trend_str = "上昇↑" if is_trend else "下降↓"
        
        # リターン計算（朝イチ通常ルート と 9:30後出しルート）
        df['Next_Open'] = df['Open'].shift(-1)
        df['Next_High'] = df['High'].shift(-1)
        df['Next_Close'] = df['Close'].shift(-1)
        
        df['Return_Normal'] = (df['Next_High'] - df['Next_Open']) / df['Next_Open']
        df['Return_Late'] = ((df['Next_High'] + df['Next_Close'])/2 - (df['Next_Open'] * 1.002)) / (df['Next_Open'] * 1.002)
        
        # 通常勝率
        past_trades_normal = df[df['SMA5'] > df['SMA25']]['Return_Normal'].dropna()
        win_rate_n = (len(past_trades_normal[past_trades_normal > 0]) / len(past_trades_normal)) * 100 if len(past_trades_normal) > 0 else 0.0
        profit_n = past_trades_normal.sum() * 100 if len(past_trades_normal) > 0 else 0.0
        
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
            zone = "【安値圏・反発予兆】" if position < 0.3 else "【高値圏・天井警戒】" if position > 0.7 else "【保ち合い】"
            patterns.append(f"＋ 十字線 {zone}")
        if max(o, c) < max(o_prev, c_prev) and min(o, c) > min(o_prev, c_prev):
            patterns.append("📥 はらみ線")
        if max(o, c) > max(o_prev, c_prev) and min(o, c) < min(o_prev, c_prev):
            patterns.append("陽の抱き線" if c > o else "陰の抱き線")
        avg_body = abs(df['Close'] - df['Open']).rolling(window=20).mean().iloc[-1]
        if body > (avg_body * 2) and c > o:
            patterns.append("🚀 大陽線出現")
        if market_is_panic and position < 0.2 and (c > o or (min(o, c) - l) > body):
            patterns.append("🚨 パニック底打ち")
            
        return {
            "コード": ticker, "銘柄名": name, "トレンド": trend_str,
            "過去の勝率 (%)": round(win_rate_n, 1), "過去の累積利益 (%)": round(profit_n, 1),
            "後出し勝率 (%)": round(win_rate_l, 1), "直近リターン(%)": round(recent_return_l, 2),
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
macro_alerts = check_macro_events(current_date)

# ==================== メッセージ構築 ====================
line_text = f"🗺️  【相場の地図】 {current_month}月のアノマリー ＆ マクロ指標警告\n"
line_text += f" 月間傾向：{month_info['傾向']} | 統計警戒度：[{month_info['警戒度']}]\n"
if macro_alerts:
    line_text += "------------------------------------------------------------------------------------------\n"
    line_text += "📢 【本日の重要マクロイベント・アラート】\n"
    for alert in macro_alerts: 
        line_text += f"  {alert}\n"
line_text += "==========================================================================================\n\n"

if not all_results:
    line_text += "⚠️ データが取得できませんでした。"
else:
    df_all = pd.DataFrame(all_results)
    df_signals = df_all[df_all['シグナル'] != "なし"]
    
    # ---- ☀️ 朝8:50時点のセクション ----
    line_text += "☀️ 【朝8:50時点】本日初動のスクリーニング結果 🏆\n"
    line_text += "------------------------------------------------------------------------------------------\n"
    
    if not df_signals.empty:
        line_text += "🔥 【最強シグナル点灯銘柄】 初期条件をクリアした、本日大注目の『型』出現株です！\n"
        for _, row in df_signals.iterrows():
            line_text += f"・{row['コード']} {row['銘柄名']} ({row['トレンド']}) 勝率:{row['過去の勝率 (%)']}% \n  型: {row['シグナル']}\n"
    else:
        line_text += "⚠️ 【初期条件不適合の警告】 本日、10大パターンの特殊な『型』は出現していません。\n"
        line_text += "👉 【条件緩和モード】 上昇トレンド株の中から、過去の勝率が高い上位3銘柄をバックアップ提示します。\n"
        line_text += "------------------------------------------------------------------------------------------\n"
        df_backup = df_all[df_all['is_trend'] == True].sort_values(by="過去の勝率 (%)", ascending=False).head(3)
        if not df_backup.empty:
            for _, row in df_backup.iterrows():
                line_text += f"・{row['コード']} {row['銘柄名']} ({row['トレンド']}) 勝率:{row['過去の勝率 (%)']}% | 累積利益:{row['過去の累積利益 (%)']}%\n"
        else:
            line_text += "現在、すべての監視銘柄が下降トレンドです。朝イチのエントリーは完全見送りを推奨。\n"

    # ---- ⏱️ 9:30自動再実行セクション ----
    line_text += "\n" + "!"*50 + "\n"
    line_text += "⚠️ 【ちょる子流・タイムスケジュール管理】\n"
    line_text += "   重要イベント日、またはアノマリー警戒月は、朝イチの突っ込みを防ぐため9:30まで静観がセオリー。\n"
    line_text += "!"*50 + "\n\n"
    
    line_text += f"⏱️ 【9:30自動再実行：今月の推奨セクター・歪み出遅れ株候補】\n"
    line_text += f"   ※{current_month}月の推奨セクター（{', '.join(month_info['推奨セクター'])}）を優先し、直近リターンが低い『歪み株』を抽出\n"
    line_text += "------------------------------------------------------------------------------------------\n"
    
    df_all['優先度'] = df_all['セクター'].apply(lambda x: 0 if x in month_info['推奨セクター'] else 1)
    df_late = df_all.sort_values(by=['優先度', '直近リターン(%)'], ascending=[True, True]).head(5)
    
    for _, row in df_late.iterrows():
        line_text += f"・{row['コード']} {row['銘柄名']} ({row['トレンド']}) 後出勝率:{row['後出し勝率 (%)']}% | 直近リターン:{row['直近リターン(%)']}%\n"
        
    line_text += "==========================================================================================\n"
    line_text += f"(データ自動更新時刻: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')})"

# LINEへの配信実行
send_line_broadcast(line_text)
