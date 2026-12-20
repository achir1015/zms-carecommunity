"""AI 問答：群組成員問長照問題時，用 Claude 簡短回答（金鑰由使用單位自己申請，費用自行負擔）。

預設 Claude Opus 5.5；系統設定可改成 Sonnet 5.5 或 Haiku 5.5（較便宜）。
"""
import anthropic

MODELS = [("claude-opus-5-5", "Claude Opus 5.5（最聰明，預設）"),
          ("claude-sonnet-5-5", "Claude Sonnet 5.5（平衡）"),
          ("claude-haiku-5-5", "Claude Haiku 5.5（最便宜、最快）")]

SYSTEM = """你是 LINE 群組「長照學園」裡的「{bot}」，服務對象是台灣的照顧服務員、備考單一級技術士的新人、長照機構與家屬。
回答規則：
- 一律用台灣繁體中文與台灣長照用語，口氣溫暖、誠懇、專業。
- 回答要短：LINE 聊天室閱讀，最多 6 行、250 字以內，可用條列。
- 涉及疾病、用藥、急症時，提醒「請以醫師、護理師或照專的專業判斷為準」；緊急狀況請撥 119。
- 長照服務申請可提到長照專線 1966；考試報名以勞動部技能檢定中心公告為準。
- 不知道或不確定就直說，不要編造法規、金額或日期。
- 不要要求或複述個案的姓名、病歷等個資。"""


class AiError(Exception):
    pass


def ask(key, model, question, bot_name="長照小幫手", context=""):
    if not (key or "").strip():
        raise AiError("還沒有設定 Claude API 金鑰")
    client = anthropic.Anthropic(api_key=key.strip(), timeout=40.0, max_retries=1)
    content = question if not context else "（群組知識庫裡的相關資料，可參考）\n%s\n\n問題：%s" % (context, question)
    kw = dict(model=model or MODELS[0][0], max_tokens=2000, system=SYSTEM.format(bot=bot_name),
              output_config={"effort": "low"}, messages=[{"role": "user", "content": content}])
    try:
        if kw["model"] in ("claude-opus-5-5", "claude-sonnet-5-5"):
            # 安全分類器誤判拒答時，由伺服器自動改用合適的模型重答
            r = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
        else:
            r = client.messages.create(**kw)
    except anthropic.AuthenticationError:
        raise AiError("Claude API 金鑰不正確")
    except anthropic.PermissionDeniedError:
        raise AiError("這把金鑰沒有權限使用此模型")
    except anthropic.RateLimitError:
        raise AiError("AI 使用太頻繁或額度不足，請稍後再試")
    except anthropic.BadRequestError as e:
        msg = str(getattr(e, "message", e))
        raise AiError("帳戶餘額不足，請到 Claude Console 儲值" if "credit" in msg.lower() else "AI 請求錯誤：" + msg)
    except anthropic.APIConnectionError:
        raise AiError("連不到 AI 伺服器（請確認網路）")
    except anthropic.APIStatusError as e:
        raise AiError("AI 伺服器錯誤 %s" % e.status_code)
    if r.stop_reason == "refusal":
        return "這個問題我沒辦法回答，建議請教專業人員喔。"
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    return text or "我想不出好答案，換個方式問問看？"
