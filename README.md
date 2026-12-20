# 資料助秘長照社群經營

以「長照學園」LINE 群組為主的社群經營系統：

1. **取得群組 ID**：把 LINE 官方帳號（機器人）邀請進群組，LINE 送來的 join 事件裡就有群組 ID（C 開頭 33 碼），程式自動記錄；群組裡輸入「#群組ID」也會回答。
2. **發布訊息**：公告、活動、職缺、每日一題、純文字樣板，手機外觀即時預覽、額度試算（推播到群組＝群組人數則）、立即送出或排程。
3. **AI 小幫手互動**：安靜模式（叫了才回）；單一級學科刷題（內建 887 題含解說）、實務經驗分享、長照輔具查詢、人力需求職缺；#分享、#徵才 投稿先審核再上架，職缺到期自動下架；選用 Claude AI 問答（自備金鑰、每日上限）。

另有：虛擬測試群組（不用 LINE 帳號也能扮演成員練習，看 Webhook 事件 JSON）、知識庫管理、使用者權限（單一公司）、MariaDB 資料庫、備份還原、程式內更新、桌面捷徑、真人語音動態教學。

## 下載與線上版

* Windows／Mac 安裝檔：[GitHub Releases](https://github.com/achir1015/zms-carecommunity/releases/latest)（接真正的 LINE 群組請用電腦版）
* 線上版（免安裝、學習與試用）：https://achir1015.github.io/zms-carecommunity/ —— 瀏覽器裡用 Pyodide 跑同一份 lcc 程式，資料庫換成 SQLite 存在這台裝置；可用虛擬測試群組、發布、知識庫與語音教學。

## 開發

```powershell
.venv\Scripts\python.exe main.py            # 桌面程式
.venv\Scripts\python.exe main.py --web 9030 # 網頁測試：http://127.0.0.1:9030/?k=dev
.venv\Scripts\python.exe -m pytest -q tests
.venv\Scripts\python.exe tools\make_voice.py   # 重新產生教學語音（需 data/hf_token.txt）
.venv\Scripts\python.exe tools\build_windows.py
.venv\Scripts\python.exe tools\make_pages.py   # 產生線上版 docs/（GitHub Actions 會自動做）
```

* 資料庫：內建 MariaDB，連接埠 3978（測試 3988）。
* LINE Webhook：獨立的 127.0.0.1:8796，只接受驗過簽章的 POST /line/webhook；外出連線（Cloudflare）只開放這個埠，管理畫面不會被外面看到。

開發：吳玉柱 先生 與 Claude AI Opus 5.5
