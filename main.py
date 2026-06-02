import os
import requests
import json
import datetime
import time

LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

PROMPT = """
あなたはプロの株式アナリスト「ちょる子」です。
以下の【指示】に従い、指定した12銘柄の【本日最新の確定データ】を必ず「株探（kabutan.jp）」や「Yahoo!ファイナンス」からリアルタイム検索して抽出し、スクリーニング報告書を作成してください。

※古いデータや、過去のシミュレーションデータは絶対に参照しないでください。
※必ず各銘柄の「現在のリアルタイム株価」や「前日比○%」の具体的な数値を検索し、それを文章内に明記してください。数値がないものは分析の価値がありません。

【監視対象銘柄】
6920.T レーザーテック, 8035.T 東京エレクトロン, 6857.T アドバンテスト, 8306.T 三菱UFJ, 8316.T 三井住友, 9984.T ソフトバンクG, 9501.T 東京電力, 9502.T 中部電力, 9503.T 関西電力, 8058.T 三菱商事, 8001.T 伊藤忠, 4568.T 第一三共

【ちょる子流ロジック：分析ルール】
1. トレンド判定：直近5日移動平均（SMA5）が25日移動平均（SMA25）を上回っていれば「上昇↑」、下回っていれば「下降↓」。
2. 10大ローソク足パターン判定：最新のローソク足と前日の足を比較。
   - 十字線：実体が値幅の10%未満
   - はらみ線：前日の実体の中に今日の値幅が収まる
   - 抱き線：前日の実体を今日の動きが完全に包み込む
   - 大陽線：直近20日間の平均実体サイズの2倍以上の陽線
   - パニック底打ち：直近25日間の安値圏20%以下で、下ひげが長い、または陽線
3. 9:30後出しジャンケン（歪み株）：6月の推奨セクター（電力・医薬品）を最優先とし、上昇トレンドでありながら「直近リターンが低く出遅れている歪み株」を抽出。

【出力フォーマット】
🗺️ 【相場の地図】 6月アノマリー ＆ マクロ指標警告
月間傾向：5月高・6月売られがち（セル・イン・メイは今や6月に） | 統計警戒度：[MID]
====================

☀️ 【朝8:50時点】本日初動のスクリーニング結果 🏆
--------------------
（※10大パターンに合致する銘柄をリスト。無い場合は【初期条件不適合】と明記し、【条件緩和モード】として上昇トレンドで勝率の高い上位3銘柄をバックアップ提示。各銘柄に必ず本日現在の株価と前日比％を肉付けすること）

⏱️ 【9:30目安：今月の推奨セクター・歪み出遅れ株候補】
--------------------
（※電力セクターを最優先。直近リターンが低い順に5銘柄を抽出し、現在の株価と共に提示）

====================
"""

def ask_gemini(prompt):
    # 最新のモデル「gemini-2.5-pro」に変更し、より深い検索と精密な計算を行わせます
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent?key={GEMINI_API_KEY}"
    headers = {"Content-Type": "application/json"}
    
    safety_settings = [
        {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
        {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
        {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
        {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
    ]
    
    # 検索（Google Search）を最優先で強制実行させる設定
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],  # 検索エンジンを直接指定
        "safetySettings": safety_settings,
        "generationConfig": {
            "temperature": 0.2  # 予測のブレを無くし、事実（株価）に忠実にさせます
        }
    }
    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=120)
        res_json = response.json()
        
        if 'candidates' in res_json and res_json['candidates']:
            return res_json['candidates'][0]['content']['parts'][0]['text']
        else:
            return f"Geminiの検索がタイムアウト、または空でした。再試行してください。"
    except Exception as e:
        return f"検索エラー発生: {str(e)}"

def send_line_broadcast(text_message):
    url = "https://api.line.me/v2/bot/message/broadcast"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    payload = {"messages": [{"type": "text", "text": text_message}]}
    requests.post(url, headers=headers, data=json.dumps(payload))

# 実行時の日本時間を秒単位まで正確に伝えて古いデータでの妥協を許さないようにします
current_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
final_prompt = f"【最重要指示】現在の日本時間リアルタイム時刻は {current_time_str} です。この瞬間の最新市場データをウェブ検索して使用してください。\n" + PROMPT

analysis_report = ask_gemini(final_prompt)
send_line_broadcast(analysis_report)
print("LINEへの最新スクリーニング報告の送信が完了しました。")
