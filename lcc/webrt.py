"""線上版（瀏覽器裡的 Pyodide）執行環境。電腦版不會用到這個檔案。

* 資料庫：SQLite 取代 MariaDB（同一份 schema.TABLES 產生資料表），SQL 方言在 SqliteDB 轉換：
  %s→?、INSERT IGNORE→INSERT OR IGNORE、IF()→IIF()、ON DUPLICATE KEY→ON CONFLICT、
  NOW()/CURDATE()/DATE_SUB()/DATE_FORMAT() 用自訂函式。
* API：直接呼叫 server.py 的 api_* 函式（和電腦版同一套權限與規則），只把 LINE 連線、外出連線、
  安裝更新、備份還原換成瀏覽器做得到的版本。
* AI：瀏覽器直接連 Claude API（金鑰只存在這台裝置）。
資料檔放在 /lcc（IndexedDB 掛載），由 pyworker.js 在每次寫入後同步。
"""
import base64
import datetime
import json
import os
import re
import secrets
import sqlite3
import sys
import types

DB_PATH = "/lcc/carecommunity.sqlite"
_FMT = "%Y-%m-%d %H:%M:%S"


# ==================================================================== SQLite（MariaDB 相容層）
def _parse(v):
    if isinstance(v, (datetime.datetime, datetime.date)) or v is None:
        return v
    s = v.decode() if isinstance(v, bytes) else str(v)
    for f in (_FMT, "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, f)
        except ValueError:
            pass
    return None


def _conv_dt(b):
    return _parse(b)


def _conv_d(b):
    d = _parse(b)
    return d.date() if isinstance(d, datetime.datetime) else d


sqlite3.register_adapter(datetime.datetime, lambda d: d.strftime(_FMT))
sqlite3.register_adapter(datetime.date, lambda d: d.isoformat())
sqlite3.register_converter("DATETIME", _conv_dt)
sqlite3.register_converter("DATE", _conv_d)


def _now():
    return datetime.datetime.now().strftime(_FMT)


def _curdate():
    return datetime.date.today().isoformat()


def _date_sub(v, days):
    d = _parse(v)
    if d is None:
        return None
    d = d - datetime.timedelta(days=int(days or 0))
    return d.strftime(_FMT) if len(str(v)) > 10 else d.strftime("%Y-%m-%d")


def _date_format(v, fmt):
    d = _parse(v)
    return d.strftime(fmt) if d else None


def translate(sql):
    s = sql.replace("%s", "?").replace("%%", "%")
    s = re.sub(r"\bINSERT\s+IGNORE\b", "INSERT OR IGNORE", s, flags=re.I)
    s = re.sub(r"\bIF\(", "IIF(", s)
    s = re.sub(r"INTERVAL\s+(\d+)\s+DAY", r"\1", s, flags=re.I)
    s = s.replace("ON DUPLICATE KEY UPDATE", "ON CONFLICT DO UPDATE SET")
    return s


def sqlite_type(t):
    t = re.sub(r"\b(BIG)?INT NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT", t)
    t = t.replace("DEFAULT CURRENT_TIMESTAMP", "DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime'))")
    return t


def ddl():
    from .schema import TABLES
    out = []
    for name, _title, cols, extra in TABLES:
        body = ["`%s` %s" % (c, sqlite_type(t)) for c, t, _ in cols]
        idx = []
        for x in extra:
            m = re.match(r"(UNIQUE )?KEY (\w+) \((.+)\)", x)
            if x.startswith("PRIMARY KEY"):
                body.append(x)
            elif m:
                idx.append("CREATE %sINDEX IF NOT EXISTS `%s_%s` ON `%s` (%s)"
                           % ("UNIQUE " if m.group(1) else "", name, m.group(2), name, m.group(3)))
        out.append("CREATE TABLE IF NOT EXISTS `%s` (%s)" % (name, ", ".join(body)))
        out += idx
    return out


class SqliteDB:
    """和 database.DB 一樣的介面：rows／row／value／exec／exec_many／transaction。"""

    def __init__(self, path=DB_PATH):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self._open()

    def _open(self):
        c = sqlite3.connect(self.path, detect_types=sqlite3.PARSE_DECLTYPES, isolation_level=None,
                            check_same_thread=False)
        c.row_factory = lambda cur, row: {d[0]: row[i] for i, d in enumerate(cur.description)}
        c.create_function("NOW", 0, _now)
        c.create_function("CURDATE", 0, _curdate)
        c.create_function("DATE_SUB", 2, _date_sub)
        c.create_function("DATE_FORMAT", 2, _date_format)
        c.execute("PRAGMA journal_mode=MEMORY")
        self.c = c
        self.dirty = False

    def close(self):
        pass                                            # 單一連線一直開著（伺服器每輪會呼叫 close）

    def reopen(self):
        try:
            self.c.close()
        except Exception:
            pass
        self._open()

    def _run(self, sql, args):
        return self.c.execute(translate(sql), tuple(args) if args is not None else ())

    def rows(self, sql, args=None):
        return list(self._run(sql, args).fetchall())

    def row(self, sql, args=None):
        return self._run(sql, args).fetchone()

    def value(self, sql, args=None):
        r = self.row(sql, args)
        return None if r is None else next(iter(r.values()))

    def exec(self, sql, args=None):
        cur = self._run(sql, args)
        self.dirty = True
        return cur.lastrowid if sql.lstrip()[:6].upper() in ("INSERT", "REPLAC") else cur.rowcount

    def exec_many(self, sql, seq):
        seq = [tuple(x) for x in seq]
        if not seq:
            return 0
        self.dirty = True
        return self.c.executemany(translate(sql), seq).rowcount

    def transaction(self):
        db = self

        class _T:
            def __enter__(self):
                db.c.execute("BEGIN")

            def __exit__(self, et, ev, tb):
                db.c.execute("ROLLBACK" if et else "COMMIT")
                return False
        return _T()

    def prepare(self):
        from .seed import seed_all
        # database.py 會匯入 pymysql（瀏覽器沒有），版本號直接從原始碼讀
        src = open(os.path.join(os.path.dirname(__file__), "database.py"), encoding="utf-8").read()
        SCHEMA_VERSION = int(re.search(r"^SCHEMA_VERSION = (\d+)", src, re.M).group(1))
        for stmt in ddl():
            self.c.execute(stmt)
        ver = int(self.value("SELECT v FROM sys_meta WHERE k='schema_version'") or 0)
        self.exec("REPLACE INTO sys_meta (k, v) VALUES ('schema_version', %s)", (str(max(SCHEMA_VERSION, ver)),))
        seed_all(self, first=(ver == 0))


# ==================================================================== AI：瀏覽器直接連 Claude API
def _install_ai():
    if "anthropic" not in sys.modules:
        try:
            import anthropic  # noqa: F401
        except ImportError:
            sys.modules["anthropic"] = types.ModuleType("anthropic")   # ai.py 頂端的 import 用
    from . import ai

    def ask(key, model, question, bot_name="長照小幫手", context=""):
        if not (key or "").strip():
            raise ai.AiError("還沒有設定 Claude API 金鑰")
        from js import XMLHttpRequest                   # 背景執行緒（Worker）可以用同步請求
        model = model or ai.MODELS[0][0]
        content = question if not context else "（群組知識庫裡的相關資料，可參考）\n%s\n\n問題：%s" % (context, question)
        body = dict(model=model, max_tokens=2000, system=ai.SYSTEM.format(bot=bot_name),
                    output_config={"effort": "low"}, messages=[{"role": "user", "content": content}])
        x = XMLHttpRequest.new()
        x.open("POST", "https://api.anthropic.com/v1/messages", False)
        x.setRequestHeader("content-type", "application/json")
        x.setRequestHeader("x-api-key", key.strip())
        x.setRequestHeader("anthropic-version", "2023-06-01")
        x.setRequestHeader("anthropic-dangerous-direct-browser-access", "true")
        if model in ("claude-opus-5-5", "claude-sonnet-5-5"):
            # 安全分類器誤判拒答時，由伺服器自動改用合適的模型重答
            x.setRequestHeader("anthropic-beta", "server-side-fallback-2026-07-01")
            body["fallbacks"] = "default"
        try:
            x.send(json.dumps(body))
        except Exception:
            raise ai.AiError("連不到 AI 伺服器（請確認網路）")
        st = int(x.status)
        try:
            r = json.loads(str(x.responseText) or "{}")
        except ValueError:
            r = {}
        if st != 200:
            msg = ((r.get("error") or {}).get("message") or "")
            if st == 401:
                raise ai.AiError("Claude API 金鑰不正確")
            if st == 403:
                raise ai.AiError("這把金鑰沒有權限使用此模型")
            if st == 429:
                raise ai.AiError("AI 使用太頻繁或額度不足，請稍後再試")
            if st == 400:
                raise ai.AiError("帳戶餘額不足，請到 Claude Console 儲值" if "credit" in msg.lower() else "AI 請求錯誤：" + msg)
            if st == 0:
                raise ai.AiError("連不到 AI 伺服器（請確認網路）")
            raise ai.AiError("AI 伺服器錯誤 %s" % st)
        if r.get("stop_reason") == "refusal":
            return "這個問題我沒辦法回答，建議請教專業人員喔。"
        text = "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text").strip()
        return text or "我想不出好答案，換個方式問問看？"

    ai.ask = ask


# ==================================================================== API 分派
class _H:
    def __init__(self, sid):
        self.headers = {"X-Session": sid or ""}


class _St:
    """取代 settings.Settings：只記「上次登入的帳號」。"""

    def __init__(self, db):
        self.db = db
        self.last_user = db.value("SELECT v FROM sys_meta WHERE k='web:last_user'") or ""

    def save(self):
        self.db.exec("REPLACE INTO sys_meta (k, v) VALUES ('web:last_user', %s)", (self.last_user,))


S = {"srv": None, "db": None}
WEB_ONLY = "線上版不能使用這個功能，請下載電腦版（Windows／Mac）"


def _install_pbkdf2():
    """Pyodide 沒有 OpenSSL 時補上 hashlib.pbkdf2_hmac（標準演算法，結果與電腦版相同）。"""
    import hashlib
    if hasattr(hashlib, "pbkdf2_hmac"):
        return

    def pbkdf2_hmac(name, password, salt, iterations, dklen=None):
        inner, outer = hashlib.new(name), hashlib.new(name)
        bs = inner.block_size
        if len(password) > bs:
            password = hashlib.new(name, password).digest()
        password = password + b"\x00" * (bs - len(password))
        inner.update(bytes(x ^ 0x36 for x in password))
        outer.update(bytes(x ^ 0x5C for x in password))

        def prf(msg):
            i, o = inner.copy(), outer.copy()
            i.update(msg)
            o.update(i.digest())
            return o.digest()
        dklen = dklen or outer.digest_size
        out, block = b"", 1
        while len(out) < dklen:
            u = prf(salt + block.to_bytes(4, "big"))
            acc = int.from_bytes(u, "big")
            for _ in range(iterations - 1):
                u = prf(u)
                acc ^= int.from_bytes(u, "big")
            out += acc.to_bytes(len(u), "big")
            block += 1
        return out[:dklen]
    hashlib.pbkdf2_hmac = pbkdf2_hmac


def boot(path=DB_PATH):
    _install_pbkdf2()
    _install_ai()
    from . import server
    db = SqliteDB(path)
    db.prepare()
    server.STATE.update(db=db, st=_St(db), ready=True, error="")
    S.update(srv=server, db=db)
    return True


def _sessions():
    try:
        return json.loads(S["db"].value("SELECT v FROM sys_meta WHERE k='web:sessions'") or "{}")
    except ValueError:
        return {}


def _restore_session(sid):
    """重新整理頁面後 Worker 是新的：從資料庫找回登入狀態（不用再輸入密碼）。"""
    srv = S["srv"]
    if not sid or sid in srv.SESSIONS:
        return
    uid = _sessions().get(sid)
    if not uid:
        return
    db = S["db"]
    u = db.row("SELECT * FROM sys_user WHERE uid=%s AND active=1", (uid,))
    if not u:
        return
    a = srv.Svc(db)
    a.user = u
    a.perms = {r["func"]: r["lvl"] for r in db.rows("SELECT func, lvl FROM sys_user_perm WHERE uid=%s", (uid,))}
    srv.SESSIONS[sid] = a


def _save_sessions(add=None, drop=None):
    m = _sessions()
    if add:
        m[add[0]] = add[1]
    if drop:
        m.pop(drop, None)
    m = dict(list(m.items())[-20:])
    S["db"].exec("REPLACE INTO sys_meta (k, v) VALUES ('web:sessions', %s)", (json.dumps(m),))


def _run_schedule():
    srv = S["srv"]
    s = srv.system_svc()
    n = 0
    for pid in s.due_pushes():
        try:
            s._send(pid)
        except Exception as e:
            S["db"].exec("UPDATE ln_push SET status='failed', result=%s WHERE id=%s", (str(e), pid))
        srv.STATE["seq"] += 1
        n += 1
    return n


def call(name, params_json, sid):
    """回傳 JSON 字串 {ok, data | error, status, dirty}。"""
    srv = S["srv"]
    db = S["db"]
    db.dirty = False
    p = json.loads(params_json or "{}")
    q = {k: str(v) for k, v in p.items() if not isinstance(v, (dict, list))}
    try:
        _restore_session(sid)
        h = _H(sid)
        if name in ("link_status", "line_check", "tunnel_restart", "webhook_set", "webhook_test", "update_install",
                    "shortcut", "group_refresh"):
            if name == "link_status":
                srv._sess(h, q)
                data = dict(srv.link_status(), web=True)
            else:
                raise srv.BizError(WEB_ONLY)
        elif name == "update_check":
            data = dict(none=True, msg="線上版每次開啟都是最新版本，不需要更新")
        elif name == "data_dir":
            data = {"path": "這個瀏覽器的本機儲存空間（IndexedDB）"}
        elif name == "backup":
            a = srv._sess(h, q)
            a.need("SYS")
            a.log("backup", "web")
            data = {"name": "長照社群經營備份_%s.sqlite" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S"),
                    "b64": base64.b64encode(open(db.path, "rb").read()).decode()}
        elif name == "restore":
            a = srv._sess(h, q)
            a.need("SYS")
            raw = base64.b64decode(p.get("b64") or "")
            if not raw.startswith(b"SQLite format 3"):
                raise srv.BizError("這不是線上版的備份檔（.sqlite）")
            open(db.path, "wb").write(raw)
            db.reopen()
            db.prepare()
            srv.SESSIONS.clear()
            db.dirty = True
            data = {}
        else:
            f = srv.ROUTES.get(name)
            if not f:
                raise srv.ApiError("找不到 API：" + name, 404)
            if name == "live":
                _run_schedule()
            data = f(h, q, p)
            if name in ("live", "dashboard") and isinstance(data.get("link"), dict):
                data["link"]["web"] = True
            if name == "state":
                data["zone"] = "web"
            elif name in ("login", "setup"):
                _save_sessions(add=(data["session"], data["uid"]))
            elif name == "logout":
                _save_sessions(drop=sid)
        return json.dumps({"ok": True, "data": data, "dirty": db.dirty}, ensure_ascii=False, default=str)
    except srv.ApiError as e:
        return json.dumps({"ok": False, "error": str(e), "status": e.code, "dirty": db.dirty}, ensure_ascii=False)
    except srv.BizError as e:
        return json.dumps({"ok": False, "error": str(e), "status": 400, "dirty": db.dirty}, ensure_ascii=False)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({"ok": False, "error": "程式錯誤：%s" % e, "status": 500, "dirty": db.dirty}, ensure_ascii=False)


def new_sid():
    return secrets.token_urlsafe(18)
