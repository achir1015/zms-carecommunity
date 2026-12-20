"""本機網頁伺服器：程式畫面（web/）與 JSON API；另開一個固定連接埠的 LINE Webhook 伺服器。

* 程式畫面：127.0.0.1:隨機埠＋每次開程式產生的金鑰 KEY，只有這台電腦的程式視窗能用。
* LINE Webhook：127.0.0.1:8796（可改），只接受 POST /line/webhook，而且一定要通過 LINE 簽章驗證。
  外出連線（Cloudflare 通道）只轉到這個埠，所以網路上的人看不到管理畫面。
"""
import json
import mimetypes
import os
import secrets
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import APP_NAME, APP_VERSION, CREDIT, demo, maintenance
from .bot import Bot
from .core import BizError
from .line_api import Line, LineError, verify_signature
from .seed import FUNCS, ROLES, SECRET_KEYS
from .service import SANDBOX_GID, TPL_NAMES, Svc
from .settings import resource_dir

KEY = os.environ.get("LCC_KEY") or secrets.token_urlsafe(18)
WEB = os.path.join(resource_dir(), "web")
WEBHOOK_PORT = int(os.environ.get("LCC_WEBHOOK_PORT") or 8796)
STATE = {"db": None, "st": None, "ready": False, "error": "", "native": None, "main_port": 0, "tunnel": None,
         "tunnel_error": "", "webhook_srv": None, "webhook_error": "", "webhook_set": "", "events": 0, "last_event": "",
         "bad_sig": 0, "seq": 0}
SESSIONS = {}
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("audio/mpeg", ".mp3")


class ApiError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def system_svc():
    s = Svc(STATE["db"])
    s.user = {"uid": "system", "name": "系統", "is_admin": 1}
    return s


def _sess(h, q):
    sid = h.headers.get("X-Session") or q.get("s", "")
    a = SESSIONS.get(sid)
    if not a or not a.user:
        raise ApiError("請先登入", 401)
    return a


def _need_ready():
    if not STATE["ready"]:
        raise ApiError(STATE["error"] or "資料庫啟動中，請稍候…", 503)


def mask(v):
    return ("●●●●●●" + v[-4:]) if v else ""


# ==================================================================== 登入、使用者
def api_state(h, q, body):
    a = SESSIONS.get(h.headers.get("X-Session") or "")
    out = dict(ready=STATE["ready"], error=STATE["error"], app=APP_NAME, version=APP_VERSION, credit=CREDIT,
               native=bool(STATE["native"]), funcs=[dict(id=f[0], name=f[1], desc=f[2]) for f in FUNCS], roles=ROLES,
               tpls=TPL_NAMES, sandbox_gid=SANDBOX_GID, zone="desk")
    if STATE["ready"]:
        b = Svc(STATE["db"])
        out["has_users"] = b.has_users()
        out["company"] = b.company().get("name", "")
    if a and a.user:
        out["user"] = dict(uid=a.uid, name=a.user["name"], is_admin=bool(a.user["is_admin"]), role=a.user["role"],
                           perms={f[0]: a.level(f[0]) for f in FUNCS})
    return out


def api_setup(h, q, body):
    _need_ready()
    Svc(STATE["db"]).create_first_admin(body.get("uid"), body.get("name"), body.get("pw"))
    return api_login(h, q, body)


def api_login(h, q, body):
    _need_ready()
    a = Svc(STATE["db"])
    a.login(body.get("uid"), body.get("pw"))
    sid = secrets.token_urlsafe(18)
    SESSIONS[sid] = a
    st = STATE["st"]
    if st:
        st.last_user = a.uid
        st.save()
    return dict(session=sid, uid=a.uid, name=a.user["name"])


def api_logout(h, q, body):
    a = SESSIONS.pop(h.headers.get("X-Session") or "", None)
    if a:
        a.logout()
    return {}


def api_last_user(h, q, body):
    return dict(uid=(STATE["st"].last_user if STATE["st"] else ""))


def api_password(h, q, body):
    _sess(h, q).change_password(body.get("old"), body.get("new"))
    return {}


def api_users(h, q, body):
    a = _sess(h, q)
    a.need("SYS", 1)
    rows = a.users()
    for r in rows:
        r["last_login"] = r["last_login"].strftime("%Y-%m-%d %H:%M") if r["last_login"] else ""
    return rows


def api_user_save(h, q, body):
    _sess(h, q).save_user(body.get("uid"), body.get("name"), body.get("role", ""), body.get("is_admin"),
                          body.get("active", 1), body.get("perms") or {}, pw=body.get("pw") or None,
                          is_new=body.get("is_new"), dept=body.get("dept", ""))
    return {}


def api_user_delete(h, q, body):
    _sess(h, q).delete_user(body.get("uid"))
    return {}


def api_audit(h, q, body):
    a = _sess(h, q)
    a.need("SYS", 1)
    rows = a.audit(300)
    for r in rows:
        r["at"] = r["at"].strftime("%Y-%m-%d %H:%M:%S")
    return rows


def api_pref(h, q, body):
    return _sess(h, q).pref(body or None)


def api_cfg(h, q, body):
    """讀取／修改設定。金鑰類只回傳遮罩（●●●●後四碼）；送回遮罩代表沒改。"""
    a = _sess(h, q)
    if body:
        body = {k: v for k, v in body.items() if not (k in SECRET_KEYS and str(v).startswith("●"))}
        old = a.cfg()
        cfg = a.save_cfg(body)
        if any(k in body for k in ("tunnel_mode", "tunnel_token", "tunnel_url")) and \
                (old.get("tunnel_mode"), old.get("tunnel_token"), old.get("tunnel_url")) != \
                (cfg.get("tunnel_mode"), cfg.get("tunnel_token"), cfg.get("tunnel_url")):
            threading.Thread(target=restart_tunnel, daemon=True).start()
    else:
        cfg = a.cfg()
    for k in SECRET_KEYS:
        cfg[k] = mask(cfg.get(k) or "") if a.can("LINE" if k != "ai_key" else "BOT", 2) else ("已設定" if cfg.get(k) else "")
    return cfg


# ==================================================================== LINE 連線
def link_status():
    t = STATE.get("tunnel")
    cfg = system_svc().cfg()
    url = ""
    if cfg.get("tunnel_mode") == "url":
        url = cfg.get("tunnel_url") or ""
    elif t and t.running and t.url:
        url = t.url
    return dict(webhook_port=WEBHOOK_PORT, webhook_listening=bool(STATE["webhook_srv"]), webhook_error=STATE["webhook_error"],
                tunnel_mode=cfg.get("tunnel_mode"), tunnel_running=bool(t and t.running), tunnel_error=STATE["tunnel_error"],
                public_url=url, webhook_url=(url.rstrip("/") + "/line/webhook") if url else "",
                webhook_set=STATE["webhook_set"], events=STATE["events"], last_event=STATE["last_event"],
                bad_sig=STATE["bad_sig"], has_secret=bool(cfg.get("channel_secret")), has_token=bool(cfg.get("channel_token")),
                bot_name=cfg.get("bot_name"), bot_basic_id=cfg.get("bot_basic_id"), bot_user_id=cfg.get("bot_user_id"))


def api_link_status(h, q, body):
    _sess(h, q).need("LINE", 1)
    return link_status()


def api_line_check(h, q, body):
    return _sess(h, q).line_check()


def api_tunnel_restart(h, q, body):
    _sess(h, q).need("LINE")
    restart_tunnel(wait=True)
    return link_status()


def api_webhook_set(h, q, body):
    a = _sess(h, q)
    a.need("LINE")
    st = link_status()
    if not st["webhook_url"]:
        raise BizError("外出連線還沒有網址（請先啟動外出連線）")
    ln = a.line()
    if not ln:
        raise BizError("請先貼上頻道存取權杖")
    ln.set_webhook(st["webhook_url"])
    STATE["webhook_set"] = st["webhook_url"]
    a.log("webhook_set", "", st["webhook_url"])
    return {"url": st["webhook_url"]}


def api_webhook_test(h, q, body):
    a = _sess(h, q)
    a.need("LINE", 1)
    ln = a.line()
    if not ln:
        raise BizError("請先貼上頻道存取權杖")
    return ln.test_webhook()


def api_quota(h, q, body):
    a = _sess(h, q)
    a.need("PUSH", 1)
    return a.quota()


# ==================================================================== 群組、訊息、總覽
def api_dashboard(h, q, body):
    d = _sess(h, q).dashboard()
    d["link"] = link_status()
    return d


def api_groups(h, q, body):
    return _sess(h, q).groups()


def api_group_save(h, q, body):
    _sess(h, q).group_save(body)
    return {}


def api_group_refresh(h, q, body):
    return _sess(h, q).group_refresh(body.get("gid"))


def api_group_add(h, q, body):
    _sess(h, q).group_add(body.get("gid"), body.get("name"))
    return {}


def api_group_delete(h, q, body):
    _sess(h, q).group_delete(body.get("gid"))
    return {}


def api_members(h, q, body):
    return _sess(h, q).members(q.get("gid") or body.get("gid"))


def api_member_persona(h, q, body):
    _sess(h, q).member_persona(body.get("gid"), body.get("user_id"), body.get("persona"))
    return {}


def api_messages(h, q, body):
    return _sess(h, q).messages(q.get("gid", ""), int(q.get("limit") or 200), int(q.get("before") or 0), q.get("module", ""))


def api_message_raw(h, q, body):
    return _sess(h, q).message_raw(int(q.get("id") or 0))


def api_live(h, q, body):
    a = _sess(h, q)
    db = STATE["db"]
    return dict(seq=STATE["seq"], events=STATE["events"],
                pending=int(db.value("SELECT (SELECT COUNT(*) FROM kb_exp WHERE status='pending')+"
                                     "(SELECT COUNT(*) FROM kb_job WHERE status='pending')") or 0) if a.can("KB", 1) else 0,
                scheduled=int(db.value("SELECT COUNT(*) FROM ln_push WHERE status='scheduled'") or 0),
                link=link_status() if a.can("LINE", 1) else {})


# ==================================================================== 發布
def api_pushes(h, q, body):
    return _sess(h, q).pushes()


def api_push_preview(h, q, body):
    return _sess(h, q).push_preview(body)


def api_push_save(h, q, body):
    return dict(id=_sess(h, q).push_save(body))


def api_push_send(h, q, body):
    a = _sess(h, q)
    pid = int(body.get("id") or 0) or a.push_save(body)
    r = a.push_send(pid)
    STATE["seq"] += 1
    return r


def api_push_delete(h, q, body):
    _sess(h, q).push_delete(int(body.get("id")))
    return {}


def api_push_copy(h, q, body):
    return dict(id=_sess(h, q).push_copy(int(body.get("id"))))


# ==================================================================== 知識庫
def api_kb_list(h, q, body):
    return _sess(h, q).kb_list(q.get("kind"), q.get("q", ""), q.get("status", ""), int(q.get("limit") or 300),
                               int(q.get("offset") or 0))


def api_kb_save(h, q, body):
    return dict(id=_sess(h, q).kb_save(body.get("kind"), body.get("row") or {}))


def api_kb_delete(h, q, body):
    _sess(h, q).kb_delete(body.get("kind"), body.get("id"))
    return {}


def api_kb_review(h, q, body):
    _sess(h, q).kb_review(body.get("kind"), body.get("id"), body.get("status"))
    return {}


def api_kb_units(h, q, body):
    a = _sess(h, q)
    a.need("KB", 1)
    return a.kb_units()


# ==================================================================== 虛擬測試、範例、AI
def api_sandbox_state(h, q, body):
    return _sess(h, q).sandbox_state(int(q.get("since") or 0))


def api_sandbox_event(h, q, body):
    r = _sess(h, q).sandbox_event(body)
    STATE["seq"] += 1
    return r


def api_sandbox_clear(h, q, body):
    _sess(h, q).sandbox_clear_chat()
    return {}


def api_demo_load(h, q, body):
    a = _sess(h, q)
    a.need("SANDBOX")
    return demo.load(a)


def api_demo_clear(h, q, body):
    a = _sess(h, q)
    a.need("SANDBOX")
    demo.clear(a)
    return {}


def api_ai_test(h, q, body):
    a = _sess(h, q)
    a.need("BOT")
    from .ai import AiError, ask
    cfg = a.cfg()
    try:
        return {"answer": ask(cfg.get("ai_key"), cfg.get("ai_model"), body.get("q") or "照顧長輩時怎麼預防跌倒？",
                              cfg.get("bot_name"))}
    except AiError as e:
        raise BizError(str(e))


def api_ai_models(h, q, body):
    from .ai import MODELS
    return MODELS


# ==================================================================== 維護
def api_update_check(h, q, body):
    _sess(h, q)
    try:
        info = maintenance.check_update(platform=q.get("platform") or None)
    except Exception as e:
        if "404" in str(e):
            return dict(none=True, msg="目前還沒有發佈新版本")
        raise BizError("無法檢查更新（請確認網路）：%s" % e)
    return info or dict(none=True)


def api_update_install(h, q, body):
    a = _sess(h, q)
    a.need("SYS")
    url = body.get("url") or ""
    if not url.startswith("https://github.com/"):
        raise BizError("更新網址不正確")
    path = maintenance.download(url)
    maintenance.launch_installer(path)
    quit_fn = STATE.get("quit")
    if quit_fn:
        threading.Timer(1.0, quit_fn).start()
    return {}


def api_backup(h, q, body):
    a = _sess(h, q)
    a.need("SYS")
    import datetime as _dt
    from .settings import data_dir
    d = os.path.join(data_dir(), "backup")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "長照社群經營備份_%s.sql.gz" % _dt.datetime.now().strftime("%Y%m%d_%H%M%S"))
    size = maintenance.backup(STATE["st"], path)
    a.log("backup", os.path.basename(path))
    return dict(path=path, size=size)


def api_restore(h, q, body):
    a = _sess(h, q)
    a.need("SYS")
    p = body.get("path") or ""
    if not os.path.isfile(p):
        raise BizError("找不到備份檔")
    maintenance.restore(STATE["st"], p)
    a.log("restore", os.path.basename(p))
    return {}


def api_shortcut(h, q, body):
    _sess(h, q)
    maintenance.create_desktop_shortcut()
    return {}


def api_data_dir(h, q, body):
    _sess(h, q)
    from .settings import data_dir
    return {"path": data_dir()}


ROUTES = {n[4:]: f for n, f in globals().items() if n.startswith("api_") and callable(f)}
GET_OK = {"state", "users", "audit", "last_user", "pref", "cfg", "link_status", "quota", "dashboard", "groups", "members",
          "messages", "message_raw", "live", "pushes", "kb_list", "kb_units", "sandbox_state", "ai_models", "update_check",
          "data_dir"}


class Handler(BaseHTTPRequestHandler):
    server_version = "ZMSCareCommunity"

    def log_message(self, *a):
        pass

    def _q(self):
        u = urllib.parse.urlparse(self.path)
        return u.path, dict(urllib.parse.parse_qsl(u.query))

    def _desk(self, q):
        """只有本機程式視窗（帶金鑰）可以用管理 API；從外出連線轉進來的一律拒絕。"""
        if self.headers.get("Cf-Ray") or self.headers.get("Cf-Connecting-Ip") or self.headers.get("X-Forwarded-For"):
            return False
        return self.client_address[0] in ("127.0.0.1", "::1") and (q.get("k") == KEY or self.headers.get("X-Key") == KEY)

    def _send(self, code, data, ctype="application/json; charset=utf-8", extra=None):
        body = data if isinstance(data, (bytes, bytearray)) else json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path, q = self._q()
        if path.startswith("/api/"):
            return self._api(path[5:], q, None)
        return self._static(path)

    def do_POST(self):
        path, q = self._q()
        n = int(self.headers.get("Content-Length") or 0)
        if n > 8 * 1024 * 1024:
            return self._send(413, {"ok": False, "error": "資料太大"})
        raw = self.rfile.read(n) if n else b""
        if path.startswith("/api/"):
            return self._api(path[5:], q, raw, post=True)
        self._send(404, {"error": "not found"})

    def _api(self, name, q, raw, post=False):
        f = ROUTES.get(name)
        if not f or (not post and name not in GET_OK):
            return self._send(404, {"ok": False, "error": "沒有這個功能：" + name})
        if not self._desk(q):
            return self._send(403, {"ok": False, "error": "只有本機程式視窗可以使用"})
        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
            return self._send(200, {"ok": True, "data": f(self, q, body)})
        except ApiError as e:
            return self._send(e.code, {"ok": False, "error": str(e)})
        except (BizError, LineError, RuntimeError) as e:
            return self._send(400, {"ok": False, "error": str(e)})
        except Exception as e:
            traceback.print_exc()
            return self._send(500, {"ok": False, "error": "程式錯誤：%s" % e})
        finally:
            if STATE["db"]:
                STATE["db"].close()

    def _static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        if path.endswith("/"):
            path += "index.html"
        fp = os.path.normpath(os.path.join(WEB, urllib.parse.unquote(path).lstrip("/")))
        if not fp.startswith(os.path.normpath(WEB)) or not os.path.isfile(fp):
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        with open(fp, "rb") as fh:
            data = fh.read()
        self._send(200, data, ctype, {"Cache-Control": "no-cache"})


# ==================================================================== LINE Webhook（對外）
def process_events(body_obj):
    """背景處理 Webhook 事件：小幫手判斷 → 用 reply（免費）回覆。"""
    try:
        if not STATE["ready"]:
            return
        svc = system_svc()
        cfg = svc.cfg()
        ln = Line(cfg.get("channel_token")) if cfg.get("channel_token") else None
        bot = Bot(STATE["db"], cfg, line=ln)
        for ev in body_obj.get("events", []):
            if ev.get("mode") == "standby":
                continue
            try:
                msgs, _ = bot.handle(ev)
                if msgs and ln and ev.get("replyToken"):
                    ln.reply(ev["replyToken"], msgs)
            except LineError as e:
                print("reply:", e)
            except Exception:
                traceback.print_exc()
        STATE["seq"] += 1
    finally:
        try:
            STATE["db"].close()
        except Exception:
            pass


class WebhookHandler(BaseHTTPRequestHandler):
    server_version = "ZMSCareCommunity-Webhook"

    def log_message(self, *a):
        pass

    def _send(self, code, text="OK"):
        b = text.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        if self.path.split("?")[0] in ("/", "/line/webhook"):
            return self._send(200, "%s LINE Webhook 正常運作中" % APP_NAME)
        self._send(404, "not found")

    def do_POST(self):
        if self.path.split("?")[0] != "/line/webhook":
            return self._send(404, "not found")
        n = int(self.headers.get("Content-Length") or 0)
        if n > 2 * 1024 * 1024:
            return self._send(413, "too large")
        raw = self.rfile.read(n) if n else b""
        try:
            secret = system_svc().cfg().get("channel_secret") if STATE["ready"] else ""
        finally:
            if STATE["db"]:
                STATE["db"].close()
        if not verify_signature(secret, raw, self.headers.get("X-Line-Signature") or ""):
            STATE["bad_sig"] += 1
            return self._send(401, "bad signature")
        try:
            obj = json.loads(raw.decode("utf-8"))
        except ValueError:
            return self._send(400, "bad json")
        STATE["events"] += len(obj.get("events", []))
        STATE["last_event"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self._send(200)                                  # 先回 200（LINE 要求快速回應），再背景處理
        if obj.get("events"):
            threading.Thread(target=process_events, args=(obj,), daemon=True).start()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def serve(port=0, host="127.0.0.1"):
    srv = Server((host, port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    STATE["main_port"] = srv.server_address[1]
    return srv


def start_webhook():
    try:
        srv = Server(("127.0.0.1", WEBHOOK_PORT), WebhookHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        STATE["webhook_srv"], STATE["webhook_error"] = srv, ""
    except OSError as e:
        STATE["webhook_error"] = "Webhook 連接埠 %d 被別的程式占用（%s）" % (WEBHOOK_PORT, e)


def restart_tunnel(wait=False):
    """依設定啟動外出連線；網址拿到後（設定允許時）自動更新到 LINE。"""
    from .tunnel import Tunnel
    old = STATE.get("tunnel")
    STATE["tunnel"] = None
    if old:
        try:
            old.stop()
        except Exception:
            pass
    STATE["tunnel_error"] = ""
    try:
        cfg = system_svc().cfg()
    finally:
        STATE["db"].close()
    mode = cfg.get("tunnel_mode")
    if mode not in ("quick", "token", "url") or not STATE["webhook_srv"]:
        return

    def run():
        try:
            url = cfg.get("tunnel_url") or ""
            if mode in ("quick", "token"):
                t = Tunnel(WEBHOOK_PORT, mode, cfg.get("tunnel_token"), cfg.get("tunnel_url"))
                STATE["tunnel"] = t
                url = t.start(timeout=90)
            if url and cfg.get("webhook_auto") and cfg.get("channel_token"):
                hook = url.rstrip("/") + "/line/webhook"
                time.sleep(3 if mode == "quick" else 0)     # 新的快速通道網址要幾秒後 DNS 才生效
                Line(cfg["channel_token"]).set_webhook(hook)
                STATE["webhook_set"] = hook
        except Exception as e:
            STATE["tunnel_error"] = str(e)
    if wait:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()


def _scheduler():
    """排程發布：每 15 秒檢查一次有沒有到時間的訊息。"""
    while True:
        time.sleep(15)
        if not STATE["ready"]:
            continue
        try:
            s = system_svc()
            for pid in s.due_pushes():
                try:
                    s._send(pid)
                    STATE["seq"] += 1
                except Exception as e:
                    STATE["db"].exec("UPDATE ln_push SET status='failed', result=%s WHERE id=%s", (str(e), pid))
        except Exception:
            traceback.print_exc()
        finally:
            try:
                STATE["db"].close()
            except Exception:
                pass


def start_database(st=None):
    """啟動內建資料庫並建表（在背景執行緒呼叫），接著開 Webhook、外出連線、排程。"""
    from .database import DB
    from .dbserver import LocalDatabaseServer
    from .settings import Settings
    try:
        st = st or Settings.load()
        STATE["st"] = st
        srv = None
        if st.mode == "embedded":
            srv = LocalDatabaseServer(st)
            srv.start()
            st.save()
        db = DB(st)
        db.prepare()
        db.close()
        STATE["db"], STATE["dbserver"], STATE["ready"] = db, srv, True
        threading.Thread(target=_scheduler, daemon=True).start()
        start_webhook()
        if not os.environ.get("LCC_NO_TUNNEL"):
            cfg = system_svc().cfg()
            db.close()
            if cfg.get("channel_secret") and cfg.get("channel_token"):      # 設定好 LINE 才開外出連線
                restart_tunnel()
    except Exception as e:
        traceback.print_exc()
        STATE["error"] = "資料庫啟動失敗：%s" % e


def stop_database():
    t = STATE.get("tunnel")
    if t:
        try:
            t.stop()
        except Exception:
            pass
    w = STATE.get("webhook_srv")
    if w:
        try:
            threading.Thread(target=w.shutdown, daemon=True).start()
            w.server_close()
        except Exception:
            pass
    srv = STATE.get("dbserver")
    if srv:
        srv.stop()
