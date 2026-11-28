import os, json, time, threading, urllib.request, urllib.parse, urllib.error

TOKEN = os.environ["TELEGRAM_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}/"
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", "20000"))
LLM_URL = "https://text.pollinations.ai/openai"
SYSTEM = ("انت مساعد ذكاء اصطناعي ودود جوه تليجرام. رد بنفس لغة المستخدم، ولو كلمك مصري رد بالمصري ببساطة. "
          "خليك مختصر وواضح ومفيد، ومتألفش معلومات: لو مش عارف قول مش عارف.")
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
        msgs = [{"role": "system", "content": SYSTEM}] + list(h)
    body = json.dumps({"model": "openai", "messages": msgs}).encode()
    for attempt in range(3):
        try:
            req = urllib.request.Request(LLM_URL, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                out = json.load(r)["choices"][0]["message"]["content"].strip()
            if out:
                with lock:
                    history[chat_id].append({"role": "assistant", "content": out})
                return out
        except Exception as e:
            print("llm error", e, flush=True)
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
        tg("sendMessage", chat_id=chat_id, text="أهلا! أنا مساعد ذكاء اصطناعي 🤖\nاسألني أي حاجة واكتبلي بالعربي أو أي لغة.\n/new لبدء محادثة جديدة.")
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
