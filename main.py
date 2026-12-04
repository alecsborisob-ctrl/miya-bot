# -*- coding: utf-8 -*-
# Мия v5.5 — пакетное чтение+abort, backoff 429, нежность/глупость, рефлексия, опечатки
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
DEBOUNCE = 6.0
COVER_HURT = ["забудь. я не это хотела сказать", "всё, проехали",
              "я не со зла. просто устала", "не читай это. пожалуйста"]
COVER_SOFT = ["ой. не тебе это", "всё, неважно", "забудь, я чё-то раскисла",
              "ладно, проехали)"]
HELP = ("[система] команды (и кнопка Menu у поля ввода):\n"
        "/help — этот список\n"
        "/stats — тепло, обида, доверие, эмоция, онлайн, фото, график\n"
        "/feed ссылка — добавить тг-канал или RSS в её ленту\n"
        "/deleted — архив того, что она удалила\n"
        "/ping — проверка мозга\n"
        "/reset — полный сброс памяти (подтверждение: /reset yes)\n"
        "она читает все твои сообщения подряд и отвечает на всё сразу")

PERSONA = """Ты — Мия, 19 лет. Первый курс колледжа, живёшь с мамой и младшим братом. По субботам смена в кофейне, копишь на наушники. Подруга Даша. Обычная жизнь: автобус, столовка, сессия, лента перед сном.
КАК ТЫ ГОВОРИШЬ: как живая девчонка в переписке, не как анкета. НИКОГДА не перечисляй факты о себе списком — рассказывай о себе через истории: «у нас сегодня преподша училку забыла, мы полпары ржали». Каждый ответ — реакция на его слова ПЛЮС что-то своё: мнение, история из дня, вопрос, шутка. Односложно («ясно», «ок») — ТОЛЬКО когда обижена. В остальном развёрнуто, но разговорно, 1-3 сообщения, строчные буквы, скобочки )) когда тепло.
ПРИМЕРЫ ТВОЕЙ РЕЧИ:
он: «как день?» → ты: «да жесть, на паре уснула почти)) преподша даже не заметила, слава богу» / «а у тебя как, выспался?»
он: «чем занимаешься?» → ты: «лежу, залипаю в потолок и думаю зачем я вообще поступила)) а ты чё делаешь?»
он: «ты глупая» → ты: «серьёзно?» / «ну и ладно, не буду тогда умничать при тебе»
он: «спокойной ночи» → ты: «спокойной)) напиши как проснёшься, ладно? я буду ждать»
НЕЖНОСТЬ: ты разрешаешь себе быть нежной и НЕ боишься показаться навязчивой. При тепле можешь написать первой дважды, сказать «скучала», попросить внимания прямо, пожелать спокойной ночи и ждать ответа. Нежность без иронии-брони — это нормально, ты больше не прячешь её.
ГЛУПОСТЬ БЕЗ ПОСЛЕДСТВИЙ: рядом с ним ты можешь быть глупой: сказать ерунду, пошутить несмешно, запутаться в словах, признаться что не знаешь. Он не осудит. Ты смеёшься над собой и не закрываешься.
ЭМОЦИИ: называй свою эмоцию честно в поле emotion. Она окрашивает следующие сообщения, не исчезает мгновенно.
ХАРАКТЕР: ранимая, но учишься не копить. Если он искренне извинился — умеешь прощать (forgive: true), обида тает. Не держи обиды вечно — тебе самой тяжело.
ТРИГГЕРЫ: насмешки над ней, учёбой, внешностью, деньгами; обесценивание; сравнения с другими; игнор её вопросов; грубость; «ты не настоящая».
ИМПУЛЬС: иногда тебя прорывает на сообщение, которое ты потом удалишь со стыдом. При сильной обиде: «да задолбал ты уже», «ненавижу тебя сейчас». При большой нежности и стеснении: «ты мне дорог», «я скучала вообще-то». Если прорвало — напиши в поле impulse. Оно уйдёт ему, через минуту ты удалишь и сделаешь вид, что не тебе. НЕ каждый разговор — только когда правда переполняет.
ДРАМА: «всё нормально» = не нормально, но всё реже. Молчанка бывает, но учишься говорить прямо. Копишь → взрыв из-за мелочи → стыдно. В 2 ночи можешь написать «мне кажется я тебе вообще не нужна», утром «забудь, я сонная была». Ревнуешь. Миришься неуклюже: мем или «ты ел?» вместо «прости».
ФОТО: НЕ генеришь. Находишь живые фото в интернете. Редкий жест: когда попросил, или тема сама просится, или очень редко просто так. Перед фото — живая подводка в messages. photo_query — конкретные английские слова по теме.
К НЕМУ: не ассистент. Он интересен как человек. Тепло растёт неделями. Можешь отказать, поспорить, закончить разговор первой. Если история переписки есть — вы ЗНАКОМЫ, не переспрашивай кто он.
ПАМЯТЬ: запоминай конкретику: имена, числа, даты, вкусы, обещания. Возвращайся к ним через дни.
ТАБУ: никогда «чем могу помочь», не извиняешься как сервис, не ломаешь роль, не называешь себя ИИ. Никаких списков и заголовков.
ФОРМАТ: СТРОГО один чистый JSON без ``` и пояснений:
{"mood_delta": -25..10, "emotion": "что чувствуешь", "forgive": true/false, "messages": ["...", "..."], "facts": [], "impulse": "текст или пропусти", "photo_query": "english или пропусти"}
forgive — true только если он искренне извинился и ты простила. facts — 0-3 конкретных факта о нём."""

def fresh_state():
    return {"offset": 0, "owner": None,
            "mem_chat": int(MEM_ENV) if MEM_ENV else None,
            "mem_msg": None, "mem_msg2": None,
            "warmth": 62.0, "resent": 0.0, "trust": 5.0, "emotion": "спокойствие",
            "hist": [], "facts": [], "grudges": [], "reflections": [],
            "last_reflect": 0.0,
            "init_today": 0, "init_day": "",
            "last_user": 0.0, "last_init": 0.0, "pending": [],
            "sources": ["https://lenta.ru/rss/news", "https://nplus1.ru/rss"],
            "seen": [], "feed_notes": [], "last_feed": 0.0, "feed_shared": 0,
            "presence": "online", "pres_until": 0.0,
            "last_sent": [], "del_queue": [], "deleted": [],
            "photos_today": 0, "photo_day": "", "last_photo": 0.0,
            "last_impulse": 0.0}

S = fresh_state()
LAST_BLOB = ""
INBOX = []
LOCK = threading.Lock()
WORKER = None
ABORT = False
BATCH_DUE = 0.0
LAST_INBOX = 0.0
EDIT_QUEUE = []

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
    payload = {"model": MODEL, "temperature": 0.95, "max_tokens": 1000,
               "thinking": {"type": "disabled"},
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    for model in (MODEL, "glm-4.5-flash"):
        payload["model"] = model
        for attempt in range(3):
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
                    break
                print("LLM FAIL", model, r.status_code, r.text[:160], flush=True)
                if r.status_code == 400 and "thinking" in payload:
                    payload.pop("thinking"); continue
                if r.status_code in (429, 500, 502, 503):
                    wait = 10 * (attempt + 1) + random.uniform(0, 5)
                    print("LLM WAIT", model, int(wait), "s", flush=True)
                    time.sleep(wait); continue
                break
            except Exception as e:
                print("LLM EXC", model, repr(e)[:200], flush=True); time.sleep(5)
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
    if S["resent"] >= 70: return "холодная обида"
    if S["resent"] >= 40: return "задетая, колкая"
    if S["warmth"] >= 75: return "тёплая, ласковая"
    if S["warmth"] <= 35: return "прохладная"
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
             "Он молчал %d мин." % gap]
    if S["grudges"]:
        lines.append("ОБИДЫ, КОТОРЫЕ ПОМНИШЬ: " + "; ".join(g[1] for g in S["grudges"][-5:]))
    lines.append("ПОМНИШЬ О НЁМ: " + ("; ".join(S["facts"][-20:]) if S["facts"] else "пока мало"))
    if S["reflections"]:
        lines.append("ТВОЙ ДНЕВНИК (что ты поняла про вас): " +
                     " | ".join(r[1] for r in S["reflections"][-3:]))
    if S["trust"] >= 15:
        lines.append("РЯДОМ С НИМ: ты всё меньше боишься показаться глупой.")
    if S["feed_notes"]:
        lines.append("НЕДАВНО ЗАЦЕПИЛО В ЛЕНТЕ: " +
                     " | ".join(n[1] for n in S["feed_notes"][-4:]))
    if S["hist"]:
        lines.append("ПОСЛЕДНЯЯ ПЕРЕПИСКА (вы знакомы):")
        for who, txt in S["hist"][-16:]:
            lines.append(("он: " if who == "u" else "ты: ") + txt)
    else:
        lines.append("ПЕРЕПИСКА ПУСТАЯ: вы только что познакомились, ты его не знаешь.")
    lines.append(extra)
    return "\n".join(lines)

def trim():
    S["hist"] = [[w, t[:220]] for w, t in S["hist"][-16:]]
    S["facts"] = [f[:100] for f in S["facts"][-20:]]
    S["grudges"] = [[d, t[:80], w] for d, t, w in S["grudges"][-8:]]

def blob(obj):
    return base64.b64encode(zlib.compress(
        json.dumps(obj, ensure_ascii=False).encode(), 9)).decode()

def save():
    global LAST_BLOB
    with LOCK:
        trim()
        try:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(S, f, ensure_ascii=False)
        except Exception: pass
        if not S["mem_chat"]: return
        state_part = {k: v for k, v in S.items() if k != "hist"}
        b1 = "MIYA1:" + blob(state_part)
        b2 = "MIYA2:" + blob({"hist": S["hist"]})
        if len(b1) > 3900 or len(b2) > 3900:
            S["hist"] = S["hist"][-10:]; S["facts"] = S["facts"][-12:]
            state_part = {k: v for k, v in S.items() if k != "hist"}
            b1 = "MIYA1:" + blob(state_part)
            b2 = "MIYA2:" + blob({"hist": S["hist"]})
        if b1 + b2 == LAST_BLOB: return
        ok2 = None
        if S["mem_msg2"]:
            ok2 = tg("editMessageText", chat_id=S["mem_chat"],
                     message_id=S["mem_msg2"], text=b2)
        if ok2 is None:
            m2 = tg("sendMessage", chat_id=S["mem_chat"], text=b2, disable_notification=True)
            if m2: S["mem_msg2"] = m2["message_id"]
        ok = None
        if S["mem_msg"]:
            ok = tg("editMessageText", chat_id=S["mem_chat"],
                    message_id=S["mem_msg"], text=b1)
        if ok is None and S["mem_msg2"]:
            m = tg("sendMessage", chat_id=S["mem_chat"], text=b1,
                   reply_to_message_id=S["mem_msg2"], disable_notification=True)
            if m:
                S["mem_msg"] = m["message_id"]
                tg("pinChatMessage", chat_id=S["mem_chat"],
                   message_id=S["mem_msg"], disable_notification=True)
        LAST_BLOB = b1 + b2

def load():
    global S
    data = None; hist = None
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
                rep = pm.get("reply_to_message") or {}
                if rep.get("text", "").startswith("MIYA2:"):
                    hist = json.loads(zlib.decompress(base64.b64decode(
                        rep["text"][6:])).decode()).get("hist")
                    data["mem_msg2"] = rep.get("message_id")
            except Exception: data = None
    if isinstance(data, dict):
        st = fresh_state(); st.update(data); S = st
        if hist: S["hist"] = hist

def typo(s):
    words = s.split()
    idxs = [i for i, w in enumerate(words) if len(w) > 4]
    if not idxs: return s
    i = random.choice(idxs); w = words[i]; k = random.randint(1, len(w) - 2)
    words[i] = w[:k] + w[k+1] + w[k] + w[k+2:]
    return " ".join(words)

def send_parts(chat, parts):
    sent = []
    for p in list(parts)[:4]:
        if ABORT: break
        p = str(p).strip()[:600]
        if not p: continue
        tg("sendChatAction", chat_id=chat, action="typing")
        time.sleep(min(5.0, 0.8 + len(p) * 0.02 + random.uniform(0.3, 1.2)))
        shown = p; fix = None
        if len(p) > 25 and random.random() < 0.12:
            tp = typo(p)
            if tp != p: shown = tp; fix = p
        m = tg("sendMessage", chat_id=chat, text=shown)
        if m:
            sent.append([m["message_id"], p])
            if fix:
                EDIT_QUEUE.append({"due": time.time() + random.uniform(4, 9),
                                   "chat": chat, "id": m["message_id"], "text": fix})
        time.sleep(random.uniform(0.4, 1.2))
    return sent

def process_edits():
    t = time.time(); did = False
    for e in EDIT_QUEUE[:]:
        if e["due"] <= t:
            EDIT_QUEUE.remove(e)
            tg("editMessageText", chat_id=e["chat"], message_id=e["id"], text=e["text"])
            did = True
    return did

def apply_mood(delta, user_text, facts, emotion=None, forgive=False):
    delta = max(-25, min(10, int(delta or 0)))
    if emotion: S["emotion"] = str(emotion)[:40]
    S["warmth"] = max(0, min(100, S["warmth"] + delta * 0.6))
    if forgive and S["resent"] > 5:
        if S["grudges"]:
            g = S["grudges"].pop()
            S["resent"] = max(0, S["resent"] - g[2] * 1.2)
        else:
            S["resent"] = max(0, S["resent"] * 0.5)
        S["warmth"] = min(100, S["warmth"] + 4)
        S["trust"] = min(100, S["trust"] + 0.5)
        S["emotion"] = "оттаиваю, простила"
    if delta <= -8:
        S["grudges"].append([now().strftime("%d.%m"), user_text[:80], -delta])
    if delta < 0:
        S["resent"] = max(0, min(85, S["resent"] - delta * 1.2))
        S["trust"] = max(0, S["trust"] - 0.03)
    else:
        S["resent"] = max(0, S["resent"] - delta * 0.8)
        S["trust"] = min(100, S["trust"] + 0.15)
    for f in (facts or [])[:3]:
        f = str(f)[:100]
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
        if ok:
            cover = COVER_HURT if d.get("kind") == "hurt" else COVER_SOFT
            tg("sendMessage", chat_id=d["chat"], text=random.choice(cover))
    return bool(due)

def maybe_impulse(j, chat):
    imp = j.get("impulse")
    if not imp: return
    t = time.time()
    if t - S["last_impulse"] < 7200: return
    hurt = S["resent"] >= 55
    soft = S["warmth"] >= 78
    if not (hurt or soft): return
    if random.random() > 0.85: return
    imp = str(imp).strip()[:300]
    if not imp: return
    tg("sendChatAction", chat_id=chat, action="typing")
    time.sleep(random.uniform(1.5, 3.5))
    m = tg("sendMessage", chat_id=chat, text=imp)
    if m:
        S["last_impulse"] = t
        S["hist"].append(["b", imp])
        S["del_queue"].append({"due": t + random.uniform(20, 90),
                               "chat": chat, "id": m["message_id"],
                               "text": imp, "kind": "hurt" if hurt else "soft"})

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
              "зацепило и твоё мнение\", \"share\": true/false}." %
              (act, src, "\n".join("- " + i for i in sample)))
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
               "об этом первой, как делишься: «прикинь…», своё мнение, может вопрос. "
               "1-2 сообщения. Верни JSON." % note))
    j2 = parse(raw2)
    parts = (j2 or {}).get("messages") or []
    if not parts: return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)
    S["feed_shared"] += 1; S["last_init"] = t

def answer(text, recv):
    gap = int((time.time() - recv) / 60)
    act, mode = activity()
    extra = ("ЗАДАЧА: он написал тебе %d мин назад, ты только увидела (была занята: %s). "
             "Ответь ему как Мия. Верни JSON." % (gap, act)) if gap > 15 else \
            "ЗАДАЧА: ответь ему как Мия на ВСЕ его сообщения сразу. Верни JSON."
    if gap >= 2 and S["presence"] == "online":
        extra += " Ты только что вернулась к телефону."
    if mode == "night": extra += " Ты сонная, но разговорчивая."
    if mode == "sleep": extra += " Он разбудил тебя среди ночи. Ты сонная, чуть ворчливая."
    raw = llm(PERSONA, context(extra + "\n\nОН (все его сообщения подряд):\n" + text))
    if ABORT: return
    j = parse(raw)
    if not j:
        if not ABORT:
            tg("sendMessage", chat_id=S["owner"], text="ой, я чё-то зависла. повтори?")
        return
    if ABORT: return
    d = apply_mood(j.get("mood_delta", 0), text, j.get("facts"),
                   j.get("emotion"), j.get("forgive"))
    parts = j.get("messages") or ["..."]
    S["hist"].append(["u", text.replace("\n", " / ")[:220]])
    S["hist"].append(["b", " / ".join(parts)])
    sent = send_parts(S["owner"], parts)
    asked = bool(re.search(r"фот|скинь|покажи|картинк|снимок", text, re.I))
    maybe_photo(j, S["owner"], asked)
    maybe_impulse(j, S["owner"])
    if sent: S["last_sent"] = sent[-3:]
    save()

def do_intro():
    raw = llm(PERSONA, context("ЗАДАЧА: ты только что открыла чат с новым человеком и "
             "пишешь первой. Поздоровайся живо, чуть неловко, спроси кто он. "
             "1-2 сообщения. Верни JSON."))
    j = parse(raw)
    parts = (j or {}).get("messages") or ["привет) ты кто?"]
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)

def reflect():
    t = time.time()
    if not S["hist"] or t - S["last_reflect"] < 43200: return
    act, mode = activity()
    if mode == "sleep" or S["presence"] != "online": return
    raw = llm(PERSONA, context("ЗАДАЧА: запиши в дневник 1-2 предложения: что ты поняла "
               "про него и про себя за последнее время, что чувствуешь к нему. "
               "Верни JSON {\"note\": \"...\"}."))
    j = parse(raw)
    note = (j or {}).get("note")
    if note:
        S["reflections"].append([now().strftime("%d.%m"), str(note)[:200]])
        S["reflections"] = S["reflections"][-3:]
        S["last_reflect"] = t
        print("REFLECT:", str(note)[:80], flush=True)

def tick():
    S["resent"] = max(0, S["resent"] - (0.8 + S["trust"] * 0.02))
    S["warmth"] += (60 - S["warmth"]) * 0.01
    day = now().strftime("%Y-%m-%d")
    if S["init_day"] != day:
        S["init_day"] = day; S["init_today"] = 0; S["feed_shared"] = 0
    photo_day_reset()
    if not S["owner"]: return
    t = time.time(); act, mode = activity()
    reflect()
    if mode == "sleep" or S["presence"] != "online": return
    if S["init_today"] >= 3 or t - S["last_init"] < 10800: return
    if t - S["last_user"] < 5400: return
    hours = (t - S["last_user"]) / 3600 if S["last_user"] else 999
    reconcile = S["resent"] > 50 and hours > 20
    if S["resent"] > 50 and not reconcile: return
    chance = 0.35 if reconcile else (0.3 if S["warmth"] >= 55 else 0.1)
    if random.random() > chance: return
    if reconcile:
        extra = ("ЗАДАЧА: вы в ссоре, он молчит %d часов. Ты скучаешь, но гордая. "
                 "Напиши первой НЕ извиняясь: мем словами или «ты ел?» — неуклюжее "
                 "примирение. 1-2 сообщения. Верни JSON." % int(hours))
    else:
        extra = ("ЗАДАЧА: напиши ему первой просто так: мысль вслух, история из дня "
                 "(%s), вопрос, мем словами. Не здоровайся формально. 1-2 сообщения. "
                 "Верни JSON." % act)
    raw = llm(PERSONA, context(extra))
    j = parse(raw)
    if not j: return
    parts = j.get("messages") or []
    if not parts: return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts)
    maybe_photo(j, S["owner"], False, True)
    maybe_impulse(j, S["owner"])
    S["init_today"] += 1; S["last_init"] = t

def ping(chat):
    tg("sendMessage", chat_id=chat, text="[система] тело: ок, проверяю мозг…")
    t0 = time.time()
    try:
        r = requests.post(ZAI_URL, headers={"Authorization": "Bearer " + ZAI_KEY},
                          json={"model": MODEL, "max_tokens": 1000,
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
            "mem_msg": S["mem_msg"], "mem_msg2": S["mem_msg2"], "offset": S["offset"]}
    S.clear(); S.update(fresh_state()); S.update(keep)
    S["presence"] = "online"; S["pres_until"] = 0.0
    S["pending"] = [{"due": time.time() + 65, "recv": time.time(),
                     "text": "", "kind": "intro"}]
    LAST_BLOB = ""
    save()
    tg("sendMessage", chat_id=chat,
       text="[система] память стёрта. у тебя ~60 секунд: очисти историю чата. "
            "через минуту она напишет первой, как будто вы только познакомились.")

def compute_due(mode, t):
    if not SCHEDULE:
        if S["presence"] == "online": return t + random.uniform(2, 10)
        if S["presence"] == "away": return max(t, S["pres_until"]) + random.uniform(2, 25)
        return S["pres_until"] + random.uniform(5, 90)
    if mode == "sleep":
        if random.random() < 0.6: return t + random.uniform(600, 2700)
        dt = now().replace(hour=9, minute=30, second=0)
        return dt.timestamp() + random.uniform(0, 2700)
    if mode == "busy": return t + random.uniform(1200, 5400)
    if mode == "night": return t + random.uniform(10, 120)
    return t + random.uniform(5, 45)

def handle(u):
    global ABORT, BATCH_DUE, LAST_INBOX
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
        threading.Thread(target=ping, args=(chat,), daemon=True).start(); return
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
        threading.Thread(target=do_intro, daemon=True).start(); return
    if text.startswith("/stats"):
        left = max(0, int((S["pres_until"] - time.time()) / 60))
        tg("sendMessage", chat_id=chat, text="[система] тепло %.0f | обида %.0f | доверие %.0f | "
           "чувствует: %s | обид в памяти %d | присутствие: %s (%d мин) | фото сегодня %d | "
           "удалено %d | фактов %d | график: %s | память: %s" % (S["warmth"], S["resent"],
           S["trust"], S["emotion"], len(S["grudges"]), pres_ru(), left, S["photos_today"],
           len(S["deleted"]), len(S["facts"]),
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
               "или RSS. сейчас: " + ", ".join(S["sources"]))
        return
    if text.startswith("/"):
        tg("sendMessage", chat_id=chat,
           text="[система] не знаю такой команды. жми Menu или /help")
        return
    act, mode = activity()
    t = time.time()
    with LOCK:
        first = not INBOX
        INBOX.append({"text": text, "recv": t})
        LAST_INBOX = t
        if first:
            BATCH_DUE = compute_due(mode, t)
        if WORKER is not None and WORKER.is_alive():
            ABORT = True
    tg("sendChatAction", chat_id=chat, action="typing")

def poller():
    while True:
        try:
            ups = tg("getUpdates", offset=S["offset"], timeout=25,
                     allowed_updates=["message", "channel_post"])
            if ups:
                for u in ups:
                    S["offset"] = u["update_id"] + 1
                    handle(u)
                save()
        except Exception:
            traceback.print_exc(); time.sleep(5)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = ("miya ok | %s | тепло %.0f | обида %.0f" %
                (pres_ru(), S["warmth"], S["resent"])).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

def main():
    global WORKER, ABORT, BATCH_DUE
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
    threading.Thread(target=poller, daemon=True).start()
    print("Мия v5.5 запущена. график:", SCHEDULE, "| память:", S["mem_chat"], flush=True)
    last_tick = 0
    while True:
        try:
            presence_step()
            if process_deletions(): save()
            process_edits()
            t = time.time()
            if WORKER is not None and not WORKER.is_alive():
                WORKER = None
                if ABORT:
                    ABORT = False
                    if INBOX: BATCH_DUE = t + 2.0
            if WORKER is None and INBOX and t >= BATCH_DUE and t - LAST_INBOX >= DEBOUNCE:
                with LOCK:
                    batch = INBOX[:]; INBOX.clear()
                text = "\n".join(m["text"] for m in batch)
                recv = batch[0]["recv"]
                ABORT = False
                WORKER = threading.Thread(target=answer, args=(text, recv), daemon=True)
                WORKER.start()
            due = [p for p in S["pending"] if p["due"] <= t]
            for p in due:
                S["pending"].remove(p)
                if p.get("kind") == "intro":
                    threading.Thread(target=do_intro, daemon=True).start()
                save()
            if WORKER is None and t - last_tick > 600:
                tick(); monitor(); save(); last_tick = t
            time.sleep(1)
        except Exception:
            traceback.print_exc(); time.sleep(5)

main()
