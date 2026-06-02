import os
import requests
import json

# GitHubの「Settings」→「Secrets and variables」に登録する2つの合言葉
LINE_ACCESS_TOKEN = os.environ.get("LINE_ACCESS_TOKEN")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") # ★新しく追加します

# 漆木さんと磨き上げた「ちょる子流最強プロンプト」をそのまま変数に入れます
PROMPT = """
以下の【条件】と【ちょる子流ロジック】に基づいて、指定した12銘柄の最新の株価・チャートデータをリアルタイム検索し、プロのトレーダー向けにスクリーニング報告書を作成してください。
※必ず「株探（kabutan.jp）」や「Yahoo!ファイナンス」の本日最新の確定データを検索・参照し、怪しい個人ブログなどの情報は排除してください。
※各銘柄の解説には、判明した「現在の株価」や「前日比○%」などの具体的な数値を必ず肉付けして出力してください。

【監視対象銘柄】
6920.T レーザーテック, 8035.T 東京エレクトロン, 6857.T アドバンテスト, 8306.T 三菱UFJ, 8316.T 三井住友, 9984.T ソフトバンクG, 9501.T 東京電力, 9502.T 中部電力, 9503.T 関西電力, 8058.T 三菱商事, 8001.T 伊藤忠, 4568.T 第一三共

【ちょる子流ロジック：分析ルール】
1. トレンド判定：直近5日移動平均（SMA5）が25日移動平均（SMA25）を上回っていれば「上昇↑」、下回っていれば「下降↓」。
2. 10大ローソク足パターン判定：最新のローソク足（Open, High, Low, Close）と前日の足を比較し、以下を判定。
   - 十字線：実体が値幅の10%未満（直近25日間の位置で安値圏反発か高値圏天井かを区別）
   - はらみ線：前日の実体の中に今日の値幅が収まる
   - 抱き線（陽の抱き・陰の抱き）：前日の実体を今日の動きが完全に包み込む
   - 大陽線：直近20日間の平均実体サイズの2倍以上の陽線
   - パニック底打ち：直近25日間の安値圏20%以下で、下ひげが長い、または陽線
3. 9:30後出しジャンケン（歪み株）：今月の推奨セクター（6月は電力・医薬品）を最優先とし、上昇トレンドでありながら「直近リターンが低く出遅れている歪み株」を抽出。

【出力フォーマット】
🗺️ 【相場の地図】 6月アノマリー ＆ マクロ指標警告
月間傾向：5月高・6月売られがち（セル・イン・メイは今や6月に） | 統計警戒度：[MID]
※本日が「第1金曜日」の場合は【米雇用統計】のアラートも記載すること。
====================

☀️ 【朝8:50時点】本日初動のスクリーニング結果 🏆
--------------------
（※上記10大パターンに合致する「最強シグナル点灯銘柄」をリストアップ。1つも無い場合は【初期条件不適合】と明記し、【条件緩和モード】として上昇トレンドで過去統計上勝率の高い上位3銘柄をバックアップ提示すること）

⏱️ 【9:30目安：今月の推奨セクター・歪み出遅れ株候補】
--------------------
（※今月の推奨セクターである電力を最優先。直近リターンが低い順に5銘柄を抽出し、後出し勝率の目安とともに提示すること）

====================
"""

def ask_gemini(prompt):
    # Gemini 2.5 Flash（最新・高速の検索モデル）を呼び出すURL
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}]
    }
    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload))
        res_json = response.json()
        # Geminiが考えて返してきたテキスト部分を抽出
        return res_json['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        return f"Geminiの呼び出しに失敗しました: {str(e)}"

def send_line_broadcast(text_message):
    url = "https://api.line.me/v2/bot/message/broadcast"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LINE_ACCESS_TOKEN}"}
    payload = {"messages": [{"type": "text", "text": text_message}]}
    requests.post(url, headers=headers, data=json.dumps(payload))

# メイン処理：Geminiに考えさせて、その結果をそのままLINEに送る！
gemini_result = ask_gemini(PROMPT)
send_line_broadcast(gemini_result)
print("LINEへの送信が完了しました。")
