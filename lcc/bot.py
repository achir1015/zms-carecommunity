"""長照小幫手的大腦：收到 LINE Webhook 事件 → 記錄 → 判斷要不要回、回什麼。

真正的 LINE 群組與「虛擬測試群組」共用這一份程式（虛擬群組不呼叫 LINE，只把回覆存起來給畫面顯示），
所以在虛擬群組測得到的行為，就是正式群組的行為。

群組安靜模式（預設開）：只有「叫小幫手」才回覆——
  1. 開頭是觸發詞（小幫手、長照小幫手…）
  2. @提及機器人
  3. # 開頭的指令（#考題、#分享、#徵才、#群組ID…）
一對一聊天（加官方帳號好友）每句都會回。
"""
import datetime
import json
import random
import re
import urllib.parse

from . import flex
from .line_api import LineError

UNIT_WORDS = ["身體照顧", "生活照顧", "家庭支持", "緊急及意外事件處理", "職業倫理", "家務處理", "工作倫理與職業道德",
              "職業安全衛生", "環境保護", "節能減碳"]
JOB_FIELDS = {"地區": "area", "區域": "area", "地點": "area", "單位": "org", "機構": "org", "案場": "org",
              "職缺": "title", "職稱": "title", "時段": "shift", "時間": "shift", "班別": "shift", "薪資": "pay",
              "薪水": "pay", "待遇": "pay", "聯絡": "contact", "聯絡方式": "contact", "電話": "contact", "說明": "note",
              "備註": "note"}


def _src(ev):
    s = ev.get("source") or {}
    return s.get("groupId") or s.get("roomId") or "", s.get("userId") or "", s.get("type") or "user"


class Bot:
    def __init__(self, db, cfg, line=None, demo=0):
        self.db = db
        self.cfg = cfg
        self.line = line              # None＝虛擬群組（不呼叫 LINE）
        self.demo = demo

    # ================================================================ 記錄
    def _save_msg(self, gid, uid, direction, kind, text, raw=None, module=""):
        self.db.exec("INSERT INTO ln_message (gid, user_id, direction, kind, text, raw, module, demo) "
                     "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                     (gid, uid, direction, kind, (text or "")[:4000],
                      json.dumps(raw, ensure_ascii=False) if raw is not None else None, module, self.demo))

    def ensure_group(self, gid):
        if not gid:
            return
        if not self.db.value("SELECT 1 FROM ln_group WHERE gid=%s", (gid,)):
            name, pic, cnt = "", "", 0
            if self.line:
                try:
                    s = self.line.group_summary(gid)
                    name, pic = s.get("groupName", ""), s.get("pictureUrl", "")
                    cnt = self.line.group_count(gid)
                except LineError:
                    pass
            main = 0 if self.db.value("SELECT 1 FROM ln_group WHERE is_main=1 AND virtual=0") else 1
            self.db.exec("INSERT INTO ln_group (gid, name, picture, members, is_main, virtual, demo) "
                         "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                         (gid, name, pic, cnt, main if self.line else 0, 0 if self.line else 1, self.demo))
        else:
            self.db.exec("UPDATE ln_group SET status='in' WHERE gid=%s AND status<>'in'", (gid,))

    def member_name(self, gid, uid):
        if not uid:
            return "大家"
        r = self.db.row("SELECT name FROM ln_member WHERE gid=%s AND user_id=%s", (gid, uid))
        if r and r["name"]:
            return r["name"]
        name, pic = "", ""
        if self.line and gid:
            try:
                p = self.line.group_member(gid, uid)
                name, pic = p.get("displayName", ""), p.get("pictureUrl", "")
            except LineError:
                pass
        if gid:
            self.db.exec("INSERT INTO ln_member (gid, user_id, name, picture, demo) VALUES (%s, %s, %s, %s, %s) "
                         "ON DUPLICATE KEY UPDATE name=IF(%s<>'', %s, name), picture=IF(%s<>'', %s, picture)",
                         (gid, uid, name, pic, self.demo, name, name, pic, pic))
        return name or "夥伴"

    def _touch(self, gid, uid, used_bot=False):
        if gid:
            self.db.exec("UPDATE ln_group SET last_at=NOW() WHERE gid=%s", (gid,))
        if gid and uid:
            self.member_name(gid, uid)
            self.db.exec("UPDATE ln_member SET msgs=msgs+%s, bot_uses=bot_uses+%s, last_at=NOW() WHERE gid=%s AND user_id=%s",
                         (0 if used_bot == "pb" else 1, 1 if used_bot else 0, gid, uid))

    # ================================================================ 入口
    def handle(self, ev):
        """處理一個 Webhook 事件，回傳 (要回覆的訊息陣列, 功能代號)。"""
        t = ev.get("type")
        gid, uid, stype = _src(ev)
        if t == "join":
            self.ensure_group(gid)
            self._save_msg(gid, "", "in", "join", "機器人被邀請進群組", ev)
            msgs = [flex.text("大家好，我是%s 🌱\n群組 ID 已經記錄好了。\n想刷題、查輔具、找職缺、看經驗分享，輸入「小幫手」就會跳出選單！"
                              % self.cfg.get("bot_name", "長照小幫手"))]
            return self._out(gid, msgs, "join")
        if t == "leave":
            self.db.exec("UPDATE ln_group SET status='left' WHERE gid=%s", (gid,))
            self._save_msg(gid, "", "in", "leave", "機器人被移出群組", ev)
            return [], ""
        if t == "memberJoined":
            self.ensure_group(gid)
            names = [self.member_name(gid, m.get("userId")) for m in (ev.get("joined") or {}).get("members", [])]
            self._save_msg(gid, "", "in", "memberJoined", "新成員加入：" + "、".join(names), ev)
            if not self.cfg.get("welcome_on"):
                return [], ""
            txt = (self.cfg.get("welcome_text") or "").replace("{name}", "、".join(n for n in names if n) or "新朋友")
            return self._out(gid, [flex.text(txt, [flex.qr("小幫手選單", "m=menu"), flex.qr("刷一題", "m=exam")])], "welcome")
        if t == "memberLeft":
            self._save_msg(gid, "", "in", "memberLeft", "成員離開", ev)
            return [], ""
        if t == "follow":
            self._save_msg("", uid, "in", "follow", "加為好友", ev)
            return self._out("", [flex.menu(self.cfg.get("bot_name", "長照小幫手"), self.cfg)], "menu")
        if t == "postback":
            self.ensure_group(gid)
            data = (ev.get("postback") or {}).get("data", "")
            self._save_msg(gid, uid, "in", "postback", data, ev)
            self._touch(gid, uid, "pb")
            msgs, mod = self.on_postback(gid, uid, data)
            return self._out(gid, msgs, mod)
        if t == "message":
            self.ensure_group(gid)
            m = ev.get("message") or {}
            kind = m.get("type", "")
            text = m.get("text", "") if kind == "text" else "[%s]" % {"sticker": "貼圖", "image": "圖片", "video": "影片",
                                                                        "audio": "語音", "file": "檔案", "location": "位置"}.get(kind, kind)
            self._save_msg(gid, uid, "in", kind, text, ev)
            if kind != "text":
                self._touch(gid, uid)
                return [], ""
            called, rest = self.called(m, stype)
            self._touch(gid, uid, called)
            if not called:
                return [], ""
            msgs, mod = self.on_text(gid, uid, rest, explicit=True)
            return self._out(gid, msgs, mod)
        return [], ""

    def _out(self, gid, msgs, module):
        for m in msgs:
            self._save_msg(gid, "", "out", m.get("type", "text"), flex.alt_of(m), m, module)
        return msgs, module

    def called(self, m, stype):
        """這句話是不是在叫小幫手？回傳 (是否, 去掉觸發詞後的內容)。"""
        text = (m.get("text") or "").strip()
        if stype == "user" or not self.cfg.get("quiet_mode"):
            return True, self.strip_trigger(text)[1]
        mention = (m.get("mention") or {}).get("mentionees") or []
        if any(x.get("isSelf") for x in mention):
            for x in sorted(mention, key=lambda x: -int(x.get("index", 0))):
                if x.get("isSelf"):
                    i, n = int(x.get("index", 0)), int(x.get("length", 0))
                    text = text[:i] + text[i + n:]
            return True, text.strip()
        hit, rest = self.strip_trigger(text)
        if hit:
            return True, rest
        if text.startswith(("#", "＃")):
            return True, text
        return False, text

    def strip_trigger(self, text):
        words = sorted([w.strip() for w in str(self.cfg.get("trigger_words") or "").replace("，", ",").split(",") if w.strip()],
                       key=len, reverse=True)
        bot = "@" + str(self.cfg.get("bot_name") or "")
        for w in words + [bot]:
            if w and text.startswith(w):
                return True, text[len(w):].lstrip(" ，,:：　")
        return False, text

    # ================================================================ 文字指令
    def aliases(self):
        return {r["word"]: r["canon"] for r in self.db.rows("SELECT word, canon FROM kb_alias")}

    def on_text(self, gid, uid, text, explicit=False):
        c = self.cfg
        t = text.strip().lstrip("#＃").strip()
        al = self.aliases()
        head, _, rest = re.split(r"[\s　]", t, 1)[0], None, ""
        parts = re.split(r"[\s　]+", t, 1)
        head, rest = (parts[0], parts[1] if len(parts) > 1 else "")
        # 「刷題身體照顧」這種黏在一起的寫法：找最長的開頭關鍵字
        canon = al.get(head, head)
        if canon not in ("考題", "經驗", "輔具", "職缺", "幫助", "分享", "徵才"):
            for w in sorted(list(al) + ["考題", "經驗", "輔具", "職缺", "分享", "徵才"], key=len, reverse=True):
                if t.startswith(w) and len(w) >= 2:
                    canon, rest = al.get(w, w), t[len(w):].strip()
                    break
        if not t or canon == "幫助":
            return [flex.menu(c.get("bot_name", "長照小幫手"), c)], "menu"
        low = t.replace(" ", "").lower()
        if low in ("群組id", "群組編號", "groupid") and c.get("gid_cmd"):
            return [flex.text("這個群組的 ID 是：\n%s\n（管理者可以在「資料助秘長照社群經營」的群組畫面看到同樣的 ID）" % (gid or "（一對一聊天沒有群組 ID）"))], "gid"
        if low in ("成績", "我的成績"):
            return [self.score_text(gid, uid)], "exam"
        if low in ("排行", "排行榜", "刷題排行"):
            return [self.rank_text(gid)], "exam"
        if canon == "考題" and c.get("mod_exam"):
            return self.quiz_msgs(rest), "exam"
        if canon == "分享" and c.get("mod_exp"):
            return [self.submit_exp(gid, uid, rest)], "exp"
        if canon == "徵才" and c.get("mod_job"):
            return [self.submit_job(gid, uid, rest)], "job"
        if canon == "經驗" and c.get("mod_exp"):
            return self.exp_msgs(rest), "exp"
        if canon == "輔具" and c.get("mod_device"):
            return self.device_msgs(rest), "device"
        if canon == "職缺" and c.get("mod_job"):
            return self.job_msgs(rest), "job"
        # 沒有指令：用關鍵字找常見問答、輔具、經驗
        if c.get("mod_faq"):
            r = self.faq_match(t)
            if r:
                return [flex.text(r["answer"], [flex.qr("小幫手選單", "m=menu")])], "faq"
        terms = self.expand(t, al)
        if c.get("mod_device"):
            rows = self.find_devices(terms, strict=True)
            if rows:
                return [flex.device_cards(rows)], "device"
        if c.get("mod_exp"):
            rows = self.find_exps(terms, strict=True)
            if rows:
                return [flex.exp_cards(rows)], "exp"
        if c.get("mod_ai") and c.get("ai_key"):
            return [self.ai_answer(gid, t)], "ai"
        return [flex.text("我還聽不懂「%s」😅\n試試：小幫手 考題／輔具 移位／職缺 樹林／經驗 翻身" % flex.cut(t, 30),
                          [flex.qr("小幫手選單", "m=menu")])], "menu"

    def expand(self, text, al):
        """把一句話裡出現的口語換成標準關鍵字（移位帶 → 移位），一起拿去找。"""
        terms = set()
        for w, cn in al.items():
            if w in text:
                terms.update([w, cn])
        for w in set(al.values()):
            if w in text:
                terms.add(w)
        for tok in re.split(r"[\s　，,。？?！!、]+", text):
            if 2 <= len(tok) <= 8:
                terms.add(tok)
        return [x for x in terms if x not in ("小幫手", "請問", "怎麼", "什麼")]

    # ---------------------------------------------------------------- 考題
    def quiz_msgs(self, rest=""):
        unit = next((u for u in UNIT_WORDS if rest and (u in rest or rest in u)), "")
        q = self.pick_question(unit)
        if not q:
            return [flex.text("題庫目前沒有題目，請管理者到「知識庫 → 考題」新增。")]
        total = self.db.value("SELECT COUNT(*) FROM kb_exam WHERE active=1")
        self.db.exec("UPDATE kb_exam SET asked=asked+1 WHERE id=%s", (q["id"],))
        return [flex.quiz(q, total)]

    def pick_question(self, unit=""):
        where, args = "active=1", []
        if unit:
            where += " AND unit=%s"
            args.append(unit)
        n = self.db.value("SELECT COUNT(*) FROM kb_exam WHERE " + where, tuple(args)) or 0
        if not n:
            return None
        return self.db.row("SELECT * FROM kb_exam WHERE %s LIMIT 1 OFFSET %d" % (where, random.randrange(n)), tuple(args))

    def answer(self, gid, uid, qid, picked):
        q = self.db.row("SELECT * FROM kb_exam WHERE id=%s", (qid,))
        if not q or picked not in (1, 2, 3, 4):
            return [flex.text("這一題已經不在題庫裡了，再刷一題吧！", [flex.qr("下一題", "q=next")])]
        ok = int(picked == int(q["answer"]))
        self.db.exec("INSERT INTO bot_quiz (gid, user_id, qid, picked, ok, demo) VALUES (%s, %s, %s, %s, %s, %s)",
                     (gid, uid, qid, picked, ok, self.demo))
        if ok:
            self.db.exec("UPDATE kb_exam SET correct=correct+1 WHERE id=%s", (qid,))
        st = self.db.row("SELECT COUNT(*) n, SUM(ok) k FROM bot_quiz WHERE qid=%s", (qid,))
        stats = {"n": int(st["n"] or 0), "rate": int(round(100 * float(st["k"] or 0) / max(1, int(st["n"] or 0))))}
        return [flex.quiz_result(q, picked, ok, self.member_name(gid, uid), stats)]

    def score_text(self, gid, uid):
        r = self.db.row("SELECT COUNT(*) n, SUM(ok) k FROM bot_quiz WHERE user_id=%s", (uid,))
        n, k = int(r["n"] or 0), int(r["k"] or 0)
        if not n:
            return flex.text("你還沒有作答紀錄喔，輸入「小幫手 考題」開始刷題！", [flex.qr("刷一題", "m=exam")])
        weak = self.db.row("SELECT e.unit, COUNT(*) n, SUM(q.ok) k FROM bot_quiz q JOIN kb_exam e ON e.id=q.qid "
                           "WHERE q.user_id=%s GROUP BY e.unit HAVING n>=2 ORDER BY SUM(q.ok)/COUNT(*) LIMIT 1", (uid,))
        s = "📊 %s 的刷題成績\n共答 %d 題，答對 %d 題，答對率 %d%%" % (self.member_name(gid, uid), n, k, round(100 * k / n))
        if weak:
            s += "\n最需要加強：%s（答對率 %d%%）" % (weak["unit"], round(100 * float(weak["k"] or 0) / weak["n"]))
        return flex.text(s, [flex.qr("再刷一題", "m=exam"), flex.qr("刷題排行", text_="小幫手 排行")])

    def rank_text(self, gid):
        rows = self.db.rows("SELECT q.user_id, COUNT(*) n, SUM(q.ok) k, MAX(m.name) name FROM bot_quiz q "
                            "LEFT JOIN ln_member m ON m.user_id=q.user_id AND m.gid=q.gid WHERE q.gid=%s "
                            "AND q.at >= DATE_SUB(NOW(), INTERVAL 30 DAY) GROUP BY q.user_id ORDER BY k DESC, n DESC LIMIT 10", (gid,))
        if not rows:
            return flex.text("最近 30 天還沒有人刷題，搶頭香吧！", [flex.qr("刷一題", "m=exam")])
        medal = ["🥇", "🥈", "🥉"]
        lines = ["🏆 最近 30 天刷題排行"] + ["%s %s　答對 %d／%d" % (medal[i] if i < 3 else "%d." % (i + 1), r["name"] or "夥伴",
                                                               int(r["k"] or 0), r["n"]) for i, r in enumerate(rows)]
        return flex.text("\n".join(lines), [flex.qr("刷一題", "m=exam")])

    # ---------------------------------------------------------------- 經驗、輔具、職缺
    def _like(self, cols, terms):
        conds, args = [], []
        for t in terms:
            conds.append("(" + " OR ".join("%s LIKE %%s" % c for c in cols) + ")")
            args += ["%" + t + "%"] * len(cols)
        return " OR ".join(conds), args

    def find_exps(self, terms, strict=False):
        if not terms:
            return [] if strict else self.db.rows("SELECT * FROM kb_exp WHERE status='approved' ORDER BY id DESC LIMIT 5")
        w, a = self._like(["tag", "title"] if strict else ["tag", "title", "content"], terms)
        rows = self.db.rows("SELECT * FROM kb_exp WHERE status='approved' AND (%s) ORDER BY hits DESC, id DESC LIMIT 5" % w, tuple(a))
        if rows:
            self.db.exec("UPDATE kb_exp SET hits=hits+1 WHERE id IN (%s)" % ",".join(str(r["id"]) for r in rows))
        return rows

    def find_devices(self, terms, strict=False):
        if not terms:
            return [] if strict else self.db.rows("SELECT * FROM kb_device WHERE active=1 ORDER BY hits DESC, id LIMIT 5")
        w, a = self._like(["name", "keywords"] if strict else ["name", "keywords", "target", "howto"], terms)
        rows = self.db.rows("SELECT * FROM kb_device WHERE active=1 AND (%s) ORDER BY hits DESC, id LIMIT 5" % w, tuple(a))
        if rows:
            self.db.exec("UPDATE kb_device SET hits=hits+1 WHERE id IN (%s)" % ",".join(str(r["id"]) for r in rows))
        return rows

    def find_jobs(self, terms):
        base = "status='approved' AND (expire_on IS NULL OR expire_on >= CURDATE())"
        if terms:
            w, a = self._like(["area", "org", "title", "shift", "note"], terms)
            rows = self.db.rows("SELECT * FROM kb_job WHERE %s AND (%s) ORDER BY id DESC LIMIT 5" % (base, w), tuple(a))
        else:
            rows = self.db.rows("SELECT * FROM kb_job WHERE %s ORDER BY id DESC LIMIT 5" % base)
        if rows:
            self.db.exec("UPDATE kb_job SET hits=hits+1 WHERE id IN (%s)" % ",".join(str(r["id"]) for r in rows))
        return rows

    def exp_msgs(self, rest):
        rows = self.find_exps(self.expand(rest, self.aliases()) if rest else [])
        if not rows:
            return [flex.text("還沒有「%s」相關的經驗分享，歡迎第一個分享！\n格式：#分享 標題：內容" % rest,
                              [flex.qr("我要分享", text_="#分享 標題：內容")])]
        return [flex.exp_cards(rows)]

    def device_msgs(self, rest):
        rows = self.find_devices(self.expand(rest, self.aliases()) if rest else [])
        if not rows:
            return [flex.text("輔具資料庫還沒有「%s」，已經記下來請管理者補充，謝謝你！" % rest)]
        return [flex.device_cards(rows)]

    def job_msgs(self, rest):
        rows = self.find_jobs([x for x in re.split(r"[\s　，,]+", rest) if x] if rest else [])
        if not rows:
            return [flex.text("目前沒有%s的職缺。機構徵才請用：\n#徵才 地區：… 單位：… 時段：… 薪資：… 聯絡：…" % (("「%s」" % rest) if rest else ""),
                              [flex.qr("我要刊登", text_="#徵才 地區：  單位：  時段：  薪資：  聯絡：")])]
        return [flex.job_cards(rows)]

    def submit_exp(self, gid, uid, rest):
        rest = rest.strip()
        m = re.match(r"(?:標題)?[：:]?\s*([^：:\n]{2,40})[：:\n]\s*(.+)", rest, re.S)
        if not m or len(m.group(2).strip()) < 10:
            return flex.text("分享格式：\n#分享 標題：內容（內容至少 10 個字）\n例：#分享 翻身不扭腰：先把床升到腰的高度，雙腳前後站…")
        title, content = m.group(1).strip(), m.group(2).strip()
        tag = ",".join(sorted({cn for w, cn in self.aliases().items() if w in title + content} - {"幫助", "考題", "職缺"}))[:60]
        who = self.member_name(gid, uid)
        self.db.exec("INSERT INTO kb_exp (tag, title, content, author, user_id, demo) VALUES (%s, %s, %s, %s, %s, %s)",
                     (tag, title[:120], content[:3000], who, uid, self.demo))
        return flex.text("謝謝 %s 的分享！🙏\n「%s」已送給管理者審核，通過後大家查「經驗」就看得到。" % (who, title))

    def parse_job(self, rest):
        d = {}
        keys = "|".join(sorted(JOB_FIELDS, key=len, reverse=True))
        for m in re.finditer(r"(%s)\s*[：:]\s*(.*?)(?=(?:%s)\s*[：:]|$)" % (keys, keys), rest, re.S):
            v = m.group(2).strip(" \n，,；;")
            if v:
                d[JOB_FIELDS[m.group(1)]] = v
        return d

    def submit_job(self, gid, uid, rest):
        d = self.parse_job(rest)
        if not d.get("area") or not d.get("contact"):
            return flex.text("徵才格式（地區、聯絡一定要填）：\n#徵才 地區：新北樹林 單位：日照中心 職缺：照顧服務員 時段：週一到五 8-17 薪資：月薪 3.5 萬起 聯絡：02-1234-5678 王主任")
        days = int(self.cfg.get("job_days") or 30)
        exp = datetime.date.today() + datetime.timedelta(days=days)
        who = self.member_name(gid, uid)
        self.db.exec("INSERT INTO kb_job (area, org, title, shift, pay, contact, note, expire_on, author, user_id, demo) "
                     "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                     (d.get("area", "")[:40], d.get("org", "")[:80], d.get("title", "照顧服務員")[:120], d.get("shift", "")[:120],
                      d.get("pay", "")[:80], d.get("contact", "")[:200], d.get("note", "")[:1000], exp, who, uid, self.demo))
        return flex.text("收到 %s 的徵才資訊！管理者審核後會做成職缺卡片，刊登 %d 天（到 %s）。" % (who, days, exp))

    def faq_match(self, text):
        for r in self.db.rows("SELECT * FROM kb_faq WHERE active=1 ORDER BY id"):
            for k in str(r["keywords"]).replace("，", ",").split(","):
                k = k.strip()
                if k and k.lower() in text.lower():
                    self.db.exec("UPDATE kb_faq SET hits=hits+1 WHERE id=%s", (r["id"],))
                    return r
        return None

    # ---------------------------------------------------------------- AI
    def ai_answer(self, gid, text):
        limit = int(self.cfg.get("ai_daily_limit") or 0)
        used = self.db.value("SELECT COUNT(*) FROM ln_message WHERE gid=%s AND direction='out' AND module='ai' "
                             "AND at >= CURDATE()", (gid,)) or 0
        if limit and used >= limit:
            return flex.text("今天的 AI 問答次數用完了（每天 %d 次），明天再來問我喔！也可以先查「小幫手 經驗」。" % limit)
        from .ai import AiError, ask
        al = self.aliases()
        ctx = "\n".join("- %s：%s" % (r["title"], flex.cut(r["content"], 200)) for r in self.find_exps(self.expand(text, al))[:3])
        try:
            ans = ask(self.cfg.get("ai_key"), self.cfg.get("ai_model"), text, self.cfg.get("bot_name", "長照小幫手"), ctx)
        except AiError as e:
            return flex.text("AI 暫時無法回答（%s），請管理者檢查設定。" % e)
        return flex.text(ans + "\n\n🤖 AI 回答僅供參考", [flex.qr("小幫手選單", "m=menu")])

    # ================================================================ 按鈕（postback）
    def on_postback(self, gid, uid, data):
        q = dict(urllib.parse.parse_qsl(data))
        if q.get("q") == "ans":
            try:
                return self.answer(gid, uid, int(q.get("id", 0)), int(q.get("p", 0))), "exam"
            except ValueError:
                return [], ""
        if q.get("q") == "next":
            return self.quiz_msgs(q.get("u", "")), "exam"
        m = q.get("m", "")
        if m == "menu":
            return [flex.menu(self.cfg.get("bot_name", "長照小幫手"), self.cfg)], "menu"
        if m == "exam":
            return self.quiz_msgs(), "exam"
        if m == "device":
            return self.device_msgs(""), "device"
        if m == "job":
            return self.job_msgs(""), "job"
        if m == "exp":
            return self.exp_msgs(""), "exp"
        if m == "score":
            return [self.score_text(gid, uid)], "exam"
        return [], ""
