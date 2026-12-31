import asyncio, hashlib, hmac, json, logging, os, time
from datetime import datetime, date, timedelta
from urllib.parse import parse_qsl
from zoneinfo import ZoneInfo
import asyncpg
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.webhook.aiohttp_server import SimpleRequestHandler
from aiogram.types import InlineKeyboardMarkup as KB, InlineKeyboardButton as Btn, WebAppInfo

def required(name):
    v = (os.getenv(name) or "").strip()
    if not v:
        raise SystemExit(f"Missing environment variable {name}. Set it in the project settings and redeploy.")
    return v

_host = os.getenv("WEBSITE_HOSTNAME")
TOKEN = required("BOT_TOKEN")
_admin = (os.getenv("ADMIN_ID") or "").strip()
if not _admin.isdigit():
    raise SystemExit("ADMIN_ID is empty or not a number. Set it to your numeric Telegram id (digits only, e.g. 123456789). Get it from @userinfobot, then redeploy.")
ADMIN = int(_admin)
URL = ((os.getenv("PUBLIC_URL") or os.getenv("STUDIO_URL") or (f"https://{_host}" if _host else "")).strip() or required("PUBLIC_URL")).rstrip("/")
SECRET = hashlib.sha256(TOKEN.encode()).hexdigest()
bot, dp, db = Bot(TOKEN), Dispatcher(), None
BUSY = ("pending", "confirmed", "proposed")
BOT_USERNAME = ""
LANGS = ("uk", "en", "ru")
BIZ_LANG = (os.getenv("LANGUAGE") or "uk").strip().lower()[:2]
BIZ_LANG = BIZ_LANG if BIZ_LANG in LANGS else "uk"

def lang_of(code):
    c = (code or "en").lower()[:2]
    return c if c in LANGS else "en"

TR = {  # Russian source string -> translations
    "Открыть": {"uk": "Відкрити", "en": "Open"},
    "Подтвердить": {"uk": "Підтвердити", "en": "Confirm"},
    "Отклонить": {"uk": "Відхилити", "en": "Reject"},
    "Принять": {"uk": "Прийняти", "en": "Accept"},
    "Отказаться": {"uk": "Відмовитись", "en": "Decline"},
    "Действие недоступно": {"uk": "Дія недоступна", "en": "Action not available"},
    "Выберите услугу": {"uk": "Оберіть послугу", "en": "Choose a service"},
    "Это время уже занято": {"uk": "Цей час уже зайнятий", "en": "This time is already taken"},
    "Это время уже прошло": {"uk": "Цей час уже минув", "en": "This time has already passed"},
    "Откройте приложение через бота": {"uk": "Відкрийте застосунок через бота", "en": "Open the app through the bot"},
    "Клиент": {"uk": "Клієнт", "en": "Client"},
    "Новая заявка": {"uk": "Нова заявка", "en": "New request"},
    "Укажите название, цену от 0 и длительность больше 0": {"uk": "Вкажіть назву, ціну від 0 і тривалість більше 0", "en": "Enter a name, a price from 0 and a duration above 0"},
    "Шаг не меньше 5 минут": {"uk": "Крок не менше 5 хвилин", "en": "Step must be at least 5 minutes"},
    "Проверьте часы работы": {"uk": "Перевірте години роботи", "en": "Check the working hours"},
    "Конец блокировки должен быть позже начала": {"uk": "Кінець блокування має бути пізніше за початок", "en": "The block must end after it starts"},
    "Вы владелец бота. Откройте приложение, добавьте услуги и часы работы.": {"uk": "Ви власник бота. Відкрийте застосунок, додайте послуги та години роботи.", "en": "You are the bot owner. Open the app and add your services and working hours."},
    "Готово": {"uk": "Готово", "en": "Done"},
    "Проверьте введённые данные": {"uk": "Перевірте введені дані", "en": "Check the entered data"},
}

def tr(text, lang):
    return TR.get(text, {}).get(lang, text)

def req_lang(req):
    try: return lang_of(json.loads(dict(parse_qsl(req.headers.get("X-Init-Data", ""))).get("user", "{}")).get("language_code"))
    except Exception: return "en"

TEXTS = {
    "ru": ("Мой бизнес", "Онлайн-запись", ["Здравствуйте! Запишитесь онлайн.", "Заявка отправлена", "Запись подтверждена", "Запись отклонена", "Предлагаем другое время", "Запись отменена", "Напоминаем о визите", "Ваша запись перенесена на новое время", "Новое время не принято, запись осталась на прежнем", "Заявка не подтверждена вовремя и закрыта"]),
    "uk": ("Мій бізнес", "Онлайн-запис", ["Вітаємо! Запишіться онлайн.", "Заявку надіслано", "Запис підтверджено", "Запис відхилено", "Пропонуємо інший час", "Запис скасовано", "Нагадуємо про візит", "Ваш запис перенесено на новий час", "Новий час не прийнято, запис залишився на попередньому", "Заявку не підтверджено вчасно, її закрито"]),
    "en": ("My business", "Online booking", ["Hello! Book online.", "Request sent", "Booking confirmed", "Booking declined", "We suggest another time", "Booking cancelled", "Reminder about your visit", "Your booking was moved to a new time", "The new time was declined, the booking stays as before", "The request was not confirmed in time and is closed"]),
}
_n, _d, _t = TEXTS[BIZ_LANG]
DEFAULT = {"name": _n, "description": _d, "logo": "", "accent": "#2f6f5e", "currency": "₴",
  "tz": "Europe/Kyiv", "step": 30, "remind_hours": 24, "remind_on": True,
  "hours": {str(d): ([["10:00", "14:00"], ["15:00", "19:00"]] if d < 5 else []) for d in range(7)},
  "texts": dict(zip(["welcome", "pending", "confirmed", "rejected", "proposed", "cancelled", "reminder", "moved", "declined", "expired"], _t))}

async def cfg(con=None):
    c = json.loads(await (con or db).fetchval("select data from settings"))
    c["texts"] = {**DEFAULT["texts"], **c["texts"]}
    return c

def kb(*rows):
    return KB(inline_keyboard=[[Btn(text=t, callback_data=d) for t, d in r] for r in rows])

def app_kb(lang=None):
    return KB(inline_keyboard=[[Btn(text=tr("Открыть", lang or BIZ_LANG), web_app=WebAppInfo(url=URL))]])

async def send(chat, text, markup=None):
    if chat:
        try: await bot.send_message(chat, text, reply_markup=markup or app_kb())
        except Exception: logging.exception("send failed")

async def notify(b, event, to_admin=False):
    c = await cfg()
    text = f"{c['texts'].get(event, event)}\n{b['starts'].astimezone(ZoneInfo(c['tz'])):%d.%m %H:%M}\n{b['title']}, {b['price']} {c['currency']}"
    i = b["id"]
    if to_admin:
        m = kb([(tr("Подтвердить", BIZ_LANG), f"confirm:{i}"), (tr("Отклонить", BIZ_LANG), f"reject:{i}")]) if b["status"] == "pending" else None
        await send(ADMIN, f"{b['name']}: {text}", m or app_kb())  # другое время — в приложении
    else:
        m = kb([(tr("Принять", BIZ_LANG), f"accept:{i}"), (tr("Отказаться", BIZ_LANG), f"decline:{i}")]) if b["status"] == "proposed" else None
        await send(b["client_id"], text, m)

async def slots(con, day, minutes, skip=0):
    c = await cfg(con); tz = ZoneInfo(c["tz"]); out = []
    for a, z in c["hours"].get(str(day.weekday()), []):
        t, end = (datetime.combine(day, datetime.strptime(x, "%H:%M").time(), tz) for x in (a, z))
        while t + timedelta(minutes=minutes) <= end:
            e = t + timedelta(minutes=minutes)
            busy = await con.fetchval("""select exists(select 1 from bookings where id<>$3 and status=any($4) and starts<$2 and ends>$1
              union all select 1 from bookings where id<>$3 and status='proposed' and prev_starts<$2 and prev_starts+(ends-starts)>$1
              union all select 1 from blocks where starts<$2 and ends>$1)""", t, e, skip, BUSY)
            if t > datetime.now(tz) and not busy: out.append(t.isoformat())
            t += timedelta(minutes=int(c["step"]))
    return out

def need(ok, msg="Действие недоступно"):
    if not ok: raise web.HTTPBadRequest(text=msg)

async def pick(con, ids):
    rows = await con.fetch("select * from services where active and id=any($1)", [int(i) for i in ids])
    need(rows, "Выберите услугу")
    return ", ".join(r["title"] for r in rows), sum(r["price"] for r in rows), sum(r["minutes"] for r in rows)

async def free(con, start, minutes, skip=0):
    day = start.astimezone(ZoneInfo((await cfg(con))["tz"])).date()
    need(start in map(datetime.fromisoformat, await slots(con, day, minutes, skip)), "Это время уже занято")

async def no_instant_reminder(con, i):
    h = float((await cfg(con))["remind_hours"])
    await con.execute("update bookings set reminded = starts < now()+$2 where id=$1", i, timedelta(hours=h))

async def act(uid, i, action, start=None):
    admin = uid == ADMIN
    async with db.acquire() as con, con.transaction():
        await con.execute("select pg_advisory_xact_lock(1)")
        b = await con.fetchrow("select * from bookings where id=$1 for update", i)
        need(b and (admin or b["client_id"] == uid) and b["status"] in BUSY)
        if action in ("move", "propose"):
            need(action == "move" or (admin and b["client_id"]))
            s = datetime.fromisoformat(start); length = b["ends"] - b["starts"]
            await free(con, s, int(length.total_seconds() // 60), i)
            status = "proposed" if action == "propose" else "confirmed" if admin else "pending"
            if action == "propose":
                await con.execute("update bookings set prev_starts=case when status='proposed' then prev_starts else starts end, prev_status=case when status='proposed' then prev_status else status end where id=$1", i)
            b = await con.fetchrow("update bookings set starts=$2,ends=$3,status=$4,reminded=false where id=$1 returning *", i, s, s + length, status)
        else:
            rules = {"cancel": (True, BUSY, "cancelled"), "confirm": (admin, ("pending",), "confirmed"),
              "reject": (admin, ("pending",), "rejected"), "accept": (b["client_id"] == uid, ("proposed",), "confirmed"),
              "decline": (b["client_id"] == uid, ("proposed",), "cancelled")}
            need(action in rules)
            ok, was, status = rules[action]
            need(ok and b["status"] in was)
            now = datetime.now(b["starts"].tzinfo)
            need(action not in ("confirm", "accept") or b["starts"] > now, "Это время уже прошло")
            if action == "decline" and b["prev_starts"] and b["prev_starts"] > now:
                b = await con.fetchrow("update bookings set starts=prev_starts, ends=prev_starts+(ends-starts), status=prev_status where id=$1 returning *", i)
            else:
                b = await con.fetchrow("update bookings set status=$2 where id=$1 returning *", i, status)
        if b["status"] == "confirmed":
            await no_instant_reminder(con, i)
    restored = action == "decline" and b["status"] != "cancelled"
    if restored: await notify(b, "declined")
    await notify(b, "moved" if action == "move" else "declined" if restored else b["status"], to_admin=not admin)

def user(req):
    d = dict(parse_qsl(req.headers.get("X-Init-Data", "")))
    sign = d.pop("hash", "")
    key = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    check = "\n".join(f"{k}={v}" for k, v in sorted(d.items()))
    good = hmac.compare_digest(hmac.new(key, check.encode(), hashlib.sha256).hexdigest(), sign)
    if not good or time.time() - int(d.get("auth_date", 0)) > 86400: raise web.HTTPUnauthorized(text="Откройте приложение через бота")
    return json.loads(d["user"])

def reply(x):
    return web.json_response(x, dumps=lambda o: json.dumps(o, default=lambda v: v.isoformat() if isinstance(v, datetime) else float(v)))

async def api(req):
    u = user(req); uid = u["id"]; admin = uid == ADMIN; op = req.match_info["op"]
    p = await req.json()
    if op == "init":
        q = "select * from bookings where client_id=$1 and status=any($2) and ends>now() order by starts"
        return reply({"cfg": await cfg(), "admin": admin, "services": [dict(r) for r in await db.fetch("select * from services where active order by id")],
                      "mine": [dict(r) for r in await db.fetch(q, uid, BUSY)]})
    if op == "slots":
        async with db.acquire() as con:
            if p.get("id"):
                b = await con.fetchrow("select * from bookings where id=$1", p["id"]); need(b and (admin or b["client_id"] == uid))
                m = int((b["ends"] - b["starts"]).total_seconds() // 60)
            else: m = (await pick(con, p["ids"]))[2]
            return reply(await slots(con, date.fromisoformat(p["day"]), m, p.get("id") or 0))
    if op == "book":
        name = (p.get("name") or "").strip()[:80] if admin else ""
        async with db.acquire() as con, con.transaction():
            await con.execute("select pg_advisory_xact_lock(1)")
            title, price, m = await pick(con, p["ids"]); s = datetime.fromisoformat(p["start"])
            await free(con, s, m)
            b = await con.fetchrow("insert into bookings(client_id,name,username,title,price,starts,ends,status) values($1,$2,$3,$4,$5,$6,$7,$8) returning *",
                None if name else uid, name or u.get("first_name", tr("Клиент", BIZ_LANG)), None if name else u.get("username"), title, price, s, s + timedelta(minutes=m), "confirmed" if name else "pending")
            if name: await no_instant_reminder(con, b["id"])
        if not name:
            await notify(b, "pending"); await notify(b, tr("Новая заявка", BIZ_LANG), True)
        return reply({})
    if op == "act":
        await act(uid, int(p["id"]), p["action"], p.get("start")); return reply({})
    if op == "remind":
        await db.execute("update bookings set remind = not remind where id=$1 and ($2 or client_id=$3)", int(p["id"]), admin, uid)
        return reply({})
    need(admin)
    if op == "admin":
        return reply({k: [dict(r) for r in await db.fetch(q)] for k, q in {
          "bookings": "select * from bookings order by starts",
          "clients": "select coalesce(client_id::text,name) k, max(name) name, max(username) username, count(*) filter(where status='confirmed' and ends<now()) visits from bookings group by 1 order by visits desc",
          "blocks": "select * from blocks where ends>now() order by starts"}.items()})
    if op == "service":
        args = (p["title"].strip()[:80], p["price"], int(p["minutes"]))
        need(p.get("delete") or (args[0] and float(args[1]) >= 0 and args[2] > 0), "Укажите название, цену от 0 и длительность больше 0")
        if p.get("delete"): await db.execute("update services set active=false where id=$1", p["id"])
        elif p.get("id"): await db.execute("update services set title=$1,price=$2,minutes=$3 where id=$4", *args, p["id"])
        else: await db.execute("insert into services(title,price,minutes) values($1,$2,$3)", *args)
    elif op == "settings":
        c = {**await cfg(), **p}
        ZoneInfo(c["tz"]); need(int(c["step"]) >= 5, "Шаг не меньше 5 минут")
        for ranges in c["hours"].values():
            for a, z in ranges: need(datetime.strptime(a, "%H:%M") < datetime.strptime(z, "%H:%M"), "Проверьте часы работы")
        await db.execute("update settings set data=$1", json.dumps(c))
    elif op == "block":
        if p.get("id"): await db.execute("delete from blocks where id=$1", p["id"])
        else:
            tz = ZoneInfo((await cfg())["tz"])
            a, z = (datetime.fromisoformat(p[k]).replace(tzinfo=tz) for k in ("from", "to"))
            need(z > a, "Конец блокировки должен быть позже начала")
            await db.execute("insert into blocks(starts,ends) values($1,$2)", a, z)
    return reply({})

@web.middleware
async def errors(req, handler):
    try: return await handler(req)
    except web.HTTPException as e:
        if e.text and e.status >= 400: raise type(e)(text=tr(e.text, req_lang(req)))
        raise
    except (KeyError, ValueError, TypeError, asyncpg.DataError, asyncpg.IntegrityConstraintViolationError): return web.Response(status=400, text=tr("Проверьте введённые данные", req_lang(req)))

@dp.message(CommandStart())
async def start(m):
    lang = lang_of(m.from_user.language_code)
    if m.from_user.id == ADMIN and m.chat.type == "private":
        await m.answer(tr("Вы владелец бота. Откройте приложение, добавьте услуги и часы работы.", lang), reply_markup=app_kb(lang))
        return
    await m.answer((await cfg())["texts"]["welcome"], reply_markup=app_kb(lang))

@dp.callback_query(F.data.contains(":"))
async def button(q):
    action, i = q.data.split(":")
    try:
        await act(q.from_user.id, int(i), action); await q.answer(tr("Готово", lang_of(q.from_user.language_code)))
        await q.message.edit_reply_markup(reply_markup=None)
    except web.HTTPException as e: await q.answer(tr(e.text, lang_of(q.from_user.language_code)), show_alert=True)

async def reminders():
    while True:
        try:
            for b in await db.fetch("update bookings set status='expired' where status='pending' and starts<now() returning *"):
                await notify(b, "expired")
            for r in await db.fetch("select id, client_id from bookings where status='proposed' and starts<now()"):
                await act(r["client_id"], r["id"], "decline")
            c = await cfg(); h = float(c["remind_hours"])
            for b in [] if not c.get("remind_on", True) else await db.fetch("update bookings set reminded=true where status='confirmed' and remind and not reminded and starts>now() and starts<now()+$1 returning *", timedelta(hours=h)):
                await notify(b, "reminder")
        except Exception: logging.exception("reminders")
        await asyncio.sleep(60)

async def main():
    global db, BOT_USERNAME
    logging.basicConfig(level=logging.INFO)
    required("DATABASE_URL")
    app = web.Application(middlewares=[errors])
    app.router.add_post("/api/{op}", api)
    app.router.add_get("/", lambda r: web.FileResponse("index.html"))
    app.router.add_get("/health", lambda r: web.Response(text="ok"))
    app.router.add_get("/bot", lambda r: web.json_response({"username": BOT_USERNAME}))
    SimpleRequestHandler(dp, bot, secret_token=SECRET).register(app, path="/tg")
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080))).start()  # port first: health checks pass early
    try: BOT_USERNAME = (await bot.get_me()).username or ""
    except Exception: logging.exception("get_me failed")
    logging.info("Listening on port %s, public URL %s", os.getenv("PORT", 8080), URL)
    db = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=3)
    await db.execute(open("schema.sql").read())
    await db.execute("insert into settings(data) values($1) on conflict do nothing", json.dumps(DEFAULT))
    task = asyncio.create_task(reminders())
    try:
        await bot.set_webhook(f"{URL}/tg", secret_token=SECRET)
        logging.info("Webhook set: %s/tg", URL)
    except Exception:
        logging.exception("set_webhook failed: check BOT_TOKEN and that the public URL is reachable over HTTPS")
    await asyncio.Event().wait()

asyncio.run(main())
