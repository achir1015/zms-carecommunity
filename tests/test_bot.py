"""業務規則測試：用暫存資料夾啟動獨立的 MariaDB（埠 3988），載入虛擬範例後檢查小幫手、發布、知識庫、權限、Webhook 簽章。

執行：.venv\\Scripts\\python -m pytest -q tests
"""
import base64
import hashlib
import hmac
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="lcc-test-")
os.environ["LCC_DATA_DIR"] = TMP
os.environ["LCC_NO_TUNNEL"] = "1"
os.environ["LCC_WEBHOOK_PORT"] = "18796"
os.environ.setdefault("LCC_MARIADB_BIN", os.path.join(HERE, "packaging", "mariadb", "bin"))

from lcc import demo, flex, server  # noqa: E402
from lcc.bot import Bot  # noqa: E402
from lcc.core import BizError  # noqa: E402
from lcc.line_api import verify_signature  # noqa: E402
from lcc.service import SANDBOX_GID, Svc  # noqa: E402
from lcc.settings import Settings  # noqa: E402


@pytest.fixture(scope="module")
def sv():
    st = Settings.load()
    st.port = 3988
    st.save()
    server.start_database(st)
    assert server.STATE["ready"], server.STATE["error"]
    s = Svc(server.STATE["db"])
    s.create_first_admin("admin", "測試管理員", "admin123")
    s.login("admin", "admin123")
    demo.load(s)
    yield s
    server.stop_database()
    shutil.rmtree(TMP, ignore_errors=True)


def say(sv, text, uid="Usandbox0000000000000000000000002"):
    return sv.sandbox_event({"kind": "text", "user_id": uid, "text": text})


def test_seed(sv):
    assert sv.db.value("SELECT COUNT(*) FROM kb_exam") >= 800
    assert sv.db.value("SELECT COUNT(*) FROM kb_alias") > 20
    st = sv.sandbox_state()
    assert st["ready"] and len(st["members"]) == 8 and len(st["messages"]) > 7


def test_quiet_mode(sv):
    r = say(sv, "今天好累喔")
    assert r["replies"] == []                      # 沒叫小幫手：不回
    r = say(sv, "小幫手")
    assert r["module"] == "menu" and r["replies"][0]["type"] == "flex"
    r = say(sv, "@長照小幫手 選單")
    assert r["module"] == "menu"
    assert r["event"]["message"]["mention"]["mentionees"][0]["isSelf"] is True


def test_quiz_flow(sv):
    r = say(sv, "小幫手 刷題")
    assert r["module"] == "exam"
    btns = r["replies"][0]["contents"]["footer"]["contents"][0]["contents"]
    data = btns[0]["action"]["data"]
    qid = int(data.split("id=")[1].split("&")[0])
    ans = sv.db.value("SELECT answer FROM kb_exam WHERE id=%s", (qid,))
    r = sv.sandbox_event({"kind": "postback", "user_id": "Usandbox0000000000000000000000002",
                          "data": "q=ans&id=%d&p=%d" % (qid, ans)})
    assert "答對" in r["replies"][0]["altText"]
    r = say(sv, "#我的成績")
    assert "答對率" in r["replies"][0]["text"]


def test_search_and_alias(sv):
    r = say(sv, "小幫手 輔具 移位帶")
    assert r["module"] == "device" and "移位" in r["replies"][0]["altText"]
    r = say(sv, "小幫手 找工作 樹林")
    assert r["module"] == "job" and "樹林" in r["replies"][0]["altText"]
    r = say(sv, "小幫手 經驗 翻身")
    assert r["module"] == "exp"
    r = say(sv, "小幫手 群組公約")
    assert r["module"] == "faq"
    r = say(sv, "#群組ID")
    assert SANDBOX_GID in r["replies"][0]["text"]


def test_submissions(sv):
    n = sv.db.value("SELECT COUNT(*) FROM kb_exp WHERE status='pending'")
    r = say(sv, "#分享 洗頭不弄濕床：用洗頭槽或大塑膠袋做水道，頭下墊毛巾，先試水溫")
    assert "審核" in r["replies"][0]["text"]
    assert sv.db.value("SELECT COUNT(*) FROM kb_exp WHERE status='pending'") == n + 1
    r = say(sv, "#徵才 地區：新北土城 單位：護理之家 時段：白班 薪資：月薪 3.6 萬 聯絡：02-0000-9999")
    j = sv.db.row("SELECT * FROM kb_job ORDER BY id DESC LIMIT 1")
    assert j["area"] == "新北土城" and j["pay"] == "月薪 3.6 萬" and j["status"] == "pending"
    sv.kb_review("job", j["id"], "approved")
    r = say(sv, "小幫手 職缺 土城")
    assert "土城" in r["replies"][0]["altText"]


def test_welcome_and_join(sv):
    r = sv.sandbox_event({"kind": "memberJoined", "name": "新來的阿華"})
    assert "阿華" in r["replies"][0]["text"]
    r = sv.sandbox_event({"kind": "join"})
    assert "群組 ID" in r["replies"][0]["text"]


def test_push_to_sandbox(sv):
    pid = sv.push_save({"tpl": "notice", "data": {"title": "測試公告", "body": "內容"}, "targets": [SANDBOX_GID]})
    p = sv.push_preview({"tpl": "notice", "data": {"title": "x", "body": "y"}, "targets": [SANDBOX_GID]})
    assert p["cost"] == 0                          # 虛擬群組不算額度
    r = sv.push_send(pid)
    assert r["ok"] and sv.db.value("SELECT status FROM ln_push WHERE id=%s", (pid,)) == "sent"
    with pytest.raises(BizError):
        sv.push_send(pid)
    pid2 = sv.push_save({"tpl": "exam", "data": {"intro": "早安"}, "targets": [SANDBOX_GID],
                         "schedule": True, "schedule_at": "2020-01-01T08:00"})
    assert pid2 in sv.due_pushes()


def test_cost_estimate(sv):
    sv.db.exec("INSERT IGNORE INTO ln_group (gid, name, members) VALUES ('C" + "1" * 32 + "', '長照學園', 84)")
    assert sv.cost(["C" + "1" * 32, SANDBOX_GID]) == 84


def test_permissions(sv):
    sv.save_user("stu", "學員", "學員（只練習）", False, True, None, pw="stu12345", is_new=True)
    s2 = Svc(sv.db)
    s2.login("stu", "stu12345")
    s2.sandbox_state()
    s2.kb_list("device")
    with pytest.raises(BizError):
        s2.push_save({"tpl": "text", "data": {"text": "x"}})
    with pytest.raises(BizError):
        s2.save_cfg({"channel_token": "abc"})


def test_signature_and_webhook(sv):
    sec = "testsecret"
    body = json.dumps({"destination": "U1", "events": []}).encode()
    sig = base64.b64encode(hmac.new(sec.encode(), body, hashlib.sha256).digest()).decode()
    assert verify_signature(sec, body, sig) and not verify_signature(sec, body + b" ", sig)
    sv.save_cfg({"channel_secret": sec})
    url = "http://127.0.0.1:18796/line/webhook"
    req = urllib.request.Request(url, data=body, headers={"X-Line-Signature": sig, "Content-Type": "application/json"})
    assert urllib.request.urlopen(req, timeout=5).status == 200
    bad = urllib.request.Request(url, data=body, headers={"X-Line-Signature": "xx"})
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(bad, timeout=5)


def test_flex_limits():
    q = {"id": 1, "unit": "身體照顧", "stem": "題" * 300, "opt1": "a", "opt2": "b", "opt3": "c", "opt4": "d",
         "answer": 2, "explain_text": "說明"}
    m = flex.quiz(q, 10)
    assert len(m["altText"]) <= 400
    r = flex.quiz_result(q, 1, 0, "小雯")
    assert r["quickReply"]["items"]


def test_demo_clear(sv):
    demo.clear(sv)
    assert not sv.sandbox_state()["ready"]
    assert sv.db.value("SELECT COUNT(*) FROM kb_device WHERE demo=1") == 0
