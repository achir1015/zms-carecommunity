"""虛擬測試範例：一個不會真的送到 LINE 的「長照學園（虛擬）」群組＋虛擬成員＋範例知識庫，
讓新手不用申請官方帳號就能練習發布訊息、跟小幫手互動、審核投稿。全部標記 demo=1，一鍵清除。
（內容是示範用，聯絡電話都是假的；補助規定請以各縣市長照管理中心公告為準。）
"""
import datetime
import json

from .bot import Bot
from .service import SANDBOX_GID

MEMBERS = [
    ("Usandbox0000000000000000000000001", "林美玲（版主）", "照服員"),
    ("Usandbox0000000000000000000000002", "陳小雯", "新人"),
    ("Usandbox0000000000000000000000003", "張阿德", "照服員"),
    ("Usandbox0000000000000000000000004", "黃督導", "機構"),
    ("Usandbox0000000000000000000000005", "李家屬", "家屬"),
    ("Usandbox0000000000000000000000006", "吳欣怡", "新人"),
    ("Usandbox0000000000000000000000007", "許志明", "照服員"),
    ("Usandbox0000000000000000000000008", "周日照中心", "機構"),
]

DEVICES = [
    ("移位腰帶", "移位,移位帶,轉位", "可以站但站不穩、需要一人協助轉位的長輩",
     "長照 2.0 輔具服務可申請補助，資格與額度依照專評估（洽各縣市長照管理中心或撥 1966）",
     "腰帶繫在長輩腰部、鬆緊可伸進一個手掌；照服員抓兩側把手，膝蓋抵住長輩膝蓋，喊口令一起起身轉身。"),
    ("移位滑板", "移位,轉位,床到輪椅", "無法站立、需要從床上平移到輪椅或便盆椅",
     "長照 2.0 輔具服務可申請補助，依照專評估",
     "輪椅拆掉靠床那側扶手、煞車固定；滑板一端墊在臀下、一端放輪椅座墊，協助長輩分段挪過去，不要硬拖。"),
    ("電動移位機", "移位,移位機,吊帶", "完全臥床、體重較重，人力搬運有受傷風險",
     "屬於較高額度品項，需照專或治療師評估；也可先租賃",
     "選對吊帶尺寸，四個掛勾都確認扣好再升起；升降時一手扶住長輩，避免旋轉撞到床欄。"),
    ("助行器", "助行,四腳拐,拐杖,走路", "可以走但平衡差、剛開完刀的長輩",
     "依照專評估可申請補助",
     "高度調到手肘微彎約 15～30 度；先推助行器、再跨患側腳、最後健側腳。"),
    ("便盆椅", "便盆,馬桶,如廁", "夜間如廁不便、走到廁所有跌倒風險",
     "依照專評估可申請補助",
     "放在床邊固定好煞車，椅面高度和床差不多；使用後立刻清潔，注意隱私。"),
    ("減壓氣墊床", "減壓,氣墊床,褥瘡,壓瘡", "長時間臥床、有壓力性損傷風險",
     "依照專評估可申請補助",
     "仍要每 2 小時協助翻身；注意幫浦是否正常運轉、管路有沒有折到，床單不要鋪太多層。"),
    ("洗澡椅", "洗澡,沐浴,洗澡椅", "站著洗澡會累或會滑倒的長輩",
     "依照專評估可申請補助",
     "椅腳要有防滑墊；先試水溫再沖，由上往下、由前往後洗，洗完馬上擦乾保暖。"),
]

EXPS = [
    ("翻身,減壓", "翻身不扭腰的小撇步", "先把床升到自己腰的高度，雙腳前後站、膝蓋微彎，用身體重心移動帶長輩翻過去，不要只用手臂拉。翻好後背部墊枕頭支撐。", "張阿德"),
    ("移位", "床到輪椅一次就上手", "輪椅和床呈 30～45 度、煞車鎖好、靠床那側腳踏板翻起來。先讓長輩坐到床緣雙腳踩地，喊『一、二、三』一起起身轉身坐下。", "林美玲（版主）"),
    ("管灌", "管灌前一定要做的三件事", "1. 抬高床頭至少 30 度；2. 反抽確認位置與消化情形；3. 灌完維持半坐臥 30 分鐘以上。有疑慮請先問護理師。", "許志明"),
    ("考題", "學科考前一週怎麼準備", "每天刷 50 題，把錯的題目抄下來；共同科目（職業安全、環保、節能）分數很好拿，不要放棄。", "林美玲（版主）"),
]

JOBS = [
    ("新北樹林", "日間照顧中心", "照顧服務員", "週一到週五 08:00-17:00", "月薪 3.5 萬起（範例）", "02-0000-0001 黃督導（範例）"),
    ("新北板橋", "居家服務單位", "居家照顧服務員", "時段可討論，可兼職", "時薪 230 元起（範例）", "02-0000-0002（範例）"),
    ("台北萬華", "住宿型長照機構", "大夜班照顧服務員", "22:00-08:00 輪班", "月薪 4 萬起（範例）", "02-0000-0003 周主任（範例）"),
]

CHAT = [
    ("Usandbox0000000000000000000000002", "大家好，我是新來的，下個月要考單一級，好緊張😣"),
    ("Usandbox0000000000000000000000001", "歡迎小雯！可以叫小幫手出題給你練習喔"),
    ("Usandbox0000000000000000000000002", "小幫手 考題"),
    ("Usandbox0000000000000000000000003", "請問有人用過移位滑板嗎？"),
    ("Usandbox0000000000000000000000003", "小幫手 輔具 移位滑板"),
    ("Usandbox0000000000000000000000004", "小幫手 職缺 樹林"),
    ("Usandbox0000000000000000000000005", "謝謝大家，我爸爸剛出院，學到好多"),
]


def load(svc):
    db = svc.db
    clear(svc)
    db.exec("INSERT INTO ln_group (gid, name, members, virtual, demo, note) VALUES (%s, %s, %s, 1, 1, %s)",
            (SANDBOX_GID, "長照學園（虛擬測試群組）", len(MEMBERS) + 1, "練習用，不會真的送到 LINE、不算訊息額度"))
    db.exec_many("INSERT INTO ln_member (gid, user_id, name, persona, demo, first_at, last_at) VALUES (%s, %s, %s, %s, 1, %s, %s)",
                 [(SANDBOX_GID, u, n, p, datetime.datetime.now() - datetime.timedelta(days=20 - i), datetime.datetime.now())
                  for i, (u, n, p) in enumerate(MEMBERS)])
    db.exec_many("INSERT INTO kb_device (name, keywords, target, subsidy, howto, demo) VALUES (%s, %s, %s, %s, %s, 1)", DEVICES)
    db.exec_many("INSERT INTO kb_exp (tag, title, content, author, status, demo) VALUES (%s, %s, %s, %s, 'approved', 1)", EXPS)
    db.exec("INSERT INTO kb_exp (tag, title, content, author, status, demo) VALUES ('約束', '夜間躁動不一定要約束', "
            "'先找原因：想上廁所、口渴、痛、環境太亮太吵。陪伴、調整環境往往比約束有效，真的需要時要依機構規範與家屬同意。', "
            "'吳欣怡', 'pending', 1)")
    exp = datetime.date.today() + datetime.timedelta(days=30)
    db.exec_many("INSERT INTO kb_job (area, org, title, shift, pay, contact, expire_on, author, status, demo) "
                 "VALUES (%s, %s, %s, %s, %s, %s, %s, '黃督導', 'approved', 1)", [j + (exp,) for j in JOBS])
    db.exec("INSERT INTO kb_job (area, org, title, shift, pay, contact, expire_on, author, status, demo) VALUES "
            "('桃園中壢', '居家服務', '照顧服務員', '早班', '面議（範例）', '03-000-0000（範例）', %s, '周日照中心', 'pending', 1)", (exp,))
    # 範例聊天：交給小幫手處理（和正式群組同一套規則）
    bot = Bot(db, svc.cfg(), line=None, demo=1)
    for uid, text in CHAT:
        bot.handle({"type": "message", "replyToken": "sandbox", "source": {"type": "group", "groupId": SANDBOX_GID, "userId": uid},
                    "message": {"id": "1", "type": "text", "text": text}})
    # 範例發布草稿
    drafts = [
        ("每日一題（範例）", "exam", {"intro": "早安！今天的單一級學科一題，大家來挑戰 💪"}),
        ("群組公約公告（範例）", "notice", {"title": "長照學園群組公約", "body": "1. 互相尊重\n2. 徵才請用 #徵才 格式\n3. 個案資料請去識別化\n4. 醫療問題以專業人員意見為準"}),
        ("讀書會活動（範例）", "event", {"title": "單一級學科線上讀書會", "body": "一起刷題、互相打氣！", "date": "每週三 20:00", "place": "LINE 群組通話", "signup": "在群組留言 +1"}),
    ]
    for title, tpl, data in drafts:
        msgs = svc.build_messages(tpl, data)
        db.exec("INSERT INTO ln_push (title, tpl, data, messages, targets, status, demo, created_by) VALUES "
                "(%s, %s, %s, %s, %s, 'draft', 1, %s)",
                (title, tpl, json.dumps(data, ensure_ascii=False), json.dumps(msgs, ensure_ascii=False),
                 json.dumps([SANDBOX_GID]), svc.uid))
    svc.log("demo_load")
    return {"members": len(MEMBERS), "devices": len(DEVICES), "exps": len(EXPS) + 1, "jobs": len(JOBS) + 1}


def clear(svc):
    db = svc.db
    for t in ("ln_message", "ln_member", "ln_push", "kb_exp", "kb_device", "kb_job", "kb_faq", "bot_quiz"):
        db.exec("DELETE FROM %s WHERE demo=1" % t)
    db.exec("DELETE FROM ln_message WHERE gid=%s", (SANDBOX_GID,))
    db.exec("DELETE FROM ln_member WHERE gid=%s", (SANDBOX_GID,))
    db.exec("DELETE FROM bot_quiz WHERE gid=%s", (SANDBOX_GID,))
    db.exec("DELETE FROM ln_group WHERE gid=%s OR demo=1", (SANDBOX_GID,))
    svc.log("demo_clear")
