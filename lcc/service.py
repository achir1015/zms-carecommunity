"""服務層：所有畫面功能的規則都在這裡檢查權限（畫面只負責顯示）。"""
import datetime
import json
import uuid

from . import flex
from .bot import Bot
from .core import Base, BizError, _j
from .line_api import Line, LineError

SANDBOX_GID = "Csandbox0000000000000000000000001"
TPL_NAMES = {"text": "純文字", "notice": "公告卡片", "event": "活動卡片", "job": "職缺卡片", "exam": "每日一題"}


def fmt(v):
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.date):
        return v.strftime("%Y-%m-%d")
    return v


def clean(rows):
    for r in rows:
        for k, v in list(r.items()):
            if isinstance(v, (datetime.date, datetime.datetime)):
                r[k] = fmt(v)
    return rows


class Svc(Base):
    # ================================================================ LINE 連線
    def line(self, cfg=None):
        cfg = cfg or self.cfg()
        return Line(cfg.get("channel_token")) if cfg.get("channel_token") else None

    def line_check(self):
        """檢查權杖：取得機器人名稱、ID，順便存起來（判斷 @提及要用）。"""
        self.need("LINE", 1)
        cfg = self.cfg()
        ln = self.line(cfg)
        if not ln:
            raise BizError("請先貼上頻道存取權杖")
        info = ln.bot_info()
        vals = {"bot_user_id": info.get("userId", ""), "bot_basic_id": info.get("basicId", "")}
        if info.get("displayName") and cfg.get("bot_name") in ("", "長照小幫手"):
            vals["bot_name"] = info["displayName"]
        for k, v in vals.items():
            self.db.exec("REPLACE INTO sys_meta (k, v) VALUES (%s, %s)", ("cfg:" + k, json.dumps(v, ensure_ascii=False)))
        out = {"bot": info}
        try:
            out["webhook"] = ln.get_webhook()
        except LineError as e:
            out["webhook_error"] = str(e)
        try:
            out["quota"] = self.quota(ln)
        except LineError as e:
            out["quota_error"] = str(e)
        return out

    def quota(self, ln=None):
        ln = ln or self.line()
        if not ln:
            used = self.db.value("SELECT COALESCE(SUM(cost),0) FROM ln_push WHERE status='sent' AND demo=0 AND "
                                 "DATE_FORMAT(sent_at,'%%Y-%%m')=DATE_FORMAT(NOW(),'%%Y-%%m') AND targets NOT LIKE %s",
                                 ("%Csandbox%",))
            return {"limit": int(self.cfg().get("free_quota") or 200), "used": int(used or 0), "estimated": True}
        q = ln.quota()
        c = ln.consumption()
        return {"limit": q.get("value") if q.get("type") == "limited" else None, "used": int(c.get("totalUsage") or 0),
                "estimated": False}

    # ================================================================ 群組、成員、訊息
    def groups(self):
        self.need("LINE", 1)
        rows = self.db.rows("SELECT g.*, (SELECT COUNT(*) FROM ln_member m WHERE m.gid=g.gid) known, "
                            "(SELECT COUNT(*) FROM ln_message x WHERE x.gid=g.gid AND x.at>=CURDATE()) today "
                            "FROM ln_group g ORDER BY g.virtual, g.is_main DESC, g.joined_at")
        return clean(rows)

    def group_save(self, d):
        self.need("LINE")
        gid = d.get("gid") or ""
        if not self.db.value("SELECT 1 FROM ln_group WHERE gid=%s", (gid,)):
            raise BizError("找不到群組")
        if d.get("is_main"):
            self.db.exec("UPDATE ln_group SET is_main=0")
        self.db.exec("UPDATE ln_group SET name=%s, note=%s, is_main=%s, members=%s WHERE gid=%s",
                     ((d.get("name") or "")[:100], (d.get("note") or "")[:400], int(bool(d.get("is_main"))),
                      int(d.get("members") or 0), gid))
        self.log("group_save", gid)

    def group_refresh(self, gid):
        """向 LINE 重新查詢群組名稱、圖片、人數。"""
        self.need("LINE", 1)
        ln = self.line()
        if not ln:
            raise BizError("請先到「LINE 連線」設定頻道存取權杖")
        s = ln.group_summary(gid)
        n = ln.group_count(gid)
        self.db.exec("UPDATE ln_group SET name=%s, picture=%s, members=%s, status='in' WHERE gid=%s",
                     (s.get("groupName", ""), s.get("pictureUrl", ""), n, gid))
        return {"name": s.get("groupName", ""), "members": n}

    def group_add(self, gid, name=""):
        """已經知道群組 ID（例如從別的系統拿到）也可以手動加入。"""
        self.need("LINE")
        gid = (gid or "").strip()
        if not (gid.startswith("C") and len(gid) == 33):
            raise BizError("群組 ID 是 C 開頭、共 33 個字元")
        self.db.exec("INSERT IGNORE INTO ln_group (gid, name) VALUES (%s, %s)", (gid, name or ""))
        try:
            self.group_refresh(gid)
        except (LineError, BizError):
            pass

    def group_delete(self, gid):
        self.need("LINE")
        if gid == SANDBOX_GID:
            raise BizError("虛擬測試群組請到「虛擬測試」清除")
        self.db.exec("DELETE FROM ln_group WHERE gid=%s", (gid,))
        self.log("group_delete", gid)

    def members(self, gid):
        self.need("LINE", 1)
        return clean(self.db.rows("SELECT * FROM ln_member WHERE gid=%s ORDER BY last_at DESC", (gid,)))

    def member_persona(self, gid, uid, persona):
        self.need("LINE")
        self.db.exec("UPDATE ln_member SET persona=%s WHERE gid=%s AND user_id=%s", ((persona or "")[:10], gid, uid))

    def messages(self, gid="", limit=200, before=0, module=""):
        self.need("BOT", 1)
        where, args = ["1=1"], []
        if gid:
            where.append("m.gid=%s")
            args.append(gid)
        if before:
            where.append("m.id<%s")
            args.append(int(before))
        if module:
            where.append("m.module=%s")
            args.append(module)
        rows = self.db.rows("SELECT m.id, m.gid, m.user_id, m.direction, m.kind, m.text, m.module, m.at, mb.name, mb.picture "
                            "FROM ln_message m LEFT JOIN ln_member mb ON mb.gid=m.gid AND mb.user_id=m.user_id WHERE %s "
                            "ORDER BY m.id DESC LIMIT %d" % (" AND ".join(where), min(int(limit), 500)), tuple(args))
        return clean(rows)

    def message_raw(self, mid):
        self.need("BOT", 1)
        r = self.db.row("SELECT raw FROM ln_message WHERE id=%s", (mid,))
        return _j(r["raw"], {}) if r else {}

    # ================================================================ 總覽
    def dashboard(self):
        cfg = self.cfg()
        d = {"connected": bool(cfg.get("channel_token") and cfg.get("channel_secret")), "bot_name": cfg.get("bot_name"),
             "basic_id": cfg.get("bot_basic_id")}
        d["main"] = clean(self.db.rows("SELECT * FROM ln_group WHERE is_main=1 LIMIT 1"))
        d["groups"] = self.db.value("SELECT COUNT(*) FROM ln_group WHERE virtual=0 AND status='in'")
        d["today_in"] = self.db.value("SELECT COUNT(*) FROM ln_message WHERE direction='in' AND at>=CURDATE()")
        d["today_bot"] = self.db.value("SELECT COUNT(*) FROM ln_message WHERE direction='out' AND at>=CURDATE()")
        d["pending_exp"] = self.db.value("SELECT COUNT(*) FROM kb_exp WHERE status='pending'")
        d["pending_job"] = self.db.value("SELECT COUNT(*) FROM kb_job WHERE status='pending'")
        d["scheduled"] = self.db.value("SELECT COUNT(*) FROM ln_push WHERE status='scheduled'")
        d["exam_total"] = self.db.value("SELECT COUNT(*) FROM kb_exam WHERE active=1")
        d["quiz_week"] = self.db.value("SELECT COUNT(*) FROM bot_quiz WHERE at>=DATE_SUB(NOW(), INTERVAL 7 DAY)")
        d["modules"] = self.db.rows("SELECT module, COUNT(*) n FROM ln_message WHERE direction='out' AND module<>'' AND "
                                    "at>=DATE_SUB(NOW(), INTERVAL 30 DAY) GROUP BY module ORDER BY n DESC")
        d["daily"] = clean(self.db.rows("SELECT DATE(at) d, SUM(direction='in') i, SUM(direction='out') o FROM ln_message "
                                        "WHERE at>=DATE_SUB(CURDATE(), INTERVAL 13 DAY) GROUP BY DATE(at) ORDER BY d"))
        d["top_members"] = self.db.rows("SELECT name, msgs, bot_uses FROM ln_member ORDER BY msgs DESC LIMIT 8")
        try:
            d["quota"] = self.quota()
        except LineError as e:
            d["quota"] = {"error": str(e)}
        return d

    # ================================================================ 發布訊息
    def pushes(self):
        self.need("PUSH", 1)
        rows = clean(self.db.rows("SELECT * FROM ln_push ORDER BY id DESC LIMIT 300"))
        for r in rows:
            r["data"] = _j(r["data"], {})
            r["targets"] = _j(r["targets"], [])
            r["messages"] = _j(r["messages"], [])
        return rows

    def build_messages(self, tpl, data):
        exam = None
        if tpl == "exam":
            qid = int(data.get("qid") or 0)
            exam = self.db.row("SELECT * FROM kb_exam WHERE id=%s", (qid,)) if qid else Bot(self.db, self.cfg()).pick_question(
                data.get("unit") or "")
            if exam:
                data["qid"] = exam["id"]
        try:
            msgs = flex.build_push(tpl, data, exam)
        except ValueError as e:
            raise BizError(str(e))
        if tpl == "text" and not (data.get("text") or "").strip():
            raise BizError("請輸入訊息內容")
        return msgs

    def push_preview(self, d):
        self.need("PUSH", 1)
        data = d.get("data") or {}
        msgs = self.build_messages(d.get("tpl") or "text", data)
        return {"messages": msgs, "data": data, "cost": self.cost(d.get("targets") or [], len(msgs))}

    def cost(self, targets, n_msgs=1):
        """推播費用：送到群組時，群組裡每一個人算一則（同一次送多則訊息只算一次）。虛擬群組不算。"""
        total = 0
        for gid in targets:
            g = self.db.row("SELECT members, virtual FROM ln_group WHERE gid=%s", (gid,))
            if g and not g["virtual"]:
                total += max(1, int(g["members"] or 0))
        return total

    def push_save(self, d):
        self.need("PUSH")
        tpl = d.get("tpl") or "text"
        if tpl not in TPL_NAMES:
            raise BizError("不認識的樣板")
        data = d.get("data") or {}
        msgs = self.build_messages(tpl, data)
        targets = [g for g in (d.get("targets") or []) if self.db.value("SELECT 1 FROM ln_group WHERE gid=%s", (g,))]
        sched = (d.get("schedule_at") or "").replace("T", " ")[:16] or None
        status = "scheduled" if sched and d.get("schedule") else "draft"
        if status == "scheduled" and not targets:
            raise BizError("請勾選要送到哪個群組")
        title = (d.get("title") or "").strip() or flex.cut(flex.alt_of(msgs[0]), 40)
        vals = (title[:120], tpl, json.dumps(data, ensure_ascii=False), json.dumps(msgs, ensure_ascii=False),
                json.dumps(targets), status, sched, self.cost(targets, len(msgs)))
        pid = int(d.get("id") or 0)
        if pid:
            if self.db.value("SELECT status FROM ln_push WHERE id=%s", (pid,)) == "sent":
                raise BizError("已送出的訊息不能修改，請按「再用一次」")
            self.db.exec("UPDATE ln_push SET title=%s, tpl=%s, data=%s, messages=%s, targets=%s, status=%s, schedule_at=%s, "
                         "cost=%s WHERE id=%s", vals + (pid,))
        else:
            pid = self.db.exec("INSERT INTO ln_push (title, tpl, data, messages, targets, status, schedule_at, cost, created_by) "
                               "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", vals + (self.uid,))
        self.log("push_save", pid, title)
        return pid

    def push_delete(self, pid):
        self.need("PUSH")
        self.db.exec("DELETE FROM ln_push WHERE id=%s AND status<>'sent'", (pid,))

    def push_send(self, pid):
        """立刻送出。真的群組用 LINE 推播（會算額度）；虛擬群組只寫進訊息紀錄。"""
        self.need("PUSH")
        return self._send(pid)

    def _send(self, pid):
        p = self.db.row("SELECT * FROM ln_push WHERE id=%s", (pid,))
        if not p:
            raise BizError("找不到這則訊息")
        if p["status"] == "sent":
            raise BizError("這則已經送出過了")
        msgs = _j(p["messages"], [])
        targets = _j(p["targets"], [])
        if not targets:
            raise BizError("請勾選要送到哪個群組")
        ln = None
        results, ok_any, cost = [], False, 0
        for gid in targets:
            g = self.db.row("SELECT * FROM ln_group WHERE gid=%s", (gid,))
            if not g:
                results.append("%s：群組不存在" % gid)
                continue
            if g["virtual"]:
                for m in msgs:
                    self.db.exec("INSERT INTO ln_message (gid, direction, kind, text, raw, module, demo) VALUES "
                                 "(%s, 'out', %s, %s, %s, 'push', %s)",
                                 (gid, m.get("type"), flex.alt_of(m), json.dumps(m, ensure_ascii=False), g["demo"]))
                results.append("%s：已送到虛擬群組（不算額度）" % (g["name"] or gid))
                ok_any = True
                continue
            ln = ln or self.line()
            if not ln:
                results.append("%s：還沒設定頻道存取權杖" % (g["name"] or gid))
                continue
            try:
                ln.push(gid, msgs, retry_key=str(uuid.uuid5(uuid.NAMESPACE_URL, "lcc-push-%s-%s" % (pid, gid))))
                for m in msgs:
                    self.db.exec("INSERT INTO ln_message (gid, direction, kind, text, raw, module) VALUES "
                                 "(%s, 'out', %s, %s, %s, 'push')", (gid, m.get("type"), flex.alt_of(m), json.dumps(m, ensure_ascii=False)))
                cost += max(1, int(g["members"] or 0))
                results.append("%s：已送出" % (g["name"] or gid))
                ok_any = True
            except LineError as e:
                results.append("%s：失敗－%s" % (g["name"] or gid, e))
        self.db.exec("UPDATE ln_push SET status=%s, sent_at=IF(%s, NOW(), sent_at), cost=%s, result=%s WHERE id=%s",
                     ("sent" if ok_any else "failed", ok_any, cost, "\n".join(results), pid))
        self.log("push_send", pid, "\n".join(results))
        return {"ok": ok_any, "results": results}

    def push_copy(self, pid):
        self.need("PUSH")
        p = self.db.row("SELECT * FROM ln_push WHERE id=%s", (pid,))
        if not p:
            raise BizError("找不到這則訊息")
        return self.db.exec("INSERT INTO ln_push (title, tpl, data, messages, targets, status, cost, created_by) VALUES "
                            "(%s, %s, %s, %s, %s, 'draft', %s, %s)",
                            ("（複製）" + p["title"], p["tpl"], p["data"], p["messages"], p["targets"], p["cost"], self.uid))

    def due_pushes(self):
        return [r["id"] for r in self.db.rows("SELECT id FROM ln_push WHERE status='scheduled' AND schedule_at<=NOW()")]

    # ================================================================ 知識庫
    KB = {
        "exam": ("kb_exam", ["unit", "stem", "opt1", "opt2", "opt3", "opt4", "answer", "explain_text", "active"]),
        "exp": ("kb_exp", ["tag", "title", "content", "author", "status"]),
        "device": ("kb_device", ["name", "keywords", "target", "subsidy", "howto", "url", "active"]),
        "job": ("kb_job", ["area", "org", "title", "shift", "pay", "contact", "note", "expire_on", "author", "status"]),
        "faq": ("kb_faq", ["keywords", "question", "answer", "active"]),
    }

    def kb_list(self, kind, q="", status="", limit=300, offset=0):
        self.need("KB", 1)
        if kind == "alias":
            return self.db.rows("SELECT * FROM kb_alias ORDER BY canon, word")
        table, cols = self.KB[kind]
        where, args = ["1=1"], []
        if q:
            tcols = [c for c in cols if c not in ("answer", "active", "status", "expire_on")]
            where.append("(" + " OR ".join("%s LIKE %%s" % c for c in tcols) + ")")
            args += ["%" + q + "%"] * len(tcols)
        if status:
            if kind == "exam":
                where.append("unit=%s")
            else:
                where.append("status=%s")
            args.append(status)
        total = self.db.value("SELECT COUNT(*) FROM %s WHERE %s" % (table, " AND ".join(where)), tuple(args))
        rows = self.db.rows("SELECT * FROM %s WHERE %s ORDER BY %s LIMIT %d OFFSET %d"
                            % (table, " AND ".join(where), "id" if kind == "exam" else "id DESC", min(int(limit), 500),
                               int(offset)), tuple(args))
        return {"rows": clean(rows), "total": total}

    def kb_save(self, kind, d):
        self.need("KB")
        if kind == "alias":
            w, c = (d.get("word") or "").strip()[:30], (d.get("canon") or "").strip()[:30]
            if not w or not c:
                raise BizError("口語與標準關鍵字都要填")
            if d.get("old") and d["old"] != w:
                self.db.exec("DELETE FROM kb_alias WHERE word=%s", (d["old"],))
            self.db.exec("REPLACE INTO kb_alias (word, canon) VALUES (%s, %s)", (w, c))
            return w
        table, cols = self.KB[kind]
        vals = {c: d.get(c) for c in cols if c in d}
        if kind == "exam":
            if not (vals.get("stem") or "").strip() or not all((vals.get("opt%d" % i) or "").strip() for i in range(1, 5)):
                raise BizError("題目與四個選項都要填")
            if int(vals.get("answer") or 0) not in (1, 2, 3, 4):
                raise BizError("正確答案要是 1～4")
        if kind == "device" and not (vals.get("name") or "").strip():
            raise BizError("請輸入輔具名稱")
        if kind == "job":
            if not (vals.get("area") or "").strip():
                raise BizError("請輸入地區")
            vals["expire_on"] = vals.get("expire_on") or None
        if kind == "faq" and not (vals.get("keywords") or "").strip():
            raise BizError("請輸入關鍵字")
        rid = int(d.get("id") or 0)
        if rid:
            self.db.exec("UPDATE %s SET %s WHERE id=%%s" % (table, ", ".join("`%s`=%%s" % k for k in vals)),
                         tuple(vals.values()) + (rid,))
        else:
            if kind == "exam":
                vals["source"] = "manual"
            if kind in ("exp", "job") and not vals.get("status"):
                vals["status"] = "approved"
            rid = self.db.exec("INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join("`%s`" % k for k in vals),
                                                                  ", ".join(["%s"] * len(vals))), tuple(vals.values()))
        self.log("kb_save", "%s:%s" % (kind, rid))
        return rid

    def kb_delete(self, kind, rid):
        self.need("KB")
        if kind == "alias":
            self.db.exec("DELETE FROM kb_alias WHERE word=%s", (rid,))
        else:
            self.db.exec("DELETE FROM %s WHERE id=%%s" % self.KB[kind][0], (int(rid),))
        self.log("kb_delete", "%s:%s" % (kind, rid))

    def kb_review(self, kind, rid, status):
        """投稿審核：approved 上架、rejected 不採用。"""
        self.need("KB")
        if kind not in ("exp", "job") or status not in ("approved", "rejected", "pending"):
            raise BizError("參數錯誤")
        self.db.exec("UPDATE %s SET status=%%s WHERE id=%%s" % self.KB[kind][0], (status, int(rid)))
        self.log("kb_review", "%s:%s" % (kind, rid), status)

    def kb_units(self):
        return self.db.rows("SELECT unit, COUNT(*) n FROM kb_exam GROUP BY unit ORDER BY n DESC")

    # ================================================================ 虛擬測試群組
    def sandbox_state(self, since=0):
        self.need("SANDBOX", 1)
        g = self.db.row("SELECT * FROM ln_group WHERE gid=%s", (SANDBOX_GID,))
        if not g:
            return {"ready": False}
        members = self.db.rows("SELECT user_id, name, persona, picture FROM ln_member WHERE gid=%s ORDER BY first_at, user_id",
                               (SANDBOX_GID,))
        msgs = clean(self.db.rows("SELECT m.id, m.user_id, m.direction, m.kind, m.text, m.raw, m.module, m.at, mb.name "
                                  "FROM ln_message m LEFT JOIN ln_member mb ON mb.gid=m.gid AND mb.user_id=m.user_id "
                                  "WHERE m.gid=%s AND m.id>%s ORDER BY m.id DESC LIMIT 120", (SANDBOX_GID, int(since))))
        msgs.reverse()
        for m in msgs:
            m["raw"] = _j(m["raw"], None)
        return {"ready": True, "group": clean([g])[0], "members": members, "messages": msgs}

    def sandbox_event(self, ev):
        """把畫面上的動作包裝成和 LINE 一模一樣的 Webhook 事件，交給小幫手處理。"""
        self.need("SANDBOX", 1)
        if not self.db.value("SELECT 1 FROM ln_group WHERE gid=%s", (SANDBOX_GID,)):
            raise BizError("請先按「建立虛擬群組」")
        base = {"mode": "active", "timestamp": int(datetime.datetime.now().timestamp() * 1000),
                "webhookEventId": "01SANDBOX" + uuid.uuid4().hex[:17].upper(),
                "deliveryContext": {"isRedelivery": False}}
        kind = ev.get("kind")
        uid = ev.get("user_id") or ""
        src = {"type": "group", "groupId": SANDBOX_GID}
        if uid:
            src["userId"] = uid
        if kind == "text":
            text = (ev.get("text") or "").strip()
            if not text:
                raise BizError("請輸入訊息")
            msg = {"id": str(uuid.uuid4().int)[:18], "type": "text", "quoteToken": "sandbox", "text": text}
            cfg = self.cfg()
            bn = "@" + (cfg.get("bot_name") or "長照小幫手")
            if bn in text:
                i = text.index(bn)
                msg["mention"] = {"mentionees": [{"index": i, "length": len(bn), "type": "user",
                                                  "userId": cfg.get("bot_user_id") or "Ubot", "isSelf": True}]}
            e = dict(base, type="message", replyToken="sandbox-" + uuid.uuid4().hex, source=src, message=msg)
        elif kind == "postback":
            e = dict(base, type="postback", replyToken="sandbox-" + uuid.uuid4().hex, source=src,
                     postback={"data": ev.get("data") or ""})
        elif kind == "sticker":
            e = dict(base, type="message", replyToken="sandbox-" + uuid.uuid4().hex, source=src,
                     message={"id": "1", "type": "sticker", "packageId": "446", "stickerId": str(ev.get("sticker") or "1988")})
        elif kind == "memberJoined":
            nid = "Usandbox%025d" % (int(self.db.value("SELECT COUNT(*) FROM ln_member WHERE gid=%s", (SANDBOX_GID,))) + 1)
            name = (ev.get("name") or "新成員").strip()[:30]
            self.db.exec("INSERT IGNORE INTO ln_member (gid, user_id, name, persona, demo) VALUES (%s, %s, %s, %s, 1)",
                         (SANDBOX_GID, nid, name, ev.get("persona") or "新人"))
            e = dict(base, type="memberJoined", replyToken="sandbox-" + uuid.uuid4().hex, source={"type": "group", "groupId": SANDBOX_GID},
                     joined={"members": [{"type": "user", "userId": nid}]})
        elif kind == "join":
            e = dict(base, type="join", replyToken="sandbox-" + uuid.uuid4().hex, source={"type": "group", "groupId": SANDBOX_GID})
        else:
            raise BizError("不認識的動作")
        replies, module = Bot(self.db, self.cfg(), line=None, demo=1).handle(e)
        return {"event": e, "replies": replies, "module": module}

    def sandbox_clear_chat(self):
        self.need("SANDBOX")
        self.db.exec("DELETE FROM ln_message WHERE gid=%s", (SANDBOX_GID,))
        self.db.exec("DELETE FROM bot_quiz WHERE gid=%s", (SANDBOX_GID,))
