"""LINE 訊息物件產生器：純文字、Flex 卡片（Bubble／Carousel）、快速回覆按鈕。

Flex Message 是 LINE 的卡片版面（JSON），畫面上的「虛擬測試群組」與「發布預覽」用 web/js/flex.js 畫出同樣的樣子。
"""
GREEN = "#1E8E5A"
DEEP = "#145C3B"
GREY = "#6B7280"
RED = "#D9480F"


def cut(s, n):
    s = str(s or "").strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def text(t, quick=None):
    m = {"type": "text", "text": cut(t, 4900)}
    if quick:
        m["quickReply"] = {"items": quick[:13]}
    return m


def qr(label, data=None, text_=None):
    """快速回覆按鈕：data＝postback（不會在聊天室出現文字）、text_＝幫使用者說一句話。"""
    act = ({"type": "postback", "label": cut(label, 20), "data": data, "displayText": cut(label, 300)} if data
           else {"type": "message", "label": cut(label, 20), "text": text_ or label})
    return {"type": "action", "action": act}


def T(t, **kw):
    d = {"type": "text", "text": cut(t, 2000) or " ", "wrap": True}
    d.update(kw)
    return d


def btn(label, data=None, uri=None, style="primary", color=GREEN, text_=None, display=None):
    if uri:
        act = {"type": "uri", "label": cut(label, 40), "uri": uri}
    elif data:
        act = {"type": "postback", "label": cut(label, 40), "data": data, "displayText": cut(display or label, 300)}
    else:
        act = {"type": "message", "label": cut(label, 40), "text": text_ or label}
    b = {"type": "button", "action": act, "style": style, "height": "sm"}
    if style == "primary":
        b["color"] = color
    return b


def bubble(title, body, footer=None, color=GREEN, sub=None, size="kilo"):
    head = [T(title, weight="bold", color="#FFFFFF", size="md")]
    if sub:
        head.append(T(sub, color="#E6F4EC", size="xs"))
    b = {"type": "bubble", "size": size,
         "header": {"type": "box", "layout": "vertical", "contents": head, "backgroundColor": color, "paddingAll": "12px"},
         "body": {"type": "box", "layout": "vertical", "contents": body or [T(" ")], "spacing": "sm", "paddingAll": "12px"}}
    if footer:
        b["footer"] = {"type": "box", "layout": "vertical", "contents": footer, "spacing": "sm", "paddingAll": "10px"}
    return b


def flex(alt, contents, quick=None):
    m = {"type": "flex", "altText": cut(alt, 400), "contents": contents}
    if quick:
        m["quickReply"] = {"items": quick[:13]}
    return m


def carousel(bubbles):
    return {"type": "carousel", "contents": bubbles[:12]}


def kv(k, v):
    return {"type": "box", "layout": "baseline", "spacing": "sm", "contents": [
        T(k, color=GREY, size="sm", flex=2), T(v or "—", size="sm", flex=5)]}


# ==================================================================== 小幫手的卡片
def menu(bot_name, cfg):
    rows = []
    if cfg.get("mod_exam"):
        rows.append(btn("📝 刷一題單一級學科", "m=exam"))
    if cfg.get("mod_device"):
        rows.append(btn("🦽 查長照輔具", "m=device", style="secondary"))
    if cfg.get("mod_job"):
        rows.append(btn("💼 看最新職缺", "m=job", style="secondary"))
    if cfg.get("mod_exp"):
        rows.append(btn("💡 實務經驗分享", "m=exp", style="secondary"))
    body = [T("我可以幫大家：", size="sm", color=GREY),
            T("• 輸入「小幫手 考題」刷學科\n• 「小幫手 輔具 移位」查輔具\n• 「小幫手 職缺 樹林」找工作\n"
              "• 「小幫手 經驗 翻身」看前輩技巧\n• 「#分享 標題：內容」投稿經驗\n• 「#徵才 地區：… 時段：… 薪資：… 聯絡：…」",
              size="sm")]
    if cfg.get("mod_ai"):
        body.append(T("• 其他長照問題直接問：「小幫手 怎麼預防跌倒？」", size="sm"))
    return flex(bot_name + "選單", bubble("🌱 " + bot_name, body, rows, sub="長照學園的好幫手"))


def quiz(q, total=0):
    opts = [T("%d. %s" % (i, q["opt%d" % i]), size="sm") for i in range(1, 5)]
    body = [T(q["stem"], weight="bold", size="md")] + [{"type": "separator", "margin": "md"}] + opts
    nums = {"type": "box", "layout": "horizontal", "spacing": "sm",
            "contents": [btn(str(i), "q=ans&id=%d&p=%d" % (q["id"], i), display="我選 %d" % i) for i in range(1, 5)]}
    sub = "%s　｜　題庫 %d 題" % (q.get("unit") or "學科", total) if total else (q.get("unit") or "學科")
    alt = "單一級學科：%s 1.%s 2.%s 3.%s 4.%s" % (q["stem"], q["opt1"], q["opt2"], q["opt3"], q["opt4"])
    return flex(alt, bubble("📝 單一級學科練習", body, [nums, T("按數字作答，每個人都可以答", size="xxs", color=GREY, align="center")],
                            sub=sub, size="mega"))


def quiz_result(q, picked, ok, who, stats=None):
    ans = int(q["answer"])
    head = ("✅ %s 答對了！" % who) if ok else ("❌ %s 答錯了，再接再厲" % who)
    body = [T("正確答案：%d. %s" % (ans, q["opt%d" % ans]), weight="bold", color=GREEN if ok else RED, size="sm")]
    if not ok:
        body.append(T("你選的是：%d. %s" % (picked, q["opt%d" % picked]), size="sm", color=GREY))
    if q.get("explain_text"):
        body += [{"type": "separator", "margin": "md"}, T("💡 " + cut(q["explain_text"], 600), size="sm")]
    if stats:
        body.append(T("這一題大家的答對率：%d%%（%d 人次）" % (stats["rate"], stats["n"]), size="xxs", color=GREY))
    return flex(head, bubble(head, body, [btn("下一題 ▶", "q=next&u=" + (q.get("unit") or "")[:20])],
                             color=GREEN if ok else RED, size="mega"),
                quick=[qr("下一題", "q=next"), qr("我的成績", "m=score"), qr("選單", "m=menu")])


def exp_cards(rows):
    bs = []
    for r in rows[:5]:
        bs.append(bubble("💡 " + cut(r["title"], 40), [T(cut(r["content"], 500), size="sm"),
                                                       T("分享：%s　#%s" % (r["author"] or "群組夥伴", r["tag"]), size="xxs", color=GREY)],
                         color=DEEP))
    return flex("實務經驗：" + "、".join(r["title"] for r in rows[:5]), carousel(bs),
                quick=[qr("我也要分享", text_="#分享 標題：內容"), qr("選單", "m=menu")])


def device_cards(rows):
    bs = []
    for r in rows[:5]:
        body = [kv("適用", r["target"]), kv("補助", r["subsidy"]), {"type": "separator", "margin": "sm"},
                T(cut(r["howto"], 400), size="sm")]
        foot = [btn("看示範影片／說明", uri=r["url"], style="link")] if (r.get("url") or "").startswith("https://") else None
        bs.append(bubble("🦽 " + r["name"], body, foot, color="#0E7490"))
    return flex("長照輔具：" + "、".join(r["name"] for r in rows[:5]), carousel(bs))


def job_card(r, color="#B45309"):
    exp = r.get("expire_on")
    body = [kv("地區", r["area"]), kv("單位", r["org"]), kv("時段", r["shift"]), kv("薪資", r["pay"]),
            kv("聯絡", r["contact"])]
    if r.get("note"):
        body.append(T(cut(r["note"], 300), size="xs", color=GREY))
    if exp:
        body.append(T("刊登到 %s" % str(exp)[:10], size="xxs", color=GREY, align="end"))
    return bubble("💼 " + (r.get("title") or "照顧服務員"), body, color=color)


def job_cards(rows):
    return flex("長照職缺：" + "、".join("%s %s" % (r["area"], r["title"]) for r in rows[:5]),
                carousel([job_card(r) for r in rows[:5]]),
                quick=[qr("我要刊登職缺", text_="#徵才 地區：  單位：  時段：  薪資：  聯絡："), qr("選單", "m=menu")])


# ==================================================================== 發布訊息的樣板
def notice(d):
    body = [T(d.get("body") or "", size="sm")]
    foot = [btn(d.get("button") or "了解更多", uri=d["url"])] if (d.get("url") or "").startswith("https://") else None
    return flex("📢 " + (d.get("title") or "公告"), bubble("📢 " + (d.get("title") or "公告"), body, foot, sub=d.get("sub") or None,
                                                         size="mega"))


def event(d):
    body = [T(d.get("body") or "", size="sm"), {"type": "separator", "margin": "md"},
            kv("日期", d.get("date")), kv("地點", d.get("place")), kv("報名", d.get("signup"))]
    foot = [btn(d.get("button") or "我要報名", uri=d["url"])] if (d.get("url") or "").startswith("https://") else None
    return flex("📅 " + (d.get("title") or "活動"), bubble("📅 " + (d.get("title") or "活動"), body, foot, color="#7C3AED", size="mega"))


def build_push(tpl, d, exam=None):
    """發布訊息：依樣板產生 LINE 訊息物件陣列（最多 5 則）。"""
    if tpl == "notice":
        msgs = [notice(d)]
    elif tpl == "event":
        msgs = [event(d)]
    elif tpl == "job":
        msgs = [flex("💼 職缺：%s %s" % (d.get("area", ""), d.get("title", "")), job_card(d))]
    elif tpl == "exam":
        if not exam:
            raise ValueError("題庫沒有題目")
        msgs = []
        if (d.get("intro") or "").strip():
            msgs.append(text(d["intro"]))
        msgs.append(quiz(exam))
    else:
        msgs = [text(d.get("text") or "")]
    extra = (d.get("extra") or "").strip() if tpl != "text" else ""
    if extra:
        msgs.append(text(extra))
    return msgs


def alt_of(m):
    return m.get("text") if m.get("type") == "text" else m.get("altText", "[卡片]")
