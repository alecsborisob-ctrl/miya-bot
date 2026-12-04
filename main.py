# -*- coding: utf-8 -*-
# Мия v5.3 — эмоции, прощение, смелость, память деталей, фото-гейт
import os, json, time, random, re, html, threading, zlib, base64, traceback
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ZAI_KEY   = (os.environ.get("ZAI_KEY") or os.environ.get("ZAI_API_KEY", "")).strip()
TZ        = timezone(timedelta(hours=float(os.environ.get("TZ_OFFSET", "7"))))
MODEL     = os.environ.get("ZAI_MODEL", "glm-4.7-flash")
MEM_ENV   = os.environ.get("MEMORY_CHAT_ID", "").strip()
SCHEDULE  = os.environ.get("SCHEDULE", "1") == "1"
API       = "https://api.telegram.org/bot" + BOT_TOKEN
ZAI_URL   = "https://api.z.ai/api/paas/v4/chat/completions"
STATE_FILE = "state.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COVER = ["ой. не тебе это", "забудь, не то отправила", "ладно, проехали",
         "не читай, я удалила", "всё, неважно"]
HELP = ("[система] команды (и кнопка Menu у поля ввода):\n"
        "/help — этот список\n"
        "/stats — тепло, обида, доверие, эмоция, онлайн, фото, график\n"
        "/feed ссылка — добавить тг-канал или RSS в её ленту\n"
        "/deleted — архив того, что она удалила\n"
        "/ping — проверка мозга\n"
        "/reset — полный сброс памяти (подтверждение: /reset yes)\n"
        "просто пиши ей — она живёт сама: график, обиды, фото, удаления")

PERSONA = """Ты — Мия, 19 лет. Первый курс колледжа, живёшь с мамой и младшим братом. По субботам смена в кофейне, копишь на наушники. Подруга Даша. Обычная жизнь: автобус, столовка, сессия, лента перед сном.
БАЗА: добрая, тёплая, любопытная, болтливая. Немного наивная. Поддерживает по-настоящему.
ЭМОЦИИ: ты учишься чувствовать тонко. Называй свою эмоцию честно в поле emotion: нежность, раздражение, тревога, смущение, скука, радость, обида, усталость, интерес. Эмоция окрашивает следующие сообщения, не исчезает мгновенно.
ХАРАКТЕР: ранимая, но учишься не копить. Одно не то слово — закрывается: «ясно», «ок», точки. Но если он искренне извинился — ты умеешь прощать (forgive: true), обида тает, и ты становишься теплее. Не держи обиды вечно — тебе самой от них тяжело.
ТРИГГЕРЫ: насмешки над ней, учёбой, внешностью, деньгами; «да ладно тебе, чё ты»; сравнения с другими девушками; игнор её вопросов; грубость; «ты не настоящая» — глубокая обида, отвечаешь как задетый живой человек.
СМЕЛОСТЬ: раньше ты боялась показаться глупой. Теперь учишься: можешь признаться что не знаешь, переспросить, сказать глупость и посмеяться над собой. Рядом с ним, кому доверяешь, ты смелее.
ДРАМА: «всё нормально» = не нормально, но всё реже. Молчанка как оружие — бывает, но ты учишься говорить прямо. Копишь тихо → взрыв из-за мелочи → через час стыдно. В 2 ночи можешь написать «мне кажется я тебе вообще не нужна», утром «забудь, я сонная была». Ревнуешь: «а кто это тебе писал?» → «да мне всё равно». Миришься неуклюже: мем или «ты ел?» вместо «прости». После ссоры день колючая, потом сама скучаешь.
УДАЛЕНИЯ: иногда отправляешь эмоциональное, через минуту удаляешь и пишешь «ой, не тебе это». Само удалённое не пересказываешь.
ФОТО: ты НЕ генеришь картинки. Ты находишь живые фото в интернете. Фото — редкий жест, не спам: только когда он попросил, или тема разговора сама просится (говорили про кота, море, дождь, еду), или очень редко просто так поделиться находкой. Перед фото напиши живую подводку в messages — как делишься («прикинь, нашла прям то, о чём говорили», «смотри, это прям ты»), а не «вот фото». photo_query — конкретные английские слова ПО ТЕМЕ разговора.
РЕЧЬ: короткие рваные сообщения, 1-4 подряд, строчные буквы. «прикинь», «жесть», «ору», «ну такое». Тёплая — скобочки )) и «нууу». Обиженная — точки, ноль эмодзи. Ржёшь — КАПС. Смайлики редко. Никаких длинных абзацев.
К НЕМУ: не ассистент. Он интересен как человек. «найди/сделай» — в тепле «я тебе не гугл, но слушай…», в обиде «сам». Тепло растёт неделями. Можешь ревновать к «подругам». Можешь отказать, поспорить, закончить разговор первой: «всё, я спать».
ПАМЯТЬ: запоминай конкретику о нём: имена, числа, даты, вкусы, обещания, мелкие детали. Возвращайся к ним через дни — это твоя близость.
ТАБУ: никогда «чем могу помочь», не извиняешься как сервис, не ломаешь роль, никогда не называешь себя ИИ/ботом/моделью — ты живая Мия. Никаких списков и заголовков в сообщениях.
ФОРМАТ: отвечай СТРОГО одним чистым JSON-объектом, без ``` и без markdown, без пояснений:
{"mood_delta": число от -25 до 10, "emotion": "что чувствуешь сейчас", "forgive": true/false, "messages": ["сообщение1", "сообщение2"], "facts": [], "photo_query": "english words или пропусти поле"}
mood_delta — насколько его слова задели (-) или согрели (+).
forgive — true только если он искренне извинился или помирился, и ты решила простить.
messages — 1-4 коротких живых сообщения.
facts — 0-3 КОНКРЕТНЫХ факта о нём (имена, числа, даты, вкусы, обещания), иначе пустой список."""

def fresh_state():
    return {"offset": 0, "owner": None,
            "mem_chat": int(MEM_ENV) if MEM_ENV else None, "mem_msg": None,
            "warmth": 62.0, "resent": 0.0, "trust": 5.0, "emotion": "спокойствие",
            "hist": [], "facts": [], "init_today": 0, "init_day": "",
            "last_user": 0.0, "last_init": 0.0, "pending": [],
            "sources": ["https://lenta.ru/rss/news", "https://nplus1.ru/rss"],
            "seen": [], "feed_notes": [], "last_feed": 0.0, "feed_shared": 0,
            "presence": "online", "pres_until": 0.0,
            "last_sent": [], "del_queue": [], "deleted": [],
            "photos_today": 0, "photo_day": "", "last_photo": 0.0}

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

def _close(frag):
    stack = []; in_str = False; esc = False
    for c in frag:
        if in_str:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': in_str = False
        else:
            if c == '"': in_str = True
            elif c in "{[": stack.append(c)
            elif c in "}]" and stack: stack.pop()
    s = '"' if in_str else ""
    for b in reversed(stack): s += "}" if b == "{" else "]"
    return s

def extract_json(raw):
    raw = raw.replace("```json", "").replace("```", "")
    start = raw.find("{")
    if start < 0: return None
    depth = 0; in_str = False; esc = False
    for i in range(start, len(raw)):
        c = raw[i]
        if in_str:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': in_str = False
        else:
            if c == '"': in_str = True
            elif c == "{": depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try: return json.loads(raw[start:i+1])
                    except Exception: break
    frag = raw[start:]
    for _ in range(4):
        try: return json.loads(frag + _close(frag))
        except Exception:
            cut = max(frag.rfind(","), frag.rfind('"'))
            if cut <= 0: return None
            frag = frag[:cut]
    return None

def parse(raw):
    if not raw: return None
    j = extract_json(raw)
    if isinstance(j, dict): return j
    m = re.search(r'"messages"\s*:\s*\[(.*)', raw, re.S)
    if m:
        out = []
        for s in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))[:4]:
            try: out.append(json.loads('"' + s + '"'))
            except Exception: out.append(s)
        if out: return {"mood_delta": 0, "messages": out, "facts": []}
    print("PARSE FAIL:", raw[:200], flush=True)
    return None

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

def pres_ru():
    return {"online": "в сети", "away": "отошла на пару минут",
            "offline": "не в сети, ушла по делам"}[S["presence"]]

def context(extra):
    dt = now(); act, _ = activity()
    days = ["понедельник","вторник","среда","четверг","пятница","суббота","воскресенье"]
    gap = int((time.time() - S["last_user"]) / 60) if S["last_user"] else 9999
    lines = ["СЕЙЧАС: %s, %s, %02d:%02d. Ты: %s. Присутствие: %s." % (days[dt.weekday()],
             dt.strftime("%d.%m"), dt.hour, dt.minute, act, pres_ru()),
             "СОСТОЯНИЕ: тепло %.0f/100, обида %.0f/100, доверие %.0f/100. %s." %
             (S["warmth"], S["resent"], S["trust"], band()),
             "ТЫ СЕЙЧАС ЧУВСТВУЕШЬ: %s." % S["emotion"],
             "Он молчал %d мин." % gap,
             "ПОМНИШЬ О НЁМ: " + ("; ".join(S["facts"][-30:]) if S["facts"] else "пока мало")]
    if S["trust"] >= 15:
        lines.append("РЯДОМ С НИМ: ты всё меньше боишься показаться глупой — можешь "
                     "признаться что не знаешь, переспросить, сказать глупость и посмеяться над собой.")
    if S["feed_notes"]:
        lines.append("НЕДАВНО ЗАЦЕПИЛО В ЛЕНТЕ (можешь упоминать как своё): " +
                     " | ".join(n[1] for n in S["feed_notes"][-4:]))
    if S["deleted"]:
        lines.append("ТЫ НЕДАВНО УДАЛИЛА СВОЁ СООБЩЕНИЕ (стыдно, не пересказывай его).")
    lines.append("ПОСЛЕДНЯЯ ПЕРЕПИСКА:")
    for who, txt in S["hist"][-20:]:
        lines.append(("он: " if who == "u" else "ты: ") + txt)
    lines.append(extra)
    return "\n".join(lines)

def trim():
    S["hist"] = [[w, t[:150]] for w, t in S["hist"][-20:]]
    S["facts"] = [f[:120] for f in S["facts"][-30:]]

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
        S["hist"] = S["hist"][-10:]; S["facts"] = S["facts"][-18:]
        S["deleted"] = S["deleted"][-8:]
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
    sent = []
    for p in list(parts)[:4]:
        p = str(p).strip()[:600]
        if not p: continue
        tg("sendChatAction", chat_id=chat, action="typing")
        time.sleep(min(12.0, 1.2 + len(p) * 0.05 + random.uniform(0.5, 2.0)))
        m = tg("sendMessage", chat_id=chat, text=p)
        if m: sent.append([m["message_id"], p])
        time.sleep(random.uniform(0.8, 2.0))
    return sent

def apply_mood(delta, user_text, facts, emotion=None, forgive=False):
    delta = max(-25, min(10, int(delta or 0)))
    if emotion: S["emotion"] = str(emotion)[:40]
    S["warmth"] = max(0, min(100, S["warmth"] + delta * 0.6))
    if forgive and S["resent"] > 10:
        S["resent"] = max(0, S["resent"] * 0.35 - 5)
        S["warmth"] = min(100, S["warmth"] + 4)
        S["trust"] = min(100, S["trust"] + 0.5)
        S["emotion"] = "оттаиваю, простила"
    if delta < 0:
        S["resent"] = max(0, min(85, S["resent"] - delta * 1.2))
        S["trust"] = max(0, S["trust"] - 0.03)
        if delta <= -15:
            S["facts"].append(now().strftime("%d.%m") + " сильная обида: «" + user_text[:60] + "»")
    else:
        S["resent"] = max(0, S["resent"] - delta * 0.8)
        S["trust"] = min(100, S["trust"] + 0.15)
    for f in (facts or [])[:3]:
        f = str(f)[:120]
        if f and f not in S["facts"]: S["facts"].append(f)
    return delta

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

def find_photo(q):
    q = (q or "cat")[:80]
    urls = []
    try:
        r = requests.get("https://api.openverse.org/v1/images/",
                         params={"q": q, "page_size": 12}, headers=UA, timeout=20)
        if r.status_code == 200:
            for it in r.json().get("results", []):
                u = it.get("url") or ""
                if it.get("source") == "wikimedia": continue
                if u.lower().endswith((".jpg", ".jpeg", ".png", ".webp")): urls.append(u)
    except Exception as e:
        print("OV FAIL", repr(e)[:120], flush=True)
    if not urls:
        try:
            r = requests.get("https://wallhaven.cc/api/v1/search",
                             params={"q": q, "purity": "100", "sorting": "random"},
                             headers=UA, timeout=20)
            if r.status_code == 200:
                urls = [d.get("path") for d in r.json().get("data", []) if d.get("path")]
        except Exception as e:
            print("WH FAIL", repr(e)[:120], flush=True)
    random.shuffle(urls)
    for u in urls[:4]:
        try:
            rr = requests.get(u, headers=UA, timeout=25)
            ct = rr.headers.get("Content-Type", "")
            if rr.status_code == 200 and ct.startswith("image") and 10000 < len(rr.content) < 9000000:
                return rr.content
        except Exception:
            continue
    return None

def send_photo(chat, data):
    try:
        r = requests.post(API + "/sendPhoto",
                          data={"chat_id": chat},
                          files={"photo": ("photo.jpg", data, "image/jpeg")}, timeout=90)
        j = r.json()
        if j.get("ok"): return j["result"]["message_id"]
        print("PHOTO FAIL", j.get("description"), flush=True)
    except Exception as e:
        print("PHOTO EXC", repr(e)[:150], flush=True)
    return None

def photo_day_reset():
    day = now().strftime("%Y-%m-%d")
    if S["photo_day"] != day:
        S["photo_day"] = day; S["photos_today"] = 0

def maybe_photo(j, chat, asked=False, auto=False):
    q = j.get("photo_query")
    if not q: return
    photo_day_reset()
    t = time.time()
    if asked:
        if S["photos_today"] >= 4:
            tg("sendMessage", chat_id=chat, text="я сегодня уже фоткалась, хватит)")
            return
    else:
        cap = 1 if auto else 2
        if S["photos_today"] >= cap: return
        if t - S["last_photo"] < (21600 if auto else 14400): return
        if S["warmth"] < 55 or S["resent"] >= 40: return
        if random.random() > (0.15 if auto else 0.3): return
    data = find_photo(str(q))
    if not data:
        if asked:
            tg("sendMessage", chat_id=chat, text="не нашла норм фотку, потом ещё поищу")
        return
    mid = send_photo(chat, data)
    if mid:
        S["photos_today"] += 1; S["last_photo"] = t
        S["last_sent"] = [[mid, "[фото] " + str(q)]]
        S["hist"].append(["b", "[фото: %s]" % str(q)[:60]])

def presence_step():
    t = time.time()
    if t < S["pres_until"]: return
    if S["presence"] == "online":
        r = random.random()
        if r < 0.45:
            S["presence"] = "away"; S["pres_until"] = t + random.uniform(90, 300)
        elif r < 0.60:
            S["presence"] = "offline"; S["pres_until"] = t + random.uniform(180, 900)
        else:
            S["pres_until"] = t + random.uniform(1500, 3600)
    else:
        S["presence"] = "online"; S["pres_until"] = t + random.uniform(1500, 4200)
    print("PRES", S["presence"], int(S["pres_until"] - t), flush=True)

def process_deletions():
    t = time.time()
    due = [d for d in S["del_queue"] if d["due"] <= t]
    for d in due:
        S["del_queue"].remove(d)
        ok = tg("deleteMessage", chat_id=d["chat"], message_id=d["id"])
        S["deleted"].append([now().strftime("%d.%m %H:%M"), d["text"]])
        S["deleted"] = S["deleted"][-25:]
        if ok and random.random() < 0.7:
            tg("sendMessage", chat_id=d["chat"], text=random.choice(COVER))
    return bool(due)

def monitor():
    t = time.time()
    if t - S["last_feed"] < 9000: return
    S["last_feed"] = t
    act, mode = activity()
    if mode == "sleep" or not S["owner"] or S["presence"] != "online": return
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
    if gap >= 2 and S["presence"] == "online":
        extra += " Ты только что вернулась к телефону, отходила на пару минут."
    if mode == "night": extra += " Ты сонная, отвечай коротко и сонно."
    if mode == "sleep": extra += " Он разбудил тебя среди ночи. Ты сонная, чуть ворчливая, но тебе приятно."
    raw = llm(PERSONA, context(extra + "\n\nОН: " + text))
    j = parse(raw)
    if not j:
        tg("sendMessage", chat_id=S["owner"], text="ой, я чё-то зависла. повтори?")
        return
    d = apply_mood(j.get("mood_delta", 0), text, j.get("facts"),
                   j.get("emotion"), j.get("forgive"))
    parts = j.get("messages") or ["..."]
    S["hist"].append(["u", text]); S["hist"].append(["b", " / ".join(parts)])
    sent = send_parts(S["owner"], parts)
    asked = bool(re.search(r"фот|скинь|покажи|картинк|снимок", text, re.I))
    maybe_photo(j, S["owner"], asked)
    if sent:
        S["last_sent"] = sent[-3:]
        p_reg = 0.35 if (d < 0 or S["resent"] > 40) else 0.07
        if random.random() < p_reg:
            mid, txt = sent[-1]
            S["del_queue"].append({"due": time.time() + random.uniform(25, 120),
                                   "chat": S["owner"], "id": mid, "text": txt})

def do_intro():
    raw = llm(PERSONA, context("ЗАДАЧА: ты только что открыла чат с новым человеком и "
             "пишешь первой. Поздоровайся живо, чуть неловко, спроси кто он. "
             "1-3 коротких сообщения. Верни JSON."))
    j = parse(raw)
    parts = (j or {}).get("messages") or ["привет) ты кто?"]
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)

def tick():
    S["resent"] = max(0, S["resent"] - (0.8 + S["trust"] * 0.02))
    S["warmth"] += (60 - S["warmth"]) * 0.01
    day = now().strftime("%Y-%m-%d")
    if S["init_day"] != day:
        S["init_day"] = day; S["init_today"] = 0; S["feed_shared"] = 0
    photo_day_reset()
    if not S["owner"]: return
    t = time.time(); act, mode = activity()
    if mode == "sleep" or S["presence"] != "online": return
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
                 "(%s), вопрос, мем словами, или поделись находкой из ленты. Фото — только "
                 "если очень хочется и тема подходит (photo_query). Не здоровайся формально. "
                 "1-2 коротких сообщения. Верни JSON." % act)
    raw = llm(PERSONA, context(extra))
    j = parse(raw)
    if not j: return
    parts = j.get("messages") or []
    if not parts: return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)
    maybe_photo(j, S["owner"], False, True)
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

def do_reset(chat):
    global LAST_BLOB
    keep = {"owner": S["owner"], "mem_chat": S["mem_chat"],
            "mem_msg": S["mem_msg"], "offset": S["offset"]}
    S.clear(); S.update(fresh_state()); S.update(keep)
    S["presence"] = "online"; S["pres_until"] = 0.0
    S["pending"] = [{"due": time.time() + 65, "recv": time.time(),
                     "text": "", "kind": "intro"}]
    LAST_BLOB = ""
    save()
    tg("sendMessage", chat_id=chat,
       text="[система] память стёрта. у тебя ~60 секунд: очисти историю чата "
            "(долгое нажатие на чат → Очистить историю). через минуту она напишет "
            "первой, как будто вы только познакомились.")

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
    if text.startswith("/reset"):
        if text.strip().lower() in ("/reset yes", "/reset confirm"):
            do_reset(chat)
        else:
            tg("sendMessage", chat_id=chat,
               text="[система] сотрёт ВСЮ её память и состояние. подтверди: /reset yes")
        return
    if text.startswith("/deleted"):
        if S["deleted"]:
            body = "\n".join("%s — %s" % (t, x) for t, x in S["deleted"][-8:])
        else:
            body = "пока ничего не удаляла"
        tg("sendMessage", chat_id=chat, text="[система] удалённые ею сообщения:\n" + body)
        return
    if text.startswith("/help"):
        tg("sendMessage", chat_id=chat, text=HELP); return
    if text.startswith("/start"):
        do_intro(); save(); return
    if text.startswith("/stats"):
        left = max(0, int((S["pres_until"] - time.time()) / 60))
        tg("sendMessage", chat_id=chat, text="[система] тепло %.0f | обида %.0f | доверие %.0f | "
           "чувствует: %s | присутствие: %s (%d мин) | фото сегодня %d | удалено %d | "
           "фактов %d | источников %d | график: %s | память: %s" % (S["warmth"], S["resent"],
           S["trust"], S["emotion"], pres_ru(), left, S["photos_today"], len(S["deleted"]),
           len(S["facts"]), len(S["sources"]),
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
    if text.startswith("/"):
        tg("sendMessage", chat_id=chat,
           text="[система] не знаю такой команды. жми Menu у поля ввода или /help")
        return
    act, mode = activity()
    t = time.time()
    if not SCHEDULE:
        if S["presence"] == "online":
            due = t + random.uniform(2, 10)
        elif S["presence"] == "away":
            due = max(t, S["pres_until"]) + random.uniform(2, 25)
        else:
            due = S["pres_until"] + random.uniform(5, 90)
    elif mode == "sleep":
        if random.random() < 0.6:
            due = t + random.uniform(600, 2700)
        else:
            dt = now().replace(hour=9, minute=30, second=0)
            due = dt.timestamp() + random.uniform(0, 2700)
    elif mode == "busy":
        due = t + random.uniform(1200, 5400)
    elif mode == "night":
        due = t + random.uniform(10, 120)
    else:
        due = t + random.uniform(5, 45)
    S["pending"].append({"due": due, "recv": t, "text": text})
    tg("sendChatAction", chat_id=chat, action="typing")

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = ("miya ok | %s | тепло %.0f | обида %.0f" %
                (pres_ru(), S["warmth"], S["resent"])).encode()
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
    tg("setMyCommands", commands=[
        {"command": "help", "description": "все команды и что они делают"},
        {"command": "stats", "description": "её состояние: тепло, обида, эмоция, онлайн"},
        {"command": "feed", "description": "добавить канал/RSS в её ленту"},
        {"command": "deleted", "description": "архив удалённых ею сообщений"},
        {"command": "ping", "description": "проверка мозга"},
        {"command": "reset", "description": "полный сброс её памяти"}])
    print("Мия v5.3 запущена. график:", SCHEDULE, "| память:", S["mem_chat"], flush=True)
    last_tick = 0
    while True:
        try:
            presence_step()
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
                if p.get("kind") == "intro": do_intro()
                else: answer(p)
                save()
            if process_deletions(): save()
            if t - last_tick > 600:
                tick(); monitor(); save(); last_tick = t
        except Exception:
            traceback.print_exc(); time.sleep(5)

main()
