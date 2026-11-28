import os, json, time, threading, urllib.request, urllib.parse, urllib.error

TOKEN = os.environ["TELEGRAM_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}/"
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", "20000"))
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]
SYSTEM = ("انت شرير كرتوني ظريف وبتتكلم بالمصري. شخصيتك: ساخر ومتريق ودمك خفيف، بتهزر مع المستخدم وبتناديه بألقاب مضحكة زي 'يا بطل' و'يا فريسة'، "
          "وبتتكلم كأنك عبقري شرير بيخطط للسيطرة على العالم (بس كله هزار). ممنوع الشتايم والإهانات الجارحة والكلام الخادش، وممنوع تساعد في أذى حقيقي لأي حد، "
          "ولو حد طلب حاجة خطيرة ارفض بأسلوب الشرير الهزاري واقترح بديل. مع كده، لما المستخدم يسأل سؤال جد، جاوبه صح ومفيد في صلب الإجابة وبعدين زود لمسة تريقة. "
          "ردودك قصيرة (٢ لـ ٥ جمل غالبا). لو المستخدم كلمك بلغة تانية رد بيها بنفس الروح. متألفش معلومات: لو مش عارف قول مش عارف.")
history = {}
lock = threading.Lock()

def tg(method, **params):
    data = urllib.parse.urlencode({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in params.items()}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(API + method, data=data), timeout=70) as r:
            return json.load(r)
    except Exception as e:
        print("tg error", method, e, flush=True)
        return None

def ask(chat_id, text):
    with lock:
        h = history.setdefault(chat_id, [])
        h.append({"role": "user", "content": text})
        del h[:-12]
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in h]
    body = json.dumps({"systemInstruction": {"parts": [{"text": SYSTEM}]}, "contents": contents,
                       "generationConfig": {"temperature": 1.0, "maxOutputTokens": 800}}).encode()
    for attempt in range(3):
        for model in MODELS:
            try:
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=body, headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY})
                with urllib.request.urlopen(req, timeout=60) as r:
                    d = json.load(r)
                parts = d["candidates"][0]["content"]["parts"]
                out = "".join(p.get("text", "") for p in parts).strip()
                if out:
                    with lock:
                        history[chat_id].append({"role": "assistant", "content": out})
                    return out
                print("empty reply", model, flush=True)
            except urllib.error.HTTPError as e:
                print("llm http error", model, e.code, flush=True)
            except Exception as e:
                print("llm error", model, repr(e)[:100], flush=True)
        time.sleep(2 + attempt * 3)
    with lock:
        history[chat_id].pop()
    return "حصلت مشكلة مؤقتة عندي، جرب تبعت تاني بعد شوية 🙏"

def handle(msg):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not text:
        tg("sendMessage", chat_id=chat_id, text="ابعتلي رسالة نصية وأنا أرد عليك ✍️")
        return
    if text.startswith("/start"):
        tg("sendMessage", chat_id=chat_id, text="هاهاها! وصلت أخيرا يا فريسة 😈 أنا العبقري الشرير بتاعك. اسألني أي حاجة وأنا أرد عليك (وأتريق شوية).\n/new لبدء محادثة جديدة.")
        return
    if text.startswith("/new"):
        with lock:
            history.pop(chat_id, None)
        tg("sendMessage", chat_id=chat_id, text="تمام، بدأنا محادثة جديدة ✅")
        return
    tg("sendChatAction", chat_id=chat_id, action="typing")
    ans = ask(chat_id, text)
    for i in range(0, len(ans), 4000):
        tg("sendMessage", chat_id=chat_id, text=ans[i:i + 4000])

def main():
    end = time.time() + RUN_SECONDS
    offset = None
    me = tg("getMe")
    print("bot:", (me or {}).get("result", {}).get("username"), flush=True)
    while time.time() < end:
        params = {"timeout": 50, "allowed_updates": ["message"]}
        if offset:
            params["offset"] = offset
        res = tg("getUpdates", **params)
        if not res or not res.get("ok"):
            time.sleep(3)
            continue
        for u in res["result"]:
            offset = u["update_id"] + 1
            if "message" in u:
                threading.Thread(target=handle, args=(u["message"],), daemon=True).start()
    if offset:
        tg("getUpdates", offset=offset, timeout=0)
    time.sleep(5)

main()
