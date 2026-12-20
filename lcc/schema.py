"""資料表定義（唯一來源）：建表 SQL 與欄位中文說明。

表名前綴：sys_＝系統（使用者、權限、設定、紀錄）、ln_＝LINE（群組、成員、訊息、發布）、
kb_＝知識庫（考題、經驗、輔具、職缺、同義詞、常見問答）、bot_＝小幫手互動紀錄。
"""

# (表名, 中文名稱, [(欄位, SQL 型別與屬性, 中文說明)], 其他限制)
TABLES = [
    ("sys_meta", "系統參數與設定", [
        ("k", "VARCHAR(60) NOT NULL PRIMARY KEY", "參數代號（cfg:開頭＝系統設定）"),
        ("v", "MEDIUMTEXT", "參數值（JSON）")], []),
    ("sys_company", "單位（單一公司）", [
        ("id", "INT NOT NULL PRIMARY KEY", "固定 1"),
        ("name", "VARCHAR(120) NOT NULL DEFAULT ''", "單位名稱"),
        ("out_dir", "VARCHAR(400) NOT NULL DEFAULT ''", "匯出資料夾")], []),
    ("sys_user", "使用者", [
        ("uid", "VARCHAR(30) NOT NULL PRIMARY KEY", "帳號"),
        ("name", "VARCHAR(60) NOT NULL", "姓名"),
        ("pw_hash", "VARCHAR(200) NOT NULL", "密碼雜湊（PBKDF2）"),
        ("role", "VARCHAR(30) NOT NULL DEFAULT ''", "角色範本"),
        ("dept", "VARCHAR(30) NOT NULL DEFAULT ''", "部門"),
        ("is_admin", "TINYINT NOT NULL DEFAULT 0", "系統管理員"),
        ("active", "TINYINT NOT NULL DEFAULT 1", "啟用"),
        ("last_login", "DATETIME NULL", "最近登入"),
        ("created_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "建立時間")], []),
    ("sys_user_perm", "使用者權限", [
        ("uid", "VARCHAR(30) NOT NULL", "帳號"),
        ("func", "VARCHAR(10) NOT NULL", "功能代號"),
        ("lvl", "TINYINT NOT NULL DEFAULT 0", "等級 0 無、1 查詢、2 維護")], ["PRIMARY KEY (uid, func)"]),
    ("sys_audit_log", "操作紀錄", [
        ("id", "BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "時間"),
        ("uid", "VARCHAR(30) NOT NULL DEFAULT ''", "使用者"),
        ("action", "VARCHAR(30) NOT NULL", "動作"),
        ("target", "VARCHAR(80) NOT NULL DEFAULT ''", "對象"),
        ("detail", "TEXT", "內容")], ["KEY ix_at (at)"]),
    ("sys_pref", "使用者個人偏好（上次畫面、教學看過沒）", [
        ("uid", "VARCHAR(30) NOT NULL PRIMARY KEY", "帳號"),
        ("data", "TEXT", "內容（JSON）")], []),

    # ---------------------------------------------------------------- LINE
    ("ln_group", "LINE 群組（機器人加入後自動記錄群組 ID）", [
        ("gid", "VARCHAR(40) NOT NULL PRIMARY KEY", "群組 ID（C 開頭 33 碼；虛擬群組 Csandbox…）"),
        ("name", "VARCHAR(100) NOT NULL DEFAULT ''", "群組名稱（向 LINE 查詢或自己填）"),
        ("picture", "VARCHAR(400) NOT NULL DEFAULT ''", "群組圖片網址"),
        ("members", "INT NOT NULL DEFAULT 0", "成員人數（向 LINE 查詢；推播費用估算用）"),
        ("is_main", "TINYINT NOT NULL DEFAULT 0", "主要經營的群組（長照學園）"),
        ("virtual", "TINYINT NOT NULL DEFAULT 0", "虛擬測試群組（不會真的送到 LINE）"),
        ("status", "VARCHAR(10) NOT NULL DEFAULT 'in'", "in 機器人在群組裡、left 已離開"),
        ("note", "VARCHAR(400) NOT NULL DEFAULT ''", "備註"),
        ("joined_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "機器人加入時間"),
        ("last_at", "DATETIME NULL", "最後一則訊息時間"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料")], []),
    ("ln_member", "群組成員（有發言或被查詢到的才會有）", [
        ("gid", "VARCHAR(40) NOT NULL", "群組 ID"),
        ("user_id", "VARCHAR(40) NOT NULL", "使用者 ID（U 開頭）"),
        ("name", "VARCHAR(100) NOT NULL DEFAULT ''", "LINE 顯示名稱"),
        ("picture", "VARCHAR(400) NOT NULL DEFAULT ''", "大頭貼網址"),
        ("persona", "VARCHAR(10) NOT NULL DEFAULT ''", "身分：新人（備考）、照服員、機構、家屬"),
        ("msgs", "INT NOT NULL DEFAULT 0", "發言次數"),
        ("bot_uses", "INT NOT NULL DEFAULT 0", "使用小幫手次數"),
        ("first_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "第一次出現"),
        ("last_at", "DATETIME NULL", "最後出現"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料")], ["PRIMARY KEY (gid, user_id)"]),
    ("ln_message", "訊息紀錄（收到的＝in、機器人送出的＝out）", [
        ("id", "BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("gid", "VARCHAR(40) NOT NULL DEFAULT ''", "群組 ID（一對一聊天＝空白）"),
        ("user_id", "VARCHAR(40) NOT NULL DEFAULT ''", "發言者"),
        ("direction", "VARCHAR(3) NOT NULL", "in 收到、out 送出"),
        ("kind", "VARCHAR(16) NOT NULL", "text／sticker／image／postback／join／leave／memberJoined／flex／push"),
        ("text", "TEXT", "文字內容（Flex 卡片存替代文字）"),
        ("raw", "MEDIUMTEXT", "原始 JSON（學習 Webhook 事件格式用）"),
        ("module", "VARCHAR(12) NOT NULL DEFAULT ''", "小幫手哪個功能回覆的：exam／exp／device／job／faq／ai／menu"),
        ("at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "時間"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料")], ["KEY ix_gid_at (gid, at)", "KEY ix_at (at)"]),
    ("ln_push", "發布訊息（推播到群組；可排程）", [
        ("id", "INT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("title", "VARCHAR(120) NOT NULL DEFAULT ''", "標題（自己看的）"),
        ("tpl", "VARCHAR(12) NOT NULL DEFAULT 'text'", "樣板：text 純文字、notice 公告卡、job 職缺卡、exam 每日一題、event 活動卡"),
        ("data", "MEDIUMTEXT", "樣板內容（JSON）"),
        ("messages", "MEDIUMTEXT", "實際送出的 LINE 訊息物件（JSON 陣列）"),
        ("targets", "TEXT", "要送到哪些群組（JSON 陣列：群組 ID）"),
        ("status", "VARCHAR(10) NOT NULL DEFAULT 'draft'", "draft 草稿、scheduled 已排程、sent 已送出、failed 失敗"),
        ("schedule_at", "DATETIME NULL", "預定送出時間"),
        ("sent_at", "DATETIME NULL", "實際送出時間"),
        ("cost", "INT NOT NULL DEFAULT 0", "計費則數（每個收到的人算一則）"),
        ("result", "TEXT", "送出結果"),
        ("created_by", "VARCHAR(30) NOT NULL DEFAULT ''", "建立者"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料"),
        ("created_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "建立時間")], ["KEY ix_status (status, schedule_at)"]),

    # ---------------------------------------------------------------- 知識庫
    ("kb_exam", "單一級學科考題（內建題庫＋自己新增）", [
        ("id", "INT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("unit", "VARCHAR(40) NOT NULL DEFAULT ''", "單元（工作項目）"),
        ("stem", "TEXT", "題目"),
        ("opt1", "VARCHAR(400) NOT NULL DEFAULT ''", "選項 1"),
        ("opt2", "VARCHAR(400) NOT NULL DEFAULT ''", "選項 2"),
        ("opt3", "VARCHAR(400) NOT NULL DEFAULT ''", "選項 3"),
        ("opt4", "VARCHAR(400) NOT NULL DEFAULT ''", "選項 4"),
        ("answer", "TINYINT NOT NULL DEFAULT 1", "正確答案 1～4"),
        ("explain_text", "TEXT", "解說"),
        ("source", "VARCHAR(10) NOT NULL DEFAULT 'seed'", "seed 內建、manual 自己新增"),
        ("active", "TINYINT NOT NULL DEFAULT 1", "可出題"),
        ("asked", "INT NOT NULL DEFAULT 0", "被出題次數"),
        ("correct", "INT NOT NULL DEFAULT 0", "答對次數")], ["KEY ix_unit (unit)"]),
    ("kb_exp", "實務經驗分享（群組投稿，管理者審核後才會被小幫手回覆）", [
        ("id", "INT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("tag", "VARCHAR(60) NOT NULL DEFAULT ''", "主題標籤（翻身、移位、管灌、約束…，逗號分隔）"),
        ("title", "VARCHAR(120) NOT NULL DEFAULT ''", "標題"),
        ("content", "TEXT", "情境與做法"),
        ("author", "VARCHAR(100) NOT NULL DEFAULT ''", "投稿者（LINE 顯示名稱）"),
        ("user_id", "VARCHAR(40) NOT NULL DEFAULT ''", "投稿者 ID"),
        ("status", "VARCHAR(10) NOT NULL DEFAULT 'pending'", "pending 待審核、approved 已上架、rejected 不採用"),
        ("hits", "INT NOT NULL DEFAULT 0", "被查詢次數"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料"),
        ("created_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "投稿時間")], ["KEY ix_status (status)"]),
    ("kb_device", "長照輔具知識", [
        ("id", "INT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("name", "VARCHAR(80) NOT NULL", "輔具名稱"),
        ("keywords", "VARCHAR(200) NOT NULL DEFAULT ''", "關鍵字（逗號分隔）"),
        ("target", "VARCHAR(200) NOT NULL DEFAULT ''", "適用對象"),
        ("subsidy", "VARCHAR(300) NOT NULL DEFAULT ''", "補助說明（請以各縣市長照中心公告為準）"),
        ("howto", "TEXT", "使用重點"),
        ("url", "VARCHAR(400) NOT NULL DEFAULT ''", "影片或說明網址"),
        ("active", "TINYINT NOT NULL DEFAULT 1", "上架"),
        ("hits", "INT NOT NULL DEFAULT 0", "被查詢次數"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料")], []),
    ("kb_job", "長照人力需求（職缺卡片；過期自動下架）", [
        ("id", "INT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("area", "VARCHAR(40) NOT NULL DEFAULT ''", "區域（例：新北樹林）"),
        ("org", "VARCHAR(80) NOT NULL DEFAULT ''", "機構／案場類型"),
        ("title", "VARCHAR(120) NOT NULL DEFAULT ''", "職缺名稱"),
        ("shift", "VARCHAR(120) NOT NULL DEFAULT ''", "時段"),
        ("pay", "VARCHAR(80) NOT NULL DEFAULT ''", "薪資"),
        ("contact", "VARCHAR(200) NOT NULL DEFAULT ''", "聯絡方式"),
        ("note", "TEXT", "其他說明"),
        ("expire_on", "DATE NULL", "到期日（過了就不再回覆）"),
        ("author", "VARCHAR(100) NOT NULL DEFAULT ''", "張貼者"),
        ("user_id", "VARCHAR(40) NOT NULL DEFAULT ''", "張貼者 ID"),
        ("status", "VARCHAR(10) NOT NULL DEFAULT 'pending'", "pending 待審核、approved 已上架、rejected 不採用"),
        ("hits", "INT NOT NULL DEFAULT 0", "被查詢次數"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料"),
        ("created_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "張貼時間")], ["KEY ix_status (status, expire_on)"]),
    ("kb_alias", "同義詞（長照圈口語、簡稱對應到標準關鍵字）", [
        ("word", "VARCHAR(30) NOT NULL PRIMARY KEY", "口語／簡稱（例：移位帶、單一級）"),
        ("canon", "VARCHAR(30) NOT NULL", "標準關鍵字（例：移位、考題）")], []),
    ("kb_faq", "常見問答（群組公約、報名方式等固定回答）", [
        ("id", "INT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("keywords", "VARCHAR(200) NOT NULL", "關鍵字（逗號分隔，任一個符合就回答）"),
        ("question", "VARCHAR(200) NOT NULL DEFAULT ''", "問題"),
        ("answer", "TEXT", "回答"),
        ("active", "TINYINT NOT NULL DEFAULT 1", "上架"),
        ("hits", "INT NOT NULL DEFAULT 0", "被詢問次數"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料")], []),
    ("bot_quiz", "群組刷題紀錄（誰答了哪一題、對不對）", [
        ("id", "BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY", "流水號"),
        ("gid", "VARCHAR(40) NOT NULL DEFAULT ''", "群組 ID"),
        ("user_id", "VARCHAR(40) NOT NULL", "作答者"),
        ("qid", "INT NOT NULL", "題目"),
        ("picked", "TINYINT NOT NULL", "選了第幾個"),
        ("ok", "TINYINT NOT NULL", "答對"),
        ("at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP", "時間"),
        ("demo", "TINYINT NOT NULL DEFAULT 0", "虛擬範例資料")], ["KEY ix_user (user_id)", "KEY ix_at (at)"]),
]


UPGRADE_COLS = {}


def ddl():
    out = []
    for name, title, cols, extra in TABLES:
        body = ["  `%s` %s COMMENT '%s'" % (c, t, d.replace("'", "''")) for c, t, d in cols]
        body += ["  " + x for x in extra]
        out.append("CREATE TABLE IF NOT EXISTS `%s` (\n%s\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 "
                   "COLLATE=utf8mb4_unicode_ci COMMENT='%s'" % (name, ",\n".join(body), title))
        for c, t, d in cols:
            if c in UPGRADE_COLS.get(name, ()):
                out.append("ALTER TABLE `%s` ADD COLUMN IF NOT EXISTS `%s` %s COMMENT '%s'"
                           % (name, c, t, d.replace("'", "''")))
    return out
