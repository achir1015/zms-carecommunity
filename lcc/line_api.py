"""LINE Messaging API（官方 HTTPS 介面，用標準函式庫呼叫，不另裝套件）。

會用到的介面：
* 回覆訊息 reply（免費、不算額度；收到訊息後 1 分鐘內有效）
* 推播訊息 push（算額度：送到群組時，群組裡每一個人算一則）
* 機器人資訊、群組名稱／人數／成員資料、Webhook 網址設定與測試、本月額度與用量、驗證訊息格式
"""
import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid

API = "https://api.line.me"


class LineError(Exception):
    def __init__(self, msg, status=0, detail=None):
        super().__init__(msg)
        self.status = status
        self.detail = detail


def verify_signature(secret, body: bytes, signature: str) -> bool:
    """Webhook 簽章：HMAC-SHA256（頻道密鑰, 原始內容）再 Base64，要等於標頭 X-Line-Signature。"""
    if not secret or not signature:
        return False
    mac = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(mac).decode("ascii"), signature)


def explain(status, j):
    msg = (j or {}).get("message") or ""
    if status == 401:
        return "頻道存取權杖不正確或已失效（請到 LINE Developers 重新發行長期權杖）"
    if status == 403:
        return "沒有權限：%s（群組相關功能需要機器人在群組裡；部分功能需要認證帳號）" % msg
    if status == 404:
        return "找不到：%s（機器人可能已被移出群組，或群組 ID 錯誤）" % msg
    if status == 429:
        return "本月訊息額度已用完，或呼叫太頻繁（%s）" % msg
    if status == 400:
        det = "；".join("%s %s" % (d.get("property", ""), d.get("message", "")) for d in (j or {}).get("details", []))
        return "訊息格式錯誤：%s%s" % (msg, ("（" + det + "）") if det else "")
    return "LINE 回應錯誤 %s：%s" % (status, msg)


class Line:
    def __init__(self, token, timeout=15):
        self.token = (token or "").strip()
        self.timeout = timeout

    def _call(self, method, path, body=None, headers=None):
        if not self.token:
            raise LineError("還沒有設定頻道存取權杖（請到「LINE 連線」貼上）")
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        h = {"Authorization": "Bearer " + self.token, "User-Agent": "ZMSCareCommunity"}
        if data is not None:
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        req = urllib.request.Request(API + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                raw = r.read()
                return json.loads(raw.decode("utf-8")) if raw else {}
        except urllib.error.HTTPError as e:
            try:
                j = json.loads(e.read().decode("utf-8"))
            except Exception:
                j = {}
            raise LineError(explain(e.code, j), e.code, j)
        except urllib.error.URLError as e:
            raise LineError("連不到 LINE 伺服器（請確認網路）：%s" % e.reason)

    # ---------------------------------------------------------------- 訊息
    def reply(self, reply_token, messages):
        return self._call("POST", "/v2/bot/message/reply", {"replyToken": reply_token, "messages": messages[:5]})

    def push(self, to, messages, retry_key=None):
        return self._call("POST", "/v2/bot/message/push", {"to": to, "messages": messages[:5]},
                          {"X-Line-Retry-Key": retry_key or str(uuid.uuid4())})

    def validate_push(self, messages):
        return self._call("POST", "/v2/bot/message/validate/push", {"messages": messages[:5]})

    def quota(self):
        return self._call("GET", "/v2/bot/message/quota")

    def consumption(self):
        return self._call("GET", "/v2/bot/message/quota/consumption")

    # ---------------------------------------------------------------- 機器人、群組
    def bot_info(self):
        return self._call("GET", "/v2/bot/info")

    def group_summary(self, gid):
        return self._call("GET", "/v2/bot/group/%s/summary" % urllib.parse.quote(gid))

    def group_count(self, gid):
        return int(self._call("GET", "/v2/bot/group/%s/members/count" % urllib.parse.quote(gid)).get("count") or 0)

    def group_member(self, gid, uid):
        return self._call("GET", "/v2/bot/group/%s/member/%s" % (urllib.parse.quote(gid), urllib.parse.quote(uid)))

    def leave_group(self, gid):
        return self._call("POST", "/v2/bot/group/%s/leave" % urllib.parse.quote(gid))

    # ---------------------------------------------------------------- Webhook
    def get_webhook(self):
        return self._call("GET", "/v2/bot/channel/webhook/endpoint")

    def set_webhook(self, url):
        return self._call("PUT", "/v2/bot/channel/webhook/endpoint", {"endpoint": url})

    def test_webhook(self, url=None):
        return self._call("POST", "/v2/bot/channel/webhook/test", {"endpoint": url} if url else {})
