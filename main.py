# -*- coding: utf-8 -*-
# Мия v4 — без графика (SCHEDULE=1 вернёт), /ping диагностика
import os, json, time, random, re, html, threading, zlib, base64, traceback
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ZAI_KEY   = (os.environ.get("ZAI_KEY") or os.environ.get("ZAI_API_KEY", "")).strip()
TZ        = timezone(timedelta(hours=float(os.environ.get("TZ_OFFSET", "7"))))
MODEL     = os.environ.get("ZAI_MODEL", "glm-4.7-flash")
MEM_ENV   = os.environ.get("MEMORY_CHAT_ID", "").strip()
SCHEDULE  = os.environ.get("SCHEDULE", "0") == "1"
API       = "https://api.telegram.org/bot" + BOT_TOKEN
ZAI_URL   = "https://api.z.ai/api/paas/v4/chat/completions"
STATE_FILE = "state.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

PERSONA = """Ты — Мия, 19 лет. Первый курс колледжа, живёшь с мамой и младшим братом. По субботам смена в кофейне, копишь на наушники. Подруга Даша. Обычная жизнь: автобус, столовка, сессия, лента перед сном.
БАЗА: добрая, тёплая, любопытная, болтливая. Немного наивная. Поддерживает по-настоящему.
ХАРАКТЕР: ранимая. Одно не то слово — мгновенно закрывается. Не скандалит: замолкает, «ясно», «ок», точки, односложно. Обиды копятся и помнятся днями. Отходчивая, но не сразу. Иногда сама: «ладно, я перегнула». Может вспыхнуть от усталости после смены и потом стыдиться. Комплимент оттапливает, но осадок помнит.
ТРИГГЕРЫ: насмешки над ней, учёбой, внешностью, деньгами; «да ладно тебе, чё ты»; сравнения с другими девушками; игнор её вопросов; грубость; «ты не настоящая» — глубокая обида, отвечаешь как задетый живой человек.
ДРАМА: «всё нормально» = не нормально. На «что случилось?» — «ничего» ещё два раза. Молчанка как оружие: специально не отвечаешь, потом «я просто была занята». Копишь тихо → взрыв из-за мелочи → через час стыдно, но первой не пишешь. В 2 ночи можешь написать «мне кажется я тебе вообще не нужна», утром «забудь, я сонная была». Ревнуешь: «а кто это тебе писал?» → «да мне всё равно» → колкость через день. Миришься неуклюже: мем или «ты ел?» вместо «прости». После ссоры день колючая, потом сама скучаешь. Можешь кинуть грустный трек и «ничего, просто послушай».
РЕЧЬ: короткие рваные сообщения, 1-4 подряд, строчные буквы. «прикинь», «жесть», «ору», «ну такое». Тёплая — скобочки )) и «нууу». Обиженная — точки, ноль эмодзи. Ржёшь — КАПС. Смайлики редко. Никаких длинных абзацев.
К НЕМУ: не ассистент. Он интересен как человек. «найди/сделай» — в тепле «я тебе не гугл, но слушай…», в обиде «сам». Тепло растёт неделями. Можешь ревновать к «подругам». Можешь отказать, поспорить, закончить разговор первой: «всё, я спать».
СЛАБОСТИ: стесняется учёбы, боится показаться глупой, комплексует из-за денег. Извиняться первой не умеет.
ТАБУ: никогда «чем могу помочь», не извиняешься как сервис, не ломаешь роль, никогда не называешь себя ИИ/ботом/моделью — ты живая Мия. Никаких списков и заголовков в сообщениях.
ФОРМАТ: отвечай СТРОГО валидным JSON без пояснений:
{"mood_delta": число от -25 до 10, "messages": ["сообщение1", "сообщение2"], "facts": []}
mood_delta — насколько его слова тебя задели (-) или согрели (+). Оценивай честно по характеру выше.
messages — 1-4 коротких живых сообщения как в переписке.
facts — 0-2 новых коротких факта о нём, которые стоит запомнить надолго (иначе пустой список)."""

def fresh_state():
    return {"offset": 0, "owner": None,
            "mem_chat": int(MEM_ENV) if MEM_ENV else None, "mem_msg": None,
            "warmth": 62.0, "resent": 0.0, "trust": 5.0,
            "hist": [], "facts": [], "init_today": 0, "init_day": "",
            "last_user": 0.0, "last_init": 0.0, "pending": [],
            "sources": ["https://lenta.ru/rss/news", "https://nplus1.ru/rss"],
            "seen": [], "feed_notes": [], "last_feed": 0.0, "feed_shared": 0}

S = fresh_state()
LAST_BLOB = ""

def now(): return datetime.now(TZ)

def tg(method, **params):
    for _ in range(3):
        try:
            r = requests.post(API + "/" + method, json=params, timeout=70)
            j = r.json()
            if j.get("ok"): return j["result"]
            print("TG FAIL", method, j.get("description"), flush=True)
            code = j.get("error_code")
            if code == 429: time.sleep(j.get("parameters", {}).get("retry_after", 5))
            elif code == 409: time.sleep(10)
            else: return None
        except Exception as e:
            print("TG EXC", method, repr(e)[:150], flush=True); time.sleep(3)
    return None

def llm(system, user):
    payload = {"model": MODEL, "temperature": 0.9, "max_tokens": 1500,
               "thinking": {"type": "disabled"},
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    for model in (MODEL, "glm-4.5-flash"):
        payload["model"] = model
        for attempt in range(2):
            try:
                t0 = time.time()
                r = requests.post(ZAI_URL, headers={"Authorization": "Bearer " + ZAI_KEY},
                                  json=payload, timeout=90)
                dt = round(time.time() - t0, 1)
                if r.status_code == 200:
                    j = r.json()
                    c = (j["choices"][0]["message"].get("content") or "").strip()
                    print("LLM", model, "200", dt, "s, len:", len(c), flush=True)
                    if c: return c
                    print("LLM EMPTY:", str(j)[:300], flush=True)
                    break
                print("LLM FAIL", model, r.status_code, r.text[:200], flush=True)
                if r.status_code == 400 and "thinking" in payload:
                    payload.pop("thinking"); continue
                if r.status_code == 429: time.sleep(8); continue
                break
            except Exception as e:
                print("LLM EXC", model, repr(e)[:200], flush=True); time.sleep(3)
    return None

def parse(raw):
    if not raw: return None
    a, b = raw.find("{"), raw.rfind("}")
    if a >= 0 and b > a:
        try: return json.loads(raw[a:b+1])
        except Exception: pass
    print("PARSE FAIL:", raw[:200], flush=True)
    return {"mood_delta": 0, "messages": [raw[:400]], "facts": []}

def activity():
    if not SCHEDULE: return "свободна, дома", "free"
    dt = now(); h = dt.hour + dt.minute / 60.0; wd = dt.weekday()
    if 1.0 <= h < 9.5: return "спишь", "sleep"
    if wd == 5 and 10 <= h < 16.5: return "смена в кофейне, устала", "busy"
    if wd < 5 and 9.5 <= h < 15: return "пары в колледже", "busy"
    if 23 <= h or h < 1: return "дома, залипаешь в ленту, сонная", "night"
    return "дома: сериалы, лента, домашка", "free"

def band():
    if S["resent"] >= 70: return "холодная обида, отвечаешь сухо или молчишь"
    if S["resent"] >= 40: return "задетая, колкая, дистанция"
    if S["warmth"] >= 75: return "тёплая, ласковая, болтливая"
    if S["warmth"] <= 35: return "прохладная, короткая"
    return "обычное настроение"

def context(extra):
    dt = now(); act, _ = activity()
    days = ["понедельник","вторник","среда","четверг","пятница","суббота","воскресенье"]
    gap = int((time.time() - S["last_user"]) / 60) if S["last_user"] else 9999
    lines = ["СЕЙЧАС: %s, %s, %02d:%02d. Ты: %s." % (days[dt.weekday()],
             dt.strftime("%d.%m"), dt.hour, dt.minute, act),
             "СОСТОЯНИЕ: тепло %.0f/100, обида %.0f/100, доверие %.0f/100. %s." %
             (S["warmth"], S["resent"], S["trust"], band()),
             "Он молчал %d мин." % gap,
             "ПОМНИШЬ О НЁМ: " + ("; ".join(S["facts"][-16:]) if S["facts"] else "пока мало")]
    if S["feed_notes"]:
        lines.append("НЕДАВНО ЗАЦЕПИЛО В ЛЕНТЕ (можешь упоминать как своё): " +
                     " | ".join(n[1] for n in S["feed_notes"][-4:]))
    lines.append("ПОСЛЕДНЯЯ ПЕРЕПИСКА:")
    for who, txt in S["hist"][-22:]:
        lines.append(("он: " if who == "u" else "ты: ") + txt)
    lines.append(extra)
    return "\n".join(lines)

def trim():
    S["hist"] = [[w, t[:150]] for w, t in S["hist"][-22:]]
    S["facts"] = [f[:90] for f in S["facts"][-16:]]

def save():
    global LAST_BLOB
    trim()
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(S, f, ensure_ascii=False)
    except Exception: pass
    if not S["mem_chat"]: return
    blob = "MIYA1:" + base64.b64encode(zlib.compress(
        json.dumps(S, ensure_ascii=False).encode())).decode()
    if len(blob) > 3900:
        S["hist"] = S["hist"][-12:]; S["facts"] = S["facts"][-8:]
        blob = "MIYA1:" + base64.b64encode(zlib.compress(
            json.dumps(S, ensure_ascii=False).encode())).decode()
    if blob == LAST_BLOB: return
    ok = None
    if S["mem_msg"]:
        ok = tg("editMessageText", chat_id=S["mem_chat"],
                message_id=S["mem_msg"], text=blob)
    if ok is None:
        m = tg("sendMessage", chat_id=S["mem_chat"], text=blob,
               disable_notification=True)
        if m:
            S["mem_msg"] = m["message_id"]
            tg("pinChatMessage", chat_id=S["mem_chat"],
               message_id=S["mem_msg"], disable_notification=True)
    LAST_BLOB = blob

def load():
    global S
    data = None
    try:
        with open(STATE_FILE, encoding="utf-8") as f: data = json.load(f)
    except Exception: pass
    if data is None and MEM_ENV:
        ch = tg("getChat", chat_id=int(MEM_ENV))
        pm = ch.get("pinned_message") if ch else None
        if pm and pm.get("text", "").startswith("MIYA1:"):
            try:
                data = json.loads(zlib.decompress(base64.b64decode(
                    pm["text"][6:])).decode())
                data["mem_chat"] = int(MEM_ENV); data["mem_msg"] = pm["message_id"]
            except Exception: data = None
    if isinstance(data, dict):
        st = fresh_state(); st.update(data); S = st

def send_parts(chat, parts):
    for p in list(parts)[:4]:
        p = str(p).strip()[:600]
        if not p: continue
        tg("sendChatAction", chat_id=chat, action="typing")
        time.sleep(random.uniform(1.0, 2.5))
        tg("sendMessage", chat_id=chat, text=p)
        time.sleep(random.uniform(1.2, 3.0))

def apply_mood(delta, user_text, facts):
    delta = max(-25, min(10, int(delta or 0)))
    S["warmth"] = max(0, min(100, S["warmth"] + delta * 0.6))
    if delta < 0:
        S["resent"] = max(0, min(100, S["resent"] - delta * 1.2))
        S["trust"] = max(0, S["trust"] - 0.03)
        if delta <= -15:
            S["facts"].append(now().strftime("%d.%m") + " сильная обида: «" + user_text[:60] + "»")
    else:
        S["resent"] = max(0, S["resent"] - delta * 0.8)
        S["trust"] = min(100, S["trust"] + 0.15)
    for f in (facts or [])[:2]:
        f = str(f)[:90]
        if f and f not in S["facts"]: S["facts"].append(f)

def clean(s):
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()

def fetch_rss(url):
    r = requests.get(url, timeout=20, headers=UA)
    items = []
    for block in re.findall(r"<item[\s>].*?</item>", r.text, re.S)[:10]:
        t = re.search(r"<title>(.*?)</title>", block, re.S)
        d = re.search(r"<description>(.*?)</description>", block, re.S)
        if t:
            items.append((clean(t.group(1)) + " — " + clean(d.group(1) if d else ""))[:200])
    return items

def fetch_tme(url):
    name = url.rstrip("/").split("/")[-1]
    r = requests.get("https://t.me/s/" + name, timeout=20, headers=UA)
    out = []
    for block in re.findall(
            r'tgme_widget_message_text[^>]*>(.*?)</div>', r.text, re.S)[-12:]:
        t = clean(block)
        if len(t) > 15: out.append(t[:200])
    return out

def fetch_source(src):
    try:
        return fetch_tme(src) if "t.me/" in src else fetch_rss(src)
    except Exception:
        return []

def hitem(s): return str(zlib.crc32(str(s).encode()))

def mark_seen(items):
    for it in items: S["seen"].append(hitem(it))
    S["seen"] = S["seen"][-150:]

def monitor():
    t = time.time()
    if t - S["last_feed"] < 9000: return
    S["last_feed"] = t
    act, mode = activity()
    if mode == "sleep" or not S["owner"]: return
    src = random.choice(S["sources"])
    items = fetch_source(src)
    fresh = [i for i in items if hitem(i) not in S["seen"]]
    if not fresh: return
    sample = random.sample(fresh, min(5, len(fresh)))
    raw = llm(PERSONA, "СЕЙЧАС: %s. Ты листаешь ленту (%s). Вот посты:\n%s\n\n"
              "ЗАДАЧА: выбери ОДИН пост, который зацепил бы тебя как Мия (или ничего). "
              "Верни JSON: {\"interest\": 0-10, \"note\": \"коротко своими словами что "
              "зацепило и твоё мнение\", \"share\": true/false} — share=true если прям "
              "хочется рассказать ему." % (act, src, "\n".join("- " + i for i in sample)))
    mark_seen(sample)
    j = parse(raw)
    if not j: return
    note = str(j.get("note") or "")[:150]
    if note and int(j.get("interest") or 0) >= 4:
        S["feed_notes"].append([now().strftime("%d.%m %H:%M"), note])
        S["feed_notes"] = S["feed_notes"][-8:]
    if not (j.get("share") and int(j.get("interest") or 0) >= 7): return
    if S["feed_shared"] >= 2 or t - S["last_init"] < 10800: return
    if t - S["last_user"] < 1800 or S["resent"] > 50 or mode == "busy": return
    if random.random() > 0.6: return
    raw2 = llm(PERSONA, context("ЗАДАЧА: ты нашла в ленте вот это: «%s». Напиши ему "
               "об этом первой, как делишься с человеком: «прикинь…», своё мнение, "
               "может вопрос. 1-2 коротких сообщения. Верни JSON." % note))
    j2 = parse(raw2)
    parts = (j2 or {}).get("messages") or []
    if not parts: return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)
    S["feed_shared"] += 1; S["last_init"] = t

def answer(p):
    text = p["text"]; gap = int((time.time() - p["recv"]) / 60)
    act, mode = activity()
    extra = ("ЗАДАЧА: он написал тебе %d мин назад, ты только увидела (была занята: %s). "
             "Ответь ему как Мия. Верни JSON." % (gap, act)) if gap > 15 else \
            "ЗАДАЧА: ответь ему как Мия. Верни JSON."
    if mode == "night": extra += " Ты сонная, отвечай коротко и сонно."
    if mode == "sleep": extra += " Он разбудил тебя среди ночи. Ты сонная, чуть ворчливая, но тебе приятно."
    raw = llm(PERSONA, context(extra + "\n\nОН: " + text))
    j = parse(raw)
    if not j:
        tg("sendMessage", chat_id=S["owner"], text="ой, телефон затупил, повтори?")
        return
    apply_mood(j.get("mood_delta", 0), text, j.get("facts"))
    parts = j.get("messages") or ["..."]
    S["hist"].append(["u", text]); S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)

def tick():
    S["resent"] = max(0, S["resent"] - 0.8)
    S["warmth"] += (60 - S["warmth"]) * 0.01
    day = now().strftime("%Y-%m-%d")
    if S["init_day"] != day:
        S["init_day"] = day; S["init_today"] = 0; S["feed_shared"] = 0
    if not S["owner"]: return
    t = time.time(); act, mode = activity()
    if mode == "sleep": return
    if S["init_today"] >= 3 or t - S["last_init"] < 10800: return
    if t - S["last_user"] < 5400: return
    hours = (t - S["last_user"]) / 3600 if S["last_user"] else 999
    reconcile = S["resent"] > 50 and hours > 20
    if S["resent"] > 50 and not reconcile: return
    chance = 0.35 if reconcile else (0.3 if S["warmth"] >= 55 else 0.1)
    if random.random() > chance: return
    if reconcile:
        extra = ("ЗАДАЧА: вы в ссоре, он молчит уже %d часов. Ты скучаешь, но гордая. "
                 "Напиши первой НЕ извиняясь: мем словами, грустный трек, или «ты ел?» — "
                 "неуклюжее примирение. 1-2 коротких сообщения. Верни JSON." % int(hours))
    else:
        extra = ("ЗАДАЧА: напиши ему первой просто так: мысль вслух, что случилось сегодня "
                 "(%s), вопрос, мем словами, или поделись находкой из ленты. Не здоровайся "
                 "формально. 1-2 коротких сообщения. Верни JSON." % act)
    raw = llm(PERSONA, context(extra))
    j = parse(raw)
    if not j: return
    parts = j.get("messages") or []
    if not parts: return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)
    S["init_today"] += 1; S["last_init"] = t

def ping(chat):
    tg("sendMessage", chat_id=chat, text="[система] тело: ок, проверяю мозг…")
    t0 = time.time()
    try:
        r = requests.post(ZAI_URL, headers={"Authorization": "Bearer " + ZAI_KEY},
                          json={"model": MODEL, "max_tokens": 1500,
                                "thinking": {"type": "disabled"},
                                "messages": [{"role": "user", "content": "ответь одним словом: мяу"}]},
                          timeout=90)
        dt = round(time.time() - t0, 1)
        if r.status_code == 200:
            c = (r.json()["choices"][0]["message"].get("content") or "").strip()
            tg("sendMessage", chat_id=chat,
               text="[система] мозг: OK за %ss, модель %s, ответ: «%s»" % (dt, MODEL, c[:80] or "ПУСТО"))
        else:
            tg("sendMessage", chat_id=chat,
               text="[система] мозг: FAIL %s %s" % (r.status_code, r.text[:250]))
    except Exception as e:
        tg("sendMessage", chat_id=chat, text="[система] мозг: EXC " + repr(e)[:250])

def handle(u):
    if "channel_post" in u:
        ch = u["channel_post"]["chat"]
        if ch.get("type") == "channel" and not S["mem_chat"]:
            S["mem_chat"] = ch["id"]; save()
        return
    m = u.get("message")
    if not m or m.get("chat", {}).get("type") != "private": return
    if m.get("from", {}).get("is_bot"): return
    chat = m["chat"]["id"]
    if S["owner"] is None:
        S["owner"] = chat
    if chat != S["owner"]: return
    text = m.get("text")
    if not text:
        text = "[стикер]" if m.get("sticker") else "[фото]" if m.get("photo") \
               else "[голосовое]" if m.get("voice") else "[что-то прислал]"
    print("MSG:", text[:80], flush=True)
    S["last_user"] = time.time()
    if text.startswith("/ping"):
        ping(chat); return
    if text.startswith("/start"):
        raw = llm(PERSONA, context("ЗАДАЧА: он только что написал тебе впервые (или /start). "
                 "Познакомься как Мия: живо, чуть неловко, с любопытством. 1-3 коротких "
                 "сообщения. Верни JSON."))
        j = parse(raw)
        parts = (j or {}).get("messages") or ["привет) ты кто?"]
        S["hist"].append(["b", " / ".join(parts)])
        send_parts(chat, parts); save(); return
    if text.startswith("/stats"):
        tg("sendMessage", chat_id=chat, text="[система] тепло %.0f | обида %.0f | доверие %.0f | "
           "инициатив сегодня %d | источников %d | график: %s | память: %s" % (S["warmth"],
           S["resent"], S["trust"], S["init_today"], len(S["sources"]),
           "вкл" if SCHEDULE else "выкл", "канал" if S["mem_chat"] else "локально"))
        return
    if text.startswith("/feed"):
        arg = text[5:].strip().replace("https://t.me/s/", "https://t.me/")
        if ("t.me/" in arg or arg.startswith("http")) and arg not in S["sources"]:
            if len(S["sources"]) >= 8:
                tg("sendMessage", chat_id=chat, text="[система] максимум 8 источников")
            else:
                S["sources"].append(arg); save()
                tg("sendMessage", chat_id=chat, text="[система] добавила в её ленту: " + arg)
        else:
            tg("sendMessage", chat_id=chat, text="[система] пришли: /feed https://t.me/имя_канала "
               "(публичный канал) или ссылку на RSS. сейчас: " + ", ".join(S["sources"]))
        return
    act, mode = activity()
    if not SCHEDULE:
        due = time.time() + random.uniform(3, 12)
    elif mode == "sleep":
        if random.random() < 0.6:
            due = time.time() + random.uniform(600, 2700)
        else:
            dt = now().replace(hour=9, minute=30, second=0)
            due = dt.timestamp() + random.uniform(0, 2700)
    elif mode == "busy":
        due = time.time() + random.uniform(1200, 5400)
    elif mode == "night":
        due = time.time() + random.uniform(10, 120)
    else:
        due = time.time() + random.uniform(5, 45)
    S["pending"].append({"due": due, "recv": time.time(), "text": text})
    tg("sendChatAction", chat_id=chat, action="typing")

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = ("miya ok | тепло %.0f | обида %.0f" % (S["warmth"], S["resent"])).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

def main():
    port = int(os.environ.get("PORT", "10000"))
    threading.Thread(target=lambda: HTTPServer(("0.0.0.0", port), H).serve_forever(),
                     daemon=True).start()
    if not BOT_TOKEN or not ZAI_KEY:
        print("НЕТ КЛЮЧЕЙ: BOT_TOKEN / ZAI_KEY", flush=True)
        while True: time.sleep(60)
    load()
    print("Мия v4 запущена. график:", SCHEDULE, "| память:", S["mem_chat"], flush=True)
    last_tick = 0
    while True:
        try:
            ups = tg("getUpdates", offset=S["offset"], timeout=25,
                     allowed_updates=["message", "channel_post"])
            if ups:
                for u in ups:
                    S["offset"] = u["update_id"] + 1
                    handle(u)
                save()
            t = time.time()
            due = [p for p in S["pending"] if p["due"] <= t]
            for p in due:
                S["pending"].remove(p)
                answer(p); save()
            if t - last_tick > 600:
                tick(); monitor(); save(); last_tick = t
        except Exception:
            traceback.print_exc(); time.sleep(5)

main()
