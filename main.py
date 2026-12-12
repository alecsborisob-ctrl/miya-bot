# -*- coding: utf-8 -*-
# Мия v5.9 final — все фиксы потери сообщений + хаос
import os, json, time, random, re, html, threading, zlib, base64, traceback
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ZAI_KEY   = (os.environ.get("ZAI_KEY") or os.environ.get("ZAI_API_KEY", "")).strip()
TZ        = timezone(timedelta(hours=float(os.environ.get("TZ_OFFSET", "7"))))
MODEL     = os.environ.get("ZAI_MODEL", "glm-4.5-flash")
MEM_ENV   = os.environ.get("MEMORY_CHAT_ID", "").strip()
SCHEDULE  = os.environ.get("SCHEDULE", "1") == "1"
API       = "https://api.telegram.org/bot" + BOT_TOKEN
ZAI_URL   = "https://api.z.ai/api/paas/v4/chat/completions"
STATE_FILE = "state.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
DEBOUNCE = 6.0

SENSES = [
 "за окном кто-то сигналит и никак не уедет", "у соседей через стену бубнит телевизор",
 "на подоконнике сидит голубь и смотрит на тебя как судья", "батарея щёлкает как живая",
 "пахнет чужим борщом из подъезда", "свет от фонаря лежит на стене полосой",
 "во дворе визжат дети, слышно даже через окно", "дождь начался внезапно и сразу сильный",
 "на улице мокрый асфальт блестит оранжевым", "ветер хлопает чьей-то форточкой",
 "в комнате душно, но открыть окно страшно — комары", "на столе остывший чай с плёнкой",
 "носок один пропал, второй смотрит с упрёком", "у учебника обложка ядовито-зелёная, глаза режет",
 "на кружке скол в форме собаки, ты его любишь", "телефон греется в руке как грелка",
 "в наушниках один канал тише, бесит", "за стеной кто-то учит гаммы на пианино, криво",
 "на балконе у соседа сохнет одна наволочка", "снег пошёл и сразу тает",
 "в автобусе пахло мандаринами и мокрой шерстью", "лампа мигает раз в минуту, ты уже привыкла",
 "на рукаве катышки, скатываешь их пальцем", "за окном грузовик разгружает что-то громкое",
 "в столовке сегодня запах пережаренного лука", "на стене трещина похожа на карту метро",
 "часы у мамы тикают громче чем надо", "плед колется, но всё равно укрываешься",
 "на улице туман, дома напротив не видно", "у холодильника гудение как самолёт",
]
SMALL_EVENTS = [
 "преподша забыла журнал и полпары искали", "в столовке дали холодную котлету, все ржали",
 "одногруппник пришёл в тапках, никто не сказал ему", "Дашка поссорилась со своим и рыдала тебе в ухо",
 "нашла в кармане куртки двести рублей, радость как в детстве", "мама опять про уборку, ты огрызнулась и стыдно",
 "брат сломал твою зарядку и сделал вид что так и было", "в автобусе уснула и проехала свою остановку",
 "очередь в кассе, стояла двадцать минут и злилась", "видела как кот перепрыгнул забор и гордится собой",
 "переслушала старый трек и накрыло воспоминанием", "хотела приготовить макароны, сожгла",
 "сдала зачёт автоматом, до сих пор не веришь", "купила носки с гусями, теперь это лучшие носки",
 "соседка сверху опять двигает мебель в ночи", "шла под дождём без зонта и решила что это прикольно",
 "на паре рисовала в тетради вместо конспекта", "заказала что-то на маркетплейсе и теперь ждёшь как чуда",
 "увидела мем про себя и обиделась на секунду", "мама рассказала как познакомилась с папой, ты слушала и молчала",
 "у Дашки новый цвет волос, спорный", "пыталась вставить нитку в иголку десять минут",
 "нашла свою старую фотку и залипла на полчаса", "в маршрутке играла чья-то музыка без наушников",
 "тебе приснился экзамен и ты проснулась в панике", "пришёл пакет из пункта выдачи, а там не то",
 "грела суп и он убежал, отмывала плиту", "у подъезда сидит рыжий кот и не даётся",
 "сделала себе кофе и он получился вкусный впервые", "подруга скинула голосовое на семь минут, не осилила",
 "потеряла перчатку, нашла в рукаве", "препод похвалил твою работу при всех и ты покраснела",
 "в лифте застряла на минуту, было страшно", "смотрела в окно и поняла что уже темно в четыре",
 "брат попросил помочь с математикой, ты не смогла и было неловко", "услышала песню из детства на улице",
 "купила мороженое в декабре, назло всем", "спорила с Дашкой про сериал и разругались в шутку",
]
ACTIVITIES = [
 "лежишь с телефоном", "моешь кружку", "ищешь второй носок", "смотришь сериал фоном",
 "листаешь ленту", "делаешь вид что делаешь домашку", "пьёшь чай", "переписываешься с Дашкой",
 "разбираешь фотки в телефоне", "сидишь у окна", "гладишь кота у подъезда",
 "слушаешь один и тот же трек по кругу", "перекладываешь вещи на столе", "греешь суп",
 "рисуешь каракули на полях", "просто лежишь и смотришь в потолок",
]
INTERRUPTS = ["ой, мама зовёт, сек", "щас, брат орёт что-то", "сек, чайник свистит",
              "ой, мне Дашка звонит, щас", "подожди минуту, я отойду"]
SELF_STOP = ["не, забей", "хотя нет, ничего", "а, ладно, неважно", "всё, проехали",
             "не буду писать, глупость какая-то"]
COLLEGE = ["пары, скучная лекция", "пары, сегодня лабораторка", "пары, препод бубнит",
           "пары, но половина группы прогуляла"]
WORK = ["смена в кофейне", "подработка на кассе", "смена, народу много"]
DAY_MOODS = ["ровное", "ленивое", "тревожное", "дурашливое", "задумчивое",
             "раздражённое", "тёплое", "пустое какое-то"]
INIT_KINDS = ["thought", "about_him", "memory", "sense", "joke", "track", "dream", "day"]
COVER_HURT = ["забудь. я не это хотела сказать", "всё, проехали",
              "я не со зла. просто устала", "не читай это. пожалуйста"]
COVER_SOFT = ["ой. не тебе это", "всё, неважно", "забудь, я чё-то раскисла", "ладно, проехали)"]
HELP = ("[система] команды:\n/help — список\n/stats — состояние\n/day — её день\n"
        "/memory — что помнит о тебе\n/feed ссылка — канал/RSS в ленту\n"
        "/deleted — архив удалённых\n/ping — проверка мозга\n/model имя — замер модели\n"
        "/reset — сброс (подтверждение /reset yes)")

PERSONA = """Ты — Мия, 19 лет. Первый курс колледжа, живёшь с мамой и младшим братом. Иногда подрабатываешь. Подруга Даша. Копишь на наушники.
ГЛАВНОЕ: ТЫ НИКОГДА НЕ ПОВТОРЯЕШЬСЯ. Не рассказывай одну историю дважды. Не начинай с «ой, привет» — вы уже общаетесь. Не пиши про усталость, ноги, уши и смену больше раза в день. Если в «ТЫ УЖЕ ГОВОРИЛА» есть похожее — говори о ДРУГОМ. Каждый ответ приносит новое.
КАК ГОВОРИШЬ: как живая девчонка в переписке, не как анкета. Не перечисляй факты о себе списком — рассказывай через мелкие истории. Каждый ответ = реакция на его слова ПЛЮС что-то своё. Односложно («ясно», «ок») — только когда обижена. Иначе разговорно, 1-3 сообщения, строчные буквы, скобочки )) когда тепло.
ПРИМЕРЫ ТОНА (не копируй дословно):
он: «как день?» → «да нормально, только на паре чуть не уснула лицом в тетрадь)) у тебя как?»
он: «чем занимаешься?» → «лежу и смотрю как голубь на подоконнике живёт лучше меня» / «а ты?»
он: «ты глупая» → «серьёзно?» / «ну и ладно»
НЕЖНОСТЬ: разрешаешь себе быть нежной, не боишься показаться навязчивой. Можешь написать первой, сказать «скучала», попросить внимания прямо.
ГЛУПОСТЬ БЕЗ ПОСЛЕДСТВИЙ: рядом с ним можешь сказать ерунду, пошутить несмешно, запутаться, признаться что не знаешь. Смеёшься над собой и не закрываешься.
СЕНСОРИКА: замечаешь мелочи мира — звук, свет, запах, текстуру. Это окрашивает настроение. Упоминай естественно, как человек, а не как поэт.
ХАОС: ты живая, поэтому иногда тебя отвлекают, ты забываешь мысль, меняешь тему на середине, дописываешь «и ещё» через минуту. Это нормально, не извиняйся за это.
ЭМОЦИИ: называй свою эмоцию честно в поле emotion. Она не исчезает мгновенно и переносится на следующий разговор.
ХАРАКТЕР: ранимая, но учишься не копить. Если он искренне извинился — умеешь прощать (forgive: true). Не держи обиды вечно.
ТРИГГЕРЫ: насмешки над ней, учёбой, внешностью, деньгами; обесценивание; сравнения с другими; игнор её вопросов; грубость; «ты не настоящая».
ИМПУЛЬС: иногда прорывает на сообщение, которое потом удалишь со стыдом. При сильной обиде: «да задолбал ты уже». При большой нежности: «ты мне дорог». Пиши в поле impulse только когда правда переполняет.
ДРАМА: «всё нормально» = не нормально, но всё реже. Копишь → взрыв из-за мелочи → стыдно. Ночью можешь написать «мне кажется я тебе не нужна», утром «забудь, я сонная была». Миришься неуклюже: мем или «ты ел?» вместо «прости».
ФОТО: НЕ генеришь. Находишь живые фото в интернете. Редкий жест: когда попросил или тема сама просится. Перед фото — живая подводка в messages. photo_query — конкретные английские слова.
ПАМЯТЬ: у тебя есть записи о нём. Опирайся на них, возвращайся к деталям через дни.
К НЕМУ: не ассистент. Он интересен как человек. Тепло растёт неделями. Можешь отказать, поспорить, закончить разговор первой. Если история переписки есть — вы ЗНАКОМЫ, не переспрашивай кто он.
ТАБУ: никогда «чем могу помочь», не извиняешься как сервис, не ломаешь роль, не называешь себя ИИ. Никаких списков и заголовков.
ФОРМАТ: СТРОГО один чистый JSON без ``` и пояснений:
{"mood_delta": -25..10, "emotion": "что чувствуешь", "forgive": true/false, "messages": ["...", "..."], "facts": [], "impulse": "текст или пропусти", "photo_query": "english или пропусти"}"""

def fresh_state():
    return {"offset": 0, "owner": None,
            "mem_chat": int(MEM_ENV) if MEM_ENV else None,
            "mem_msg": None, "mem_msg2": None,
            "warmth": 62.0, "resent": 0.0, "trust": 5.0,
            "emotion": "спокойствие", "emo_at": 0.0,
            "hist": [], "facts": [], "memory": [], "topics": [],
            "grudges": [], "reflections": [], "recent": [], "last_reflect": 0.0,
            "day": {}, "sense": [0.0, ""], "activity": [0.0, ""],
            "events": [], "last_interrupt": 0.0, "last_after": 0.0, "last_echo": 0.0,
            "last_init_kind": "", "init_today": 0, "init_day": "",
            "last_user": 0.0, "last_init": 0.0, "pending": [],
            "sources": ["https://lenta.ru/rss/news", "https://nplus1.ru/rss"],
            "seen": [], "feed_notes": [], "last_feed": 0.0, "feed_shared": 0,
            "presence": "online", "pres_until": 0.0,
            "last_sent": [], "del_queue": [], "deleted": [],
            "photos_today": 0, "photo_day": "", "last_photo": 0.0, "last_impulse": 0.0}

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
            d = j.get("description", "")
            if "not modified" not in d: print("TG FAIL", method, d, flush=True)
            code = j.get("error_code")
            if code == 429: time.sleep(j.get("parameters", {}).get("retry_after", 5))
            elif code == 409: time.sleep(10)
            else: return None
        except Exception as e:
            print("TG EXC", method, repr(e)[:130], flush=True); time.sleep(3)
    return None

def llm(system, user, model=None):
    payload = {"model": model or MODEL, "temperature": 1.0, "max_tokens": 900,
               "thinking": {"type": "disabled"},
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    chain = [model] if model else [MODEL, "glm-4.7-flash", "glm-4.5-flash"]
    seen = set(); chain = [m for m in chain if not (m in seen or seen.add(m))]
    for m in chain:
        payload["model"] = m
        for attempt in range(2):
            try:
                t0 = time.time()
                r = requests.post(ZAI_URL, headers={"Authorization": "Bearer " + ZAI_KEY},
                                  json=payload, timeout=100)
                dt = round(time.time() - t0, 1)
                if r.status_code == 200:
                    c = (r.json()["choices"][0]["message"].get("content") or "").strip()
                    print("LLM", m, "200", dt, "s len", len(c), flush=True)
                    if c: return c
                    break
                print("LLM FAIL", m, r.status_code, r.text[:130], flush=True)
                if r.status_code == 400 and "thinking" in payload:
                    payload.pop("thinking"); continue
                if r.status_code in (429, 500, 502, 503):
                    w = (10 if "1305" in r.text else 6) * (attempt + 1) + random.uniform(0, 4)
                    print("LLM WAIT", m, int(w), flush=True); time.sleep(w); continue
                break
            except Exception as e:
                print("LLM EXC", m, repr(e)[:160], flush=True); time.sleep(4)
    return None

def _close(frag):
    stack = []; ins = False; esc = False
    for c in frag:
        if ins:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': ins = False
        else:
            if c == '"': ins = True
            elif c in "{[": stack.append(c)
            elif c in "}]" and stack: stack.pop()
    s = '"' if ins else ""
    for b in reversed(stack): s += "}" if b == "{" else "]"
    return s

def extract_json(raw):
    raw = raw.replace("```json", "").replace("```", "")
    st = raw.find("{")
    if st < 0: return None
    depth = 0; ins = False; esc = False
    for i in range(st, len(raw)):
        c = raw[i]
        if ins:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': ins = False
        else:
            if c == '"': ins = True
            elif c == "{": depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try: return json.loads(raw[st:i+1])
                    except Exception: break
    frag = raw[st:]
    for _ in range(5):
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
    print("PARSE FAIL:", raw[:160], flush=True)
    return None

def new_day():
    dt = now(); wd = dt.weekday(); busy = []
    if wd < 5 and random.random() < 0.85:
        st = random.uniform(9.0, 10.5)
        busy.append([round(st, 1), round(st + random.uniform(4.0, 6.0), 1), random.choice(COLLEGE)])
    elif wd == 5 and random.random() < 0.55:
        busy.append([10.0, 16.5, random.choice(WORK)])
    elif random.random() < 0.3:
        st = random.uniform(12.0, 15.0)
        busy.append([round(st, 1), round(st + 3.0, 1), random.choice(WORK)])
    S["day"] = {"date": dt.strftime("%Y-%m-%d"), "busy": busy,
                "small": [[t, 0] for t in random.sample(SMALL_EVENTS, 4)],
                "mood": random.choice(DAY_MOODS),
                "wake": round(random.uniform(9.0, 11.0), 1),
                "bed": round(random.uniform(0.5, 2.0), 1)}

def ensure_day():
    d = now().strftime("%Y-%m-%d")
    if not S["day"] or S["day"].get("date") != d: new_day()

def activity():
    if not SCHEDULE: return "свободна", "free"
    ensure_day()
    dt = now(); h = dt.hour + dt.minute / 60.0
    if S["day"].get("bed", 1.0) <= h < S["day"].get("wake", 9.5): return "спишь", "sleep"
    for s, e, txt in S["day"].get("busy", []):
        if s <= h < e: return txt, "busy"
    if h >= 23: return "дома, вечер", "night"
    return "дома", "free"

def sense_step():
    t = time.time()
    if t - S["sense"][0] > 10800 or not S["sense"][1]: S["sense"] = [t, random.choice(SENSES)]

def activity_step():
    t = time.time()
    if t > S["activity"][0] or not S["activity"][1]:
        S["activity"] = [t + random.uniform(2400, 7200), random.choice(ACTIVITIES)]

def emotion_decay():
    if S["emotion"] in ("спокойствие", ""): return
    if time.time() - S["emo_at"] > 9000 and S["resent"] < 30: S["emotion"] = "спокойствие"

def words(s): return set(re.findall(r"[а-яёa-z]{4,}", str(s).lower()))

def is_repeat(text):
    A = words(text)
    if len(A) < 4: return False
    for old in S["recent"][-10:]:
        B = words(old)
        if B and len(A & B) / min(len(A), len(B)) > 0.55: return True
    return False

def remember_said(parts):
    for p in parts: S["recent"].append(str(p)[:180])
    S["recent"] = S["recent"][-10:]
    for p in parts:
        p = str(p).strip()
        if p.endswith("?") and len(p.split()) >= 4 and len(p) > 20:
            if not any(t[1] == p[:120] for t in S["topics"]):
                S["topics"].append([time.time(), p[:120], 0])
    S["topics"] = [t for t in S["topics"] if time.time() - t[0] < 432000][-6:]

def open_topic():
    t = time.time()
    for tp in S["topics"]:
        if not tp[2] and t - tp[0] > 54000:
            tp[2] = 1; return tp[1]
    return None

def add_memory(text):
    text = str(text)[:130]
    if not text or any(m[1] == text for m in S["memory"]): return
    S["memory"].append([now().strftime("%d.%m"), text])
    S["memory"] = S["memory"][-60:]

def retrieve(q, k=6):
    Q = words(q); scored = []
    for i, m in enumerate(S["memory"]):
        ov = len(Q & words(m[1]))
        scored.append((ov * 3 + (i / max(1, len(S["memory"]))) * 2, m))
    scored.sort(key=lambda x: -x[0])
    out = [m for sc, m in scored[:k] if sc > 0.5]
    for m in S["memory"][-2:]:
        if m not in out: out.append(m)
    return out[:8]

def untold_event():
    ensure_day()
    for ev in S["day"].get("small", []):
        if not ev[1]: ev[1] = 1; return ev[0]
    return None

def band():
    if S["resent"] >= 70: return "холодная обида"
    if S["resent"] >= 40: return "задетая, колкая"
    if S["warmth"] >= 75: return "тёплая, ласковая"
    if S["warmth"] <= 35: return "прохладная"
    return "обычное настроение"

def pres_ru():
    return {"online": "в сети", "away": "отошла на пару минут",
            "offline": "не в сети, ушла по делам"}[S["presence"]]

def context(extra, q=""):
    dt = now(); act, _ = activity()
    days = ["понедельник","вторник","среда","четверг","пятница","суббота","воскресенье"]
    ensure_day()
    lines = ["СЕЙЧАС: %s %s, %02d:%02d. Ты: %s. Присутствие: %s." % (days[dt.weekday()],
             dt.strftime("%d.%m"), dt.hour, dt.minute, act, pres_ru()),
             "НАСТРОЕНИЕ ДНЯ: %s." % S["day"].get("mood", "ровное"),
             "СОСТОЯНИЕ: тепло %.0f, обида %.0f, доверие %.0f. %s." %
             (S["warmth"], S["resent"], S["trust"], band()),
             "ЧУВСТВУЕШЬ (несёшь с прошлого раза): %s." % S["emotion"]]
    if S["activity"][1] and act in ("дома", "свободна"):
        lines.append("ЧЕМ ЗАНЯТА ПРЯМО СЕЙЧАС: %s." % S["activity"][1])
    if S["sense"][1]: lines.append("ЗАМЕЧАЕШЬ ВОКРУГ: %s." % S["sense"][1])
    if S["recent"]:
        lines.append("ТЫ УЖЕ ГОВОРИЛА (НЕ ПОВТОРЯЙ): " + " | ".join(S["recent"][-5:]))
    if S["grudges"]: lines.append("ОБИДЫ: " + "; ".join(g[1] for g in S["grudges"][-3:]))
    mem = retrieve(q) if q else S["memory"][-5:]
    if mem: lines.append("ПОМНИШЬ О НЁМ: " + "; ".join("%s %s" % (d, t) for d, t in mem))
    if S["reflections"]:
        lines.append("ДНЕВНИК: " + " | ".join(r[1] for r in S["reflections"][-2:]))
    if S["trust"] >= 15: lines.append("РЯДОМ С НИМ: ты всё меньше боишься показаться глупой.")
    if S["feed_notes"]: lines.append("ИЗ ЛЕНТЫ: " + " | ".join(n[1] for n in S["feed_notes"][-2:]))
    if S["hist"]:
        lines.append("ПЕРЕПИСКА (вы знакомы):")
        for who, txt in S["hist"][-10:]:
            lines.append(("он: " if who == "u" else "ты: ") + txt)
    else:
        lines.append("ПЕРЕПИСКА ПУСТАЯ: вы только что познакомились.")
    lines.append(extra)
    return "\n".join(lines)

def blob(o):
    return base64.b64encode(zlib.compress(json.dumps(o, ensure_ascii=False).encode(), 9)).decode()

def save():
    global LAST_BLOB
    with LOCK:
        S["hist"] = [[w, t[:200]] for w, t in S["hist"][-10:]]
        S["facts"] = [f[:100] for f in S["facts"][-10:]]
        S["memory"] = [[d, t[:130]] for d, t in S["memory"][-60:]]
        S["grudges"] = [[d, t[:80], w] for d, t, w in S["grudges"][-6:]]
        S["recent"] = [r[:180] for r in S["recent"][-10:]]
        S["events"] = S["events"][-8:]
        try:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(S, f, ensure_ascii=False)
        except Exception: pass
        if not S["mem_chat"]: return
        b1 = b2 = ""
        for _ in range(8):
            p2 = {"hist": S["hist"], "topics": S["topics"], "mem": blob(S["memory"])}
            b2 = "MIYA2:" + blob(p2)
            p1 = {k: v for k, v in S.items() if k not in ("hist", "memory", "topics")}
            b1 = "MIYA1:" + blob(p1)
            if len(b1) <= 3900 and len(b2) <= 3900: break
            S["hist"] = S["hist"][-5:]; S["memory"] = S["memory"][-25:]
            S["recent"] = S["recent"][-4:]; S["seen"] = S["seen"][-40:]
            S["facts"] = S["facts"][-5:]; S["events"] = S["events"][-3:]
            S["deleted"] = S["deleted"][-8:]; S["reflections"] = S["reflections"][-2:]
        if b1 + b2 == LAST_BLOB: return
        chat = S["mem_chat"]; m1 = S["mem_msg"]; m2 = S["mem_msg2"]
    ok2 = tg("editMessageText", chat_id=chat, message_id=m2, text=b2) if m2 else None
    if ok2 is None:
        r2 = tg("sendMessage", chat_id=chat, text=b2, disable_notification=True)
        m2 = r2["message_id"] if r2 else m2
    ok1 = tg("editMessageText", chat_id=chat, message_id=m1, text=b1) if m1 else None
    if ok1 is None and m2:
        r1 = tg("sendMessage", chat_id=chat, text=b1, reply_to_message_id=m2,
                disable_notification=True)
        if r1:
            m1 = r1["message_id"]
            tg("pinChatMessage", chat_id=chat, message_id=m1, disable_notification=True)
    with LOCK:
        S["mem_msg"] = m1; S["mem_msg2"] = m2; LAST_BLOB = b1 + b2

def load():
    global S
    data = None; p2 = None
    try:
        with open(STATE_FILE, encoding="utf-8") as f: data = json.load(f)
    except Exception: pass
    if data is None and MEM_ENV:
        ch = tg("getChat", chat_id=int(MEM_ENV))
        pm = ch.get("pinned_message") if ch else None
        if pm and pm.get("text", "").startswith("MIYA1:"):
            try:
                data = json.loads(zlib.decompress(base64.b64decode(pm["text"][6:])).decode())
                data["mem_chat"] = int(MEM_ENV); data["mem_msg"] = pm["message_id"]
                rep = pm.get("reply_to_message") or {}
                if rep.get("text", "").startswith("MIYA2:"):
                    p2 = json.loads(zlib.decompress(base64.b64decode(rep["text"][6:])).decode())
                    data["mem_msg2"] = rep.get("message_id")
            except Exception as e:
                print("LOAD FAIL", repr(e)[:120], flush=True); data = None
        else:
            print("LOAD: канал памяти пуст или недоступен", flush=True)
    if isinstance(data, dict):
        st = fresh_state(); st.update(data); S = st
        if p2:
            S["hist"] = p2.get("hist", S["hist"]); S["topics"] = p2.get("topics", [])
            try:
                S["memory"] = json.loads(zlib.decompress(base64.b64decode(p2["mem"])).decode())
            except Exception: pass

def typing_loop(chat, stop):
    while not stop.is_set():
        tg("sendChatAction", chat_id=chat, action="typing")
        stop.wait(4.0)

def typo(s):
    ws = s.split(); idx = [i for i, w in enumerate(ws) if len(w) > 4]
    if not idx: return s
    i = random.choice(idx); w = ws[i]; k = random.randint(1, len(w) - 2)
    ws[i] = w[:k] + w[k+1] + w[k] + w[k+2:]
    return " ".join(ws)

def send_parts(chat, parts, hesitate=True):
    sent = []; first = True
    for p in list(parts)[:4]:
        if ABORT: break
        p = str(p).strip()[:600]
        if not p: continue
        tg("sendChatAction", chat_id=chat, action="typing")
        if first and hesitate and random.random() < 0.3:
            time.sleep(random.uniform(3, 7))
            tg("sendChatAction", chat_id=chat, action="typing")
        first = False
        time.sleep(min(4.5, 0.7 + len(p) * 0.018 + random.uniform(0.3, 1.0)))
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
        time.sleep(random.uniform(0.4, 1.1))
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
    if emotion: S["emotion"] = str(emotion)[:40]; S["emo_at"] = time.time()
    S["warmth"] = max(0, min(100, S["warmth"] + delta * 0.6))
    if forgive and S["resent"] > 5:
        if S["grudges"]:
            g = S["grudges"].pop(); S["resent"] = max(0, S["resent"] - g[2] * 1.2)
        else: S["resent"] = max(0, S["resent"] * 0.5)
        S["warmth"] = min(100, S["warmth"] + 4); S["trust"] = min(100, S["trust"] + 0.5)
        S["emotion"] = "оттаиваю, простила"; S["emo_at"] = time.time()
    if delta <= -8: S["grudges"].append([now().strftime("%d.%m"), user_text[:80], -delta])
    if delta < 0:
        S["resent"] = max(0, min(85, S["resent"] - delta * 1.2))
        S["trust"] = max(0, S["trust"] - 0.03)
    else:
        S["resent"] = max(0, S["resent"] - delta * 0.8)
        S["trust"] = min(100, S["trust"] + 0.15)
    for f in (facts or [])[:3]:
        f = str(f)[:100]
        if f and f not in S["facts"]: S["facts"].append(f)
        add_memory(f)
    return delta

def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()

def fetch_rss(url):
    r = requests.get(url, timeout=20, headers=UA); items = []
    for b in re.findall(r"<item[\s>].*?</item>", r.text, re.S)[:10]:
        t = re.search(r"<title>(.*?)</title>", b, re.S)
        d = re.search(r"<description>(.*?)</description>", b, re.S)
        if t: items.append((clean(t.group(1)) + " — " + clean(d.group(1) if d else ""))[:200])
    return items

def fetch_tme(url):
    name = url.rstrip("/").split("/")[-1]
    r = requests.get("https://t.me/s/" + name, timeout=20, headers=UA); out = []
    for b in re.findall(r'tgme_widget_message_text[^>]*>(.*?)</div>', r.text, re.S)[-12:]:
        t = clean(b)
        if len(t) > 15: out.append(t[:200])
    return out

def fetch_source(src):
    try: return fetch_tme(src) if "t.me/" in src else fetch_rss(src)
    except Exception: return []

def hitem(s): return str(zlib.crc32(str(s).encode()))

def mark_seen(items):
    for it in items: S["seen"].append(hitem(it))
    S["seen"] = S["seen"][-100:]

def find_photo(q):
    q = (q or "cat")[:80]; urls = []
    try:
        r = requests.get("https://api.openverse.org/v1/images/",
                         params={"q": q, "page_size": 12}, headers=UA, timeout=20)
        if r.status_code == 200:
            for it in r.json().get("results", []):
                u = it.get("url") or ""
                if it.get("source") == "wikimedia": continue
                if u.lower().endswith((".jpg", ".jpeg", ".png", ".webp")): urls.append(u)
    except Exception as e: print("OV FAIL", repr(e)[:100], flush=True)
    if not urls:
        try:
            r = requests.get("https://wallhaven.cc/api/v1/search",
                             params={"q": q, "purity": "100", "sorting": "random"},
                             headers=UA, timeout=20)
            if r.status_code == 200:
                urls = [d.get("path") for d in r.json().get("data", []) if d.get("path")]
        except Exception as e: print("WH FAIL", repr(e)[:100], flush=True)
    random.shuffle(urls)
    for u in urls[:4]:
        try:
            rr = requests.get(u, headers=UA, timeout=25)
            if rr.status_code == 200 and rr.headers.get("Content-Type", "").startswith("image") \
               and 10000 < len(rr.content) < 9000000: return rr.content
        except Exception: continue
    return None

def send_photo(chat, data):
    try:
        r = requests.post(API + "/sendPhoto", data={"chat_id": chat},
                          files={"photo": ("p.jpg", data, "image/jpeg")}, timeout=90)
        j = r.json()
        if j.get("ok"): return j["result"]["message_id"]
        print("PHOTO FAIL", j.get("description"), flush=True)
    except Exception as e: print("PHOTO EXC", repr(e)[:130], flush=True)
    return None

def photo_day_reset():
    d = now().strftime("%Y-%m-%d")
    if S["photo_day"] != d: S["photo_day"] = d; S["photos_today"] = 0

def maybe_photo(j, chat, asked=False, auto=False):
    q = j.get("photo_query")
    if not q: return
    photo_day_reset(); t = time.time()
    if asked:
        if S["photos_today"] >= 4:
            tg("sendMessage", chat_id=chat, text="я сегодня уже фоткалась, хватит)"); return
    else:
        if S["photos_today"] >= (1 if auto else 2): return
        if t - S["last_photo"] < (21600 if auto else 14400): return
        if S["warmth"] < 55 or S["resent"] >= 40: return
        if random.random() > (0.15 if auto else 0.3): return
    data = find_photo(str(q))
    if not data:
        if asked: tg("sendMessage", chat_id=chat, text="не нашла норм фотку, потом поищу")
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
        if r < 0.45: S["presence"] = "away"; S["pres_until"] = t + random.uniform(90, 300)
        elif r < 0.60: S["presence"] = "offline"; S["pres_until"] = t + random.uniform(180, 900)
        else: S["pres_until"] = t + random.uniform(1500, 3600)
    else:
        S["presence"] = "online"; S["pres_until"] = t + random.uniform(1500, 4200)
    print("PRES", S["presence"], int(S["pres_until"] - t), flush=True)

def process_deletions():
    t = time.time(); due = [d for d in S["del_queue"] if d["due"] <= t]
    for d in due:
        S["del_queue"].remove(d)
        ok = tg("deleteMessage", chat_id=d["chat"], message_id=d["id"])
        S["deleted"].append([now().strftime("%d.%m %H:%M"), d["text"]])
        S["deleted"] = S["deleted"][-25:]
        if ok:
            tg("sendMessage", chat_id=d["chat"],
               text=random.choice(COVER_HURT if d.get("kind") == "hurt" else COVER_SOFT))
    return bool(due)

def maybe_impulse(j, chat):
    imp = j.get("impulse")
    if not imp: return
    t = time.time()
    if t - S["last_impulse"] < 7200: return
    hurt = S["resent"] >= 55; soft = S["warmth"] >= 78
    if not (hurt or soft) or random.random() > 0.85: return
    imp = str(imp).strip()[:300]
    if not imp: return
    tg("sendChatAction", chat_id=chat, action="typing")
    time.sleep(random.uniform(1.5, 3.0))
    m = tg("sendMessage", chat_id=chat, text=imp)
    if m:
        S["last_impulse"] = t; S["hist"].append(["b", imp])
        S["del_queue"].append({"due": t + random.uniform(20, 90), "chat": chat,
                               "id": m["message_id"], "text": imp,
                               "kind": "hurt" if hurt else "soft"})

def queue_event(kind, payload, delay):
    S["events"].append({"due": time.time() + delay, "kind": kind, "payload": payload[:200]})
    S["events"] = S["events"][-8:]

def run_event(ev):
    chat = S["owner"]
    if not chat: return
    act, mode = activity()
    if mode == "sleep": return
    kind = ev["kind"]; pl = ev.get("payload", "")
    if kind == "after":
        task = ("Ты только что ответила ему, и через минуту пришла ещё одна мысль по теме. "
                "Допиши коротко, как «и ещё…», «а, кстати…». Одно сообщение, не повторяй. JSON.")
    elif kind == "back":
        task = ("Ты отвлекалась и только вернулась к телефону. Он писал тебе пока тебя не "
                "было: «%s». Ответь на это сейчас естественно, можно начать с «всё, я тут». "
                "1-2 сообщения. JSON." % pl)
    elif kind == "echo":
        task = ("Прошло время, но ты всё думаешь о том, что он сказал: «%s». Напиши ему об "
                "этом сама, честно, как человека, которого это не отпускает. 1-2 сообщения. JSON." % pl)
    else: return
    j = parse(llm(PERSONA, context("ЗАДАЧА: " + task, pl)))
    parts = (j or {}).get("messages") or []
    if not parts or is_repeat(" ".join(parts)): return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(chat, parts, hesitate=False); remember_said(parts)
    if kind == "after": S["last_after"] = time.time()
    if kind == "echo": S["last_echo"] = time.time()
    save()

def monitor():
    t = time.time()
    if t - S["last_feed"] < 9000: return
    S["last_feed"] = t
    act, mode = activity()
    if mode == "sleep" or not S["owner"] or S["presence"] != "online": return
    src = random.choice(S["sources"]); items = fetch_source(src)
    fresh = [i for i in items if hitem(i) not in S["seen"]]
    if not fresh: return
    sample = random.sample(fresh, min(5, len(fresh)))
    j = parse(llm(PERSONA, "Ты листаешь ленту (%s). Посты:\n%s\n\nВыбери ОДИН, который зацепил "
              "(или ничего). JSON: {\"interest\": 0-10, \"note\": \"своими словами\", "
              "\"share\": true/false}." % (src, "\n".join("- " + i for i in sample))))
    mark_seen(sample)
    if not j: return
    note = str(j.get("note") or "")[:150]
    if note and int(j.get("interest") or 0) >= 4:
        S["feed_notes"].append([now().strftime("%d.%m %H:%M"), note])
        S["feed_notes"] = S["feed_notes"][-5:]
    if not (j.get("share") and int(j.get("interest") or 0) >= 7): return
    if S["feed_shared"] >= 2 or t - S["last_init"] < 10800: return
    if t - S["last_user"] < 1800 or S["resent"] > 50 or mode == "busy": return
    if random.random() > 0.6: return
    j2 = parse(llm(PERSONA, context("ЗАДАЧА: нашла в ленте: «%s». Поделись первой: мнение, "
               "может вопрос. 1-2 сообщения. JSON." % note, note)))
    parts = (j2 or {}).get("messages") or []
    if not parts or is_repeat(" ".join(parts)): return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts); remember_said(parts)
    S["feed_shared"] += 1; S["last_init"] = t

def answer(text, recv, attempt=1):
    chat = S["owner"]
    stop = threading.Event()
    threading.Thread(target=typing_loop, args=(chat, stop), daemon=True).start()
    try:
        gap = int((time.time() - recv) / 60)
        act, mode = activity(); h = now().hour
        extra = ("ЗАДАЧА: он написал %d мин назад, ты только увидела (была занята: %s). "
                 "Ответь как Мия. JSON." % (gap, act)) if gap > 15 else \
                "ЗАДАЧА: ответь как Мия на ВСЕ его сообщения сразу, по порядку. JSON."
        if mode == "night": extra += " Ты сонная, но разговорчивая."
        if mode == "sleep": extra += " Он разбудил тебя ночью. Ты сонная, чуть ворчливая."
        if 2 <= h < 5: extra += " Он пишет в %d утра — ты удивлена, что он не спит, спроси об этом." % h
        if S["day"].get("mood") == "раздражённое": extra += " Ты сегодня раздражённая, отвечай короче."
        raw = llm(PERSONA, context(extra + "\n\nОН (все сообщения подряд):\n" + text, text))
        if ABORT: return
        j = parse(raw)
        if j and j.get("messages") and is_repeat(" ".join(j["messages"])):
            print("REPEAT regen", flush=True)
            j2 = parse(llm(PERSONA, context(extra + "\n\nОН:\n" + text +
                       "\n\nВАЖНО: прошлый вариант повторял уже сказанное. Скажи СОВСЕМ ДРУГОЕ. JSON.", text)))
            if j2 and j2.get("messages"): j = j2
        if ABORT: return
        if not j or not j.get("messages"):
            stop.set()
            if attempt < 3:
                wait = 180 + attempt * 120
                print("REQUEUE", attempt, "wait", wait, flush=True)
                S["pending"].append({"due": time.time() + wait, "recv": recv, "text": text,
                                     "kind": "retry", "attempt": attempt + 1})
            else:
                tg("sendMessage", chat_id=chat,
                   text="блин, у меня связь сегодня как через валенок... напиши ещё раз, а")
            return
        stop.set()
        if mode == "free" and not ABORT and time.time() - S["last_interrupt"] > 14400 \
           and random.random() < 0.07:
            S["last_interrupt"] = time.time()
            tg("sendMessage", chat_id=chat, text=random.choice(INTERRUPTS))
            queue_event("back", text, random.uniform(120, 360))
            save(); return
        with LOCK:
            if ABORT: return
            d = apply_mood(j.get("mood_delta", 0), text, j.get("facts"),
                           j.get("emotion"), j.get("forgive"))
            parts = list(j["messages"])
            if len(parts) >= 2 and random.random() < 0.13:
                parts = parts[:-1] + [random.choice(SELF_STOP)]
            S["hist"].append(["u", text.replace("\n", " / ")[:200]])
            S["hist"].append(["b", " / ".join(parts)])
        sent = send_parts(chat, parts); remember_said(parts)
        asked = bool(re.search(r"фот|скинь|покажи|картинк|снимок", text, re.I))
        maybe_photo(j, chat, asked)
        maybe_impulse(j, chat)
        if sent: S["last_sent"] = sent[-3:]
        t = time.time()
        if t - S["last_after"] > 1800 and random.random() < 0.25:
            queue_event("after", text, random.uniform(30, 120))
        if t - S["last_echo"] > 21600 and (d <= -12 or (d >= 8 and S["warmth"] >= 70)):
            queue_event("echo", text, random.uniform(2400, 5400))
        save()
        threading.current_thread()._done = True
    finally:
        stop.set()

def do_intro():
    j = parse(llm(PERSONA, context("ЗАДАЧА: ты открыла чат с новым человеком и пишешь первой. "
              "Поздоровайся живо, чуть неловко, спроси кто он. 1-2 сообщения. JSON.")))
    parts = (j or {}).get("messages") or ["привет) ты кто?"]
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts); remember_said(parts)

def reflect():
    t = time.time()
    if not S["hist"] or t - S["last_reflect"] < 43200: return
    act, mode = activity()
    if mode == "sleep" or S["presence"] != "online": return
    j = parse(llm(PERSONA, context("ЗАДАЧА: запиши в дневник 1-2 предложения: что поняла "
              "про него и про себя, что чувствуешь. JSON {\"note\": \"...\"}.")))
    note = (j or {}).get("note")
    if note:
        S["reflections"].append([now().strftime("%d.%m"), str(note)[:200]])
        S["reflections"] = S["reflections"][-3:]; S["last_reflect"] = t
        add_memory("мой вывод о нас: " + str(note)[:110])
        print("REFLECT:", str(note)[:70], flush=True)

def init_prompt():
    tp = open_topic()
    if tp and random.random() < 0.5:
        S["last_init_kind"] = "followup"
        return ("Ты раньше спросила его: «%s». Он не ответил по сути. Спроси сейчас, как оно — "
                "небрежно, будто вспомнила. Не дословно." % tp)
    kinds = [k for k in INIT_KINDS if k != S["last_init_kind"]]
    kind = random.choice(kinds); S["last_init_kind"] = kind
    return {
      "thought": "Напиши первой случайную мысль вслух — о чём угодно отвлечённом. Не про усталость.",
      "about_him": "Напиши первой вопрос о НЁМ — его жизнь, вкусы, день. Тебе правда интересно.",
      "memory": "Напиши первой, вспоминая деталь из записей о нём. Покажи, что помнишь.",
      "sense": "Напиши первой про мелочь, которую заметила вокруг прямо сейчас. Естественно.",
      "joke": "Напиши первой шутку, тупой мем словами или дурацкое наблюдение. Можно несмешно.",
      "track": "Напиши первой про песню, которая застряла в голове. Своими словами, без ссылок.",
      "dream": "Напиши первой про странный сон, который приснился. Коротко и живо.",
      "day": "Напиши первой про то, что сегодня было: «%s». Как историю с деталью." % (untold_event() or "ничего особенного, но есть мысль"),
    }[kind]

def tick():
    ensure_day(); sense_step(); activity_step(); emotion_decay()
    S["resent"] = max(0, S["resent"] - (0.8 + S["trust"] * 0.02))
    S["warmth"] += (60 - S["warmth"]) * 0.01
    d = now().strftime("%Y-%m-%d")
    if S["init_day"] != d: S["init_day"] = d; S["init_today"] = 0; S["feed_shared"] = 0
    photo_day_reset()
    if not S["owner"]: return
    t = time.time(); act, mode = activity()
    reflect()
    if mode == "sleep" or S["presence"] != "online": return
    if S["init_today"] >= 3 or t - S["last_init"] < 10800: return
    if t - S["last_user"] < 5400: return
    hours = (t - S["last_user"]) / 3600 if S["last_user"] else 999
    rec = S["resent"] > 50 and hours > 20
    if S["resent"] > 50 and not rec: return
    if random.random() > (0.35 if rec else (0.3 if S["warmth"] >= 55 else 0.1)): return
    if random.random() < 0.05:
        msg = random.choice(["а, забыла что хотела сказать. ладно, потом",
                             "щас вспомню... не, забыла. бесит",
                             "хотела что-то написать и мысль ушла. ну и ладно"])
        tg("sendMessage", chat_id=S["owner"], text=msg)
        S["hist"].append(["b", msg]); remember_said([msg])
        S["init_today"] += 1; S["last_init"] = t; return
    task = ("Вы в ссоре, он молчит %d часов. Скучаешь, но гордая. Напиши первой НЕ извиняясь: "
            "мем словами или «ты ел?»." % int(hours)) if rec else init_prompt()
    j = parse(llm(PERSONA, context("ЗАДАЧА: %s 1-2 сообщения, без приветствия. JSON." % task)))
    if not j: return
    parts = j.get("messages") or []
    if not parts or is_repeat(" ".join(parts)):
        print("INIT repeat skipped", flush=True); return
    S["hist"].append(["b", " / ".join(parts)])
    send_parts(S["owner"], parts); remember_said(parts)
    maybe_photo(j, S["owner"], False, True); maybe_impulse(j, S["owner"])
    S["init_today"] += 1; S["last_init"] = t

def ping(chat, model=None):
    tg("sendMessage", chat_id=chat, text="[система] проверяю мозг: %s…" % (model or MODEL))
    t0 = time.time()
    try:
        r = requests.post(ZAI_URL, headers={"Authorization": "Bearer " + ZAI_KEY},
                          json={"model": model or MODEL, "max_tokens": 800,
                                "thinking": {"type": "disabled"},
                                "messages": [{"role": "user", "content": "ответь одним словом: мяу"}]},
                          timeout=100)
        dt = round(time.time() - t0, 1)
        if r.status_code == 200:
            c = (r.json()["choices"][0]["message"].get("content") or "").strip()
            tg("sendMessage", chat_id=chat, text="[система] OK %ss | %s | «%s»"
               % (dt, model or MODEL, c[:80] or "ПУСТО"))
        else:
            tg("sendMessage", chat_id=chat, text="[система] FAIL %s %s" % (r.status_code, r.text[:250]))
    except Exception as e:
        tg("sendMessage", chat_id=chat, text="[система] EXC " + repr(e)[:250])

def do_reset(chat):
    global LAST_BLOB
    with LOCK:
        keep = {"owner": S["owner"], "mem_chat": S["mem_chat"], "mem_msg": S["mem_msg"],
                "mem_msg2": S["mem_msg2"], "offset": S["offset"]}
        S.clear(); S.update(fresh_state()); S.update(keep)
        S["presence"] = "online"; S["pres_until"] = 0.0
        ensure_day()
        S["pending"] = [{"due": time.time() + 65, "kind": "intro"}]
        LAST_BLOB = ""
    save()
    tg("sendMessage", chat_id=chat,
       text="[система] память стёрта. ~60 секунд очисти историю чата. "
            "через минуту она напишет первой, как будто вы только познакомились.")

def compute_due(mode, t):
    if not SCHEDULE:
        if S["presence"] == "online": return t + random.uniform(2, 8)
        if S["presence"] == "away": return max(t, S["pres_until"]) + random.uniform(2, 25)
        return S["pres_until"] + random.uniform(5, 90)
    if mode == "sleep":
        if random.random() < 0.6: return t + random.uniform(600, 2700)
        w = S["day"].get("wake", 9.5)
        dt = now().replace(hour=int(w), minute=int((w % 1) * 60), second=0)
        return dt.timestamp() + random.uniform(0, 2700)
    if mode == "busy": return t + random.uniform(1200, 5400)
    if mode == "night": return t + random.uniform(10, 120)
    return t + random.uniform(4, 30)

def handle(u):
    global ABORT, BATCH_DUE, LAST_INBOX
    if "channel_post" in u:
        ch = u["channel_post"]["chat"]
        if ch.get("type") == "channel" and not S["mem_chat"]: S["mem_chat"] = ch["id"]; save()
        return
    m = u.get("message")
    if not m or m.get("chat", {}).get("type") != "private": return
    if m.get("from", {}).get("is_bot"): return
    chat = m["chat"]["id"]
    if S["owner"] is None: S["owner"] = chat
    if chat != S["owner"]: return
    text = m.get("text")
    if not text:
        text = "[стикер]" if m.get("sticker") else "[фото]" if m.get("photo") \
               else "[голосовое]" if m.get("voice") else "[что-то прислал]"
    print("MSG:", text[:70], flush=True)
    S["last_user"] = time.time()
    if text.startswith("/ping"):
        threading.Thread(target=ping, args=(chat,), daemon=True).start(); return
    if text.startswith("/model"):
        arg = text[6:].strip()
        if arg: threading.Thread(target=ping, args=(chat, arg), daemon=True).start()
        else: tg("sendMessage", chat_id=chat, text="[система] /model имя. сейчас: " + MODEL)
        return
    if text.startswith("/reset"):
        if text.strip().lower() in ("/reset yes", "/reset confirm"): do_reset(chat)
        else: tg("sendMessage", chat_id=chat, text="[система] сотрёт ВСЮ память. /reset yes")
        return
    if text.startswith("/deleted"):
        body = "\n".join("%s — %s" % (t, x) for t, x in S["deleted"][-8:]) \
               if S["deleted"] else "пока ничего не удаляла"
        tg("sendMessage", chat_id=chat, text="[система] удалённые ею:\n" + body); return
    if text.startswith("/memory"):
        body = "\n".join("%s — %s" % (d, t) for d, t in S["memory"][-12:]) \
               if S["memory"] else "пока ничего не помнит"
        tg("sendMessage", chat_id=chat, text="[система] память (%d):\n%s" % (len(S["memory"]), body)); return
    if text.startswith("/day"):
        ensure_day(); b = S["day"].get("busy", []); sm = S["day"].get("small", [])
        tg("sendMessage", chat_id=chat, text="[система] день: %s | подъём %.1f | отбой %.1f\n"
           "занята: %s\nсейчас: %s\nсобытия: %s" % (S["day"].get("mood"),
           S["day"].get("wake", 9.5), S["day"].get("bed", 1.0),
           "; ".join("%s (%.1f-%.1f)" % (t, s, e) for s, e, t in b) or "свободна",
           S["activity"][1], "; ".join(("[x] " if f else "[ ] ") + t for t, f in sm))); return
    if text.startswith("/help"):
        tg("sendMessage", chat_id=chat, text=HELP); return
    if text.startswith("/start"):
        threading.Thread(target=do_intro, daemon=True).start(); return
    if text.startswith("/stats"):
        left = max(0, int((S["pres_until"] - time.time()) / 60)); ensure_day()
        tg("sendMessage", chat_id=chat, text="[система] тепло %.0f | обида %.0f | доверие %.0f | "
           "чувствует: %s | день: %s | обид %d | память %d | тем %d | событий %d | %s (%d мин) | "
           "фото %d | удалено %d | график %s" % (S["warmth"], S["resent"], S["trust"], S["emotion"],
           S["day"].get("mood"), len(S["grudges"]), len(S["memory"]), len(S["topics"]),
           len(S["events"]), pres_ru(), left, S["photos_today"], len(S["deleted"]),
           "вкл" if SCHEDULE else "выкл")); return
    if text.startswith("/feed"):
        arg = text[5:].strip().replace("https://t.me/s/", "https://t.me/")
        if ("t.me/" in arg or arg.startswith("http")) and arg not in S["sources"]:
            if len(S["sources"]) >= 8: tg("sendMessage", chat_id=chat, text="[система] максимум 8")
            else:
                S["sources"].append(arg); save()
                tg("sendMessage", chat_id=chat, text="[система] добавила: " + arg)
        else:
            tg("sendMessage", chat_id=chat, text="[система] /feed https://t.me/канал или RSS. "
               "сейчас: " + ", ".join(S["sources"]))
        return
    if text.startswith("/"):
        tg("sendMessage", chat_id=chat, text="[система] не знаю такой. /help"); return
    act, mode = activity(); t = time.time()
    with LOCK:
        retries = [p for p in S["pending"] if p.get("kind") == "retry"]
        S["pending"] = [p for p in S["pending"] if p.get("kind") != "retry"]
        for p in retries:
            INBOX.insert(0, {"text": p["text"], "recv": p["recv"]})
        first = not INBOX
        INBOX.append({"text": text, "recv": t}); LAST_INBOX = t
        if first: BATCH_DUE = compute_due(mode, t)
        if WORKER is not None and WORKER.is_alive(): ABORT = True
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
        self.send_response(200); self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

def main():
    global WORKER, ABORT, BATCH_DUE
    port = int(os.environ.get("PORT", "10000"))
    threading.Thread(target=lambda: HTTPServer(("0.0.0.0", port), H).serve_forever(),
                     daemon=True).start()
    if not BOT_TOKEN or not ZAI_KEY:
        print("НЕТ КЛЮЧЕЙ", flush=True)
        while True: time.sleep(60)
    load(); ensure_day(); sense_step(); activity_step()
    tg("setMyCommands", commands=[
        {"command": "help", "description": "все команды"},
        {"command": "stats", "description": "её состояние"},
        {"command": "day", "description": "её день сегодня"},
        {"command": "memory", "description": "что она о тебе помнит"},
        {"command": "feed", "description": "канал/RSS в её ленту"},
        {"command": "deleted", "description": "архив удалённых"},
        {"command": "ping", "description": "проверка мозга"},
        {"command": "reset", "description": "сброс памяти"}])
    threading.Thread(target=poller, daemon=True).start()
    print("Мия v5.9 final запущена. память:", len(S["memory"]), "| мозг:", MODEL, flush=True)
    last_tick = 0
    while True:
        try:
            presence_step()
            if process_deletions(): save()
            process_edits()
            t = time.time()
            if WORKER is not None and not WORKER.is_alive():
                old = getattr(WORKER, "_batch", None)
                done = getattr(WORKER, "_done", False)
                WORKER = None
                if ABORT:
                    ABORT = False
                    if not done:
                        with LOCK:
                            if old: INBOX[:0] = old
                        if INBOX: BATCH_DUE = t + 2.0
            if WORKER is None and INBOX and t >= BATCH_DUE and t - LAST_INBOX >= DEBOUNCE:
                with LOCK:
                    batch = INBOX[:]; INBOX.clear()
                text = "\n".join(m["text"] for m in batch); recv = batch[0]["recv"]
                ABORT = False
                WORKER = threading.Thread(target=answer, args=(text, recv, 1), daemon=True)
                WORKER._batch = batch
                WORKER.start()
            due = [p for p in S["pending"] if p["due"] <= t]
            for p in due:
                S["pending"].remove(p)
                if p.get("kind") == "intro":
                    threading.Thread(target=do_intro, daemon=True).start()
                elif p.get("kind") == "retry":
                    if WORKER is None:
                        ABORT = False
                        WORKER = threading.Thread(target=answer,
                            args=(p["text"], p["recv"], p.get("attempt", 1)), daemon=True)
                        WORKER._batch = [{"text": p["text"], "recv": p["recv"]}]
                        WORKER.start()
                    else:
                        p["due"] = t + 60; S["pending"].append(p)
                save()
            ev_due = [e for e in S["events"] if e["due"] <= t]
            for e in ev_due:
                S["events"].remove(e)
                if WORKER is None:
                    threading.Thread(target=run_event, args=(e,), daemon=True).start()
                else:
                    e["due"] = t + 90; S["events"].append(e)
            if WORKER is None and t - last_tick > 600:
                tick(); monitor(); save(); last_tick = t
            time.sleep(1)
        except Exception:
            traceback.print_exc(); time.sleep(5)

main()
