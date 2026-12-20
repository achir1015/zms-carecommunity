"""第一次使用的預設資料：權限功能、角色、系統參數預設值、同義詞、常見問答、內建考題。"""
import gzip
import json
import os

# 權限功能：(代號, 名稱, 說明)；等級 0 無、1 查詢、2 維護
FUNCS = [
    ("LINE", "LINE 連線與群組", "等級 1 可看連線狀態、群組 ID 與成員；等級 2 可設定頻道金鑰、外出連線、修改群組資料"),
    ("PUSH", "發布訊息", "等級 1 可看發布紀錄；等級 2 可編寫、排程、送出群組訊息（會用到推播額度）"),
    ("BOT", "AI 小幫手", "等級 1 可看對話紀錄；等級 2 可設定安靜模式、觸發詞、歡迎詞、AI 問答"),
    ("KB", "知識庫與投稿審核", "等級 1 可查詢考題、經驗、輔具、職缺；等級 2 可新增修改、審核群組投稿"),
    ("SANDBOX", "虛擬測試群組", "等級 1 可在虛擬群組聊天測試；等級 2 可載入、清除虛擬範例"),
    ("SYS", "系統管理", "使用者與權限、備份還原、版本更新、操作紀錄"),
]
FUNC_NAMES = {f[0]: f[1] for f in FUNCS}
LEVEL_NAMES = {0: "無", 1: "查詢", 2: "維護"}


def _r(**kw):
    return {f[0]: kw.get(f[0], 0) for f in FUNCS}


ROLES = {
    "系統管理員": {f[0]: 2 for f in FUNCS},
    "群組版主（全部經營工作）": _r(LINE=2, PUSH=2, BOT=2, KB=2, SANDBOX=2),
    "小編（發布＋知識庫）": _r(LINE=1, PUSH=2, BOT=1, KB=2, SANDBOX=1),
    "知識庫審核員": _r(LINE=1, PUSH=1, BOT=1, KB=2, SANDBOX=1),
    "學員（只練習）": _r(KB=1, SANDBOX=1),
}

DEFAULT_WELCOME = ("歡迎 {name} 加入長照學園！🌱\n"
                   "這裡是長照服務員交流的地方：單一級考試、實務經驗、輔具、人力需求都可以聊。\n"
                   "想刷題、查輔具、找職缺，輸入「小幫手」就會跳出選單喔！")

# 系統參數（sys_meta 的 cfg:<名稱>）
DEFAULT_CFG = {
    "channel_id": "",                 # Messaging API 頻道 ID（顯示用）
    "channel_secret": "",             # 頻道密鑰：驗證 Webhook 簽章
    "channel_token": "",              # 長期頻道存取權杖：回覆、推播、查群組
    "bot_name": "長照小幫手",
    "bot_user_id": "",                # 機器人自己的 User ID（判斷有沒有被 @ 提及）
    "bot_basic_id": "",               # @ 開頭的官方帳號 ID（加好友用）
    "tunnel_mode": "quick",           # 外出連線：quick 快速通道（免帳號、網址會變）、token 固定網址、url 自己的網址、off 關閉
    "tunnel_token": "",
    "tunnel_url": "",                 # token／url 模式的公開網址（https://…）
    "webhook_auto": 1,                # 外出連線網址變了自動更新到 LINE
    "quiet_mode": 1,                  # 群組安靜模式：只有叫小幫手（觸發詞、@提及、# 開頭）才回覆
    "trigger_words": "小幫手,長照小幫手,@長照小幫手",
    "mod_exam": 1, "mod_exp": 1, "mod_device": 1, "mod_job": 1, "mod_faq": 1,
    "mod_ai": 0,                      # AI 問答（要 Claude API 金鑰，費用自行負擔）
    "ai_key": "",
    "ai_model": "claude-opus-5-5",   # 可改 Sonnet 5.5／Haiku 5.5
    "ai_daily_limit": 30,             # 每個群組每天最多 AI 回答幾次（控制費用）
    "welcome_on": 1,
    "welcome_text": DEFAULT_WELCOME,
    "gid_cmd": 1,                     # 群組裡輸入「#群組ID」會回覆群組 ID
    "job_days": 30,                   # 職缺預設幾天後到期
    "free_quota": 200,                # 沒連線時估算用的每月免費訊息則數（以 LINE 官方帳號後台為準）
}
SECRET_KEYS = {"channel_secret", "channel_token", "tunnel_token", "ai_key"}

# 長照圈口語、簡稱 → 標準關鍵字（小幫手判斷意思用）
DEFAULT_ALIASES = [
    ("單一級", "考題"), ("學科", "考題"), ("刷題", "考題"), ("考古題", "考題"), ("題目", "考題"), ("每日一題", "考題"),
    ("出題", "考題"), ("測驗", "考題"), ("模擬考", "考題"),
    ("找工作", "職缺"), ("工作", "職缺"), ("徵人", "職缺"), ("缺人", "職缺"), ("人力", "職缺"), ("工作機會", "職缺"),
    ("移位帶", "移位"), ("移位機", "移位"), ("轉位", "移位"), ("轉移位", "移位"), ("移位板", "移位"),
    ("拍背", "翻身"), ("翻身拍背", "翻身"), ("擺位", "翻身"),
    ("鼻胃管", "管灌"), ("灌食", "管灌"), ("餵食", "管灌"),
    ("便盆椅", "便盆"), ("尿壺", "便盆"),
    ("助行器", "助行"), ("四腳拐", "助行"), ("拐杖", "助行"),
    ("氣墊床", "減壓"), ("褥瘡", "減壓"), ("壓瘡", "減壓"), ("壓力性損傷", "減壓"),
    ("經驗分享", "經驗"), ("心得", "經驗"), ("技巧", "經驗"),
    ("輔具補助", "輔具"), ("輔助器具", "輔具"),
    ("選單", "幫助"), ("功能", "幫助"), ("help", "幫助"), ("說明", "幫助"), ("怎麼用", "幫助"),
]

DEFAULT_FAQ = [
    ("公約,群規,版規", "群組公約是什麼？",
     "長照學園群組公約：\n1. 互相尊重，不人身攻擊。\n2. 徵才請用「#徵才」格式，小幫手會整理成職缺卡片。\n"
     "3. 個案資料請去識別化（不要貼姓名、照片、病歷）。\n4. 醫療問題以醫師、護理師專業意見為準。"),
    ("報名,術科報名,學科報名,考試日期", "單一級技術士考試怎麼報名？",
     "照顧服務員單一級技術士檢定由勞動部勞動力發展署技能檢定中心辦理，報名日期、簡章與考場請以技能檢定中心公告為準。"
     "想先刷學科題目，輸入「小幫手 考題」。"),
    ("1966,長照專線,申請長照", "怎麼申請長照服務？",
     "可撥打長照專線 1966（前 5 分鐘免費），或洽各縣市長期照顧管理中心，照專會到府評估。"),
]


def seed_all(db, first=False):
    """每次開啟都會補上缺的參考資料（INSERT IGNORE，不覆蓋使用者修改過的內容）。"""
    db.exec("INSERT IGNORE INTO sys_company (id, name) VALUES (1, '長照學園')")
    db.exec_many("INSERT IGNORE INTO sys_meta (k, v) VALUES (%s, %s)",
                 [("cfg:" + k, json.dumps(v, ensure_ascii=False)) for k, v in DEFAULT_CFG.items()])
    if not db.value("SELECT v FROM sys_meta WHERE k='seed:kb'"):
        db.exec_many("INSERT IGNORE INTO kb_alias (word, canon) VALUES (%s, %s)", DEFAULT_ALIASES)
        db.exec_many("INSERT INTO kb_faq (keywords, question, answer) VALUES (%s, %s, %s)", DEFAULT_FAQ)
        db.exec("REPLACE INTO sys_meta (k, v) VALUES ('seed:kb', '1')")
    if not db.value("SELECT COUNT(*) FROM kb_exam"):
        load_exam_seed(db)


def exam_seed_path():
    from .settings import resource_dir
    return os.path.join(resource_dir(), "assets", "seed", "exam.json.gz")


def load_exam_seed(db, path=None):
    """內建照顧服務員單一級學科題庫（來自「資料助秘照顧服務員學科測驗」，每題附解說）。"""
    path = path or exam_seed_path()
    if not os.path.isfile(path):
        return 0
    with gzip.open(path, "rt", encoding="utf-8") as f:
        rows = json.load(f)["rows"]
    db.exec_many("INSERT INTO kb_exam (unit, stem, opt1, opt2, opt3, opt4, answer, explain_text, source) "
                 "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'seed')", [tuple(r) for r in rows])
    return len(rows)
