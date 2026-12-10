"""
Sanoq boti.

Sizning botingizga buyruq berasiz:  @kimdir_bot 5 100
U esa SIZNING akkauntingizdan @kimdir_bot ga 5, 6, 7 ... 100 ni
har birini alohida xabar qilib yuboradi. Tezlikni botdagi tugmalar bilan boshqarasiz.

Nega akkauntdan? Telegram qoidasiga ko'ra bot boshqa botga yoza olmaydi,
shuning uchun xabarlarni sizning akkauntingiz (Telethon sessiyasi) yuboradi,
botingiz esa faqat boshqaruv pulti vazifasini bajaradi.
"""

import asyncio
import json
import os
import re

from dotenv import load_dotenv
from telethon import Button, TelegramClient, events, functions, types
from telethon.errors import (
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)

load_dotenv()

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])               # faqat shu odam botni boshqara oladi
DEFAULT_DELAY = float(os.getenv("DELAY", "1.5"))      # boshlang'ich tezlik (soniya)
MAX_COUNT = int(os.getenv("MAX_COUNT", "10000"))      # bir martada eng ko'p xabar

UPDATED_MARKER = ".updated"      # /update dan keyin qayta yonganda xabar berish uchun
SETTINGS_FILE = "settings.json"  # tanlangan tezlik shu yerda saqlanadi

SPEEDS = [0.5, 1, 1.5, 2, 3, 5, 10]   # tezlik tugmalari (soniya)
MIN_DELAY, MAX_DELAY = 0.3, 600

USERNAME_RE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{3,31})$")

# Pastki menyu tugmalari
BTN_NEW = "▶️ Yangi sanoq"
BTN_SPEED = "⚡ Tezlik"
BTN_STATUS = "📊 Holat"
BTN_STOP = "⏹ To'xtatish"
BTN_PAUSE = "⏸ Pauza"
BTN_RESUME = "▶️ Davom etish"
MAIN_KB = [
    [Button.text(BTN_NEW, resize=True)],
    [Button.text(BTN_PAUSE, resize=True), Button.text(BTN_RESUME, resize=True)],
    [Button.text(BTN_SPEED, resize=True), Button.text(BTN_STATUS, resize=True),
     Button.text(BTN_STOP, resize=True)],
]

# Telegram'dagi "Menyu" tugmasida chiqadigan buyruqlar
COMMANDS = [
    ("start", "Yordam va tugmalar"),
    ("new", "Yangi sanoq boshlash"),
    ("speed", "Tezlikni o'zgartirish"),
    ("status", "Hozirgi holat"),
    ("pause", "Pauza (vaqtincha to'xtatish)"),
    ("resume", "Pauzadan davom etish"),
    ("stop", "Yuborishni to'xtatish"),
    ("login", "Akkauntga kirish"),
    ("logout", "Akkauntdan chiqish"),
    ("cancel", "Joriy amalni bekor qilish"),
    ("update", "Yangi kodni yuklab, qayta ishga tushish"),
]


def btn_key(text: str) -> str:
    # Tugmani faqat harflari bo'yicha taniymiz: Telegram emoji yoki apostrofni o'zgartirsa ham ishlaydi.
    return re.sub(r"[^a-z]", "", text.lower())


def fmt(d: float) -> str:
    return f"{d:g} s"


def load_delay() -> float:
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            return float(json.load(f)["delay"])
    except Exception:
        return DEFAULT_DELAY


def save_delay(d: float):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump({"delay": d}, f)


class State:
    task: asyncio.Task | None = None
    target: str | None = None
    sent: int = 0
    total: int = 0
    current: int | None = None
    delay: float = DEFAULT_DELAY
    paused: bool = False
    resume: asyncio.Event | None = None      # o'rnatilgan = ishlayapti, tozalangan = pauza
    last: tuple | None = None                # to'xtatilgan sanoq: (target, keyingi_son, oxirgi_son)
    # Yangi sanoq suhbati: None | "target" | "from" | "to"
    flow: str | None = None
    flow_target: str | None = None
    flow_from: int | None = None
    # Akkauntga kirish: None | "phone" | "code" | "password"
    login_step: str | None = None
    phone: str | None = None
    code_hash: str | None = None


state = State()


def help_text() -> str:
    return (
        "👋 Salom! Men sanoq botiman.\n\n"
        "<b>Tugmalar bilan:</b> pastdagi <b>▶️ Yangi sanoq</b> ni bosing.\n\n"
        "<b>Tez yozish:</b>\n"
        "• <code>@kimdir_bot 100</code> — 1 dan 100 gacha\n"
        "• <code>@kimdir_bot 5 100</code> — 5 dan 100 gacha\n"
        "• <code>@kimdir_bot 100 1</code> — 100 dan 1 gacha (teskari)\n\n"
        "<b>Pauza:</b> ⏸ Pauza — kutib turadi, ▶️ Davom etish — kelgan joyidan davom etadi.\n"
        "⏹ To'xtatgandan keyin ham qolganini davom ettirsa bo'ladi.\n\n"
        "<b>Tezlik:</b> ⚡ Tezlik tugmasi yoki <code>/speed 2.5</code>\n"
        "Yuborish ketayotganda ham o'zgartirsa bo'ladi.\n\n"
        f"Hozirgi tezlik: har xabar orasida <b>{fmt(state.delay)}</b>\n\n"
        "Boshqa buyruqlar: /status /stop /login /logout /cancel /update"
    )


def speed_buttons():
    row, rows = [], []
    for s in SPEEDS:
        mark = "✅ " if abs(s - state.delay) < 1e-9 else ""
        row.append(Button.inline(f"{mark}{fmt(s)}", f"speed:{s:g}".encode()))
        if len(row) == 4:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([Button.inline("🐇 Tezroq", b"faster"), Button.inline("🐢 Sekinroq", b"slower")])
    return rows


def speed_text() -> str:
    return (
        f"⚡ Hozirgi tezlik: har xabar orasida <b>{fmt(state.delay)}</b>\n\n"
        "Tanlang yoki o'zingiz yozing: <code>/speed 2.5</code>\n"
        "⚠️ 1 soniyadan tez yuborsangiz, Telegram vaqtincha cheklashi mumkin."
    )


def job_buttons():
    toggle = (Button.inline("▶️ Davom etish", b"resume") if state.paused
              else Button.inline("⏸ Pauza", b"pause"))
    return [[toggle], [Button.inline("⏹ To'xtatish", b"stop"), Button.inline("⚡ Tezlik", b"speedmenu")]]


def is_busy() -> bool:
    return state.task is not None and not state.task.done()


def status_text() -> str:
    if is_busy():
        return (
            ("⏸ PAUZADA\n" if state.paused else "")
            + f"📊 @{state.target}: {state.sent}/{state.total} yuborildi"
            f" (oxirgisi: {state.current})\n⚡ Tezlik: {fmt(state.delay)}"
        )
    return f"💤 Bo'shman. Tezlik: {fmt(state.delay)}"


async def run_job(user: TelegramClient, bot: TelegramClient, chat_id: int, target: str, a: int, b: int):
    try:
        entity = await user.get_entity(target)
    except Exception as e:
        await bot.send_message(chat_id, f"❌ @{target} topilmadi: {e}")
        return

    step = 1 if b >= a else -1
    numbers = range(a, b + step, step)
    state.target, state.sent, state.total, state.current = target, 0, len(numbers), None
    state.paused, state.last = False, None
    state.resume.set()
    await bot.send_message(
        chat_id,
        f"▶️ @{target} ga <b>{a}</b> dan <b>{b}</b> gacha yuboryapman ({len(numbers)} ta).\n"
        f"⚡ Tezlik: {fmt(state.delay)}",
        parse_mode="html",
        buttons=job_buttons(),
    )

    try:
        for idx, num in enumerate(numbers, 1):
            await state.resume.wait()  # pauzada bo'lsa shu yerda kutadi
            while True:
                try:
                    await user.send_message(entity, str(num))
                    break
                except FloodWaitError as e:
                    await bot.send_message(
                        chat_id, f"⏳ Telegram {e.seconds} soniya kutishni so'radi. Kutyapman..."
                    )
                    await asyncio.sleep(e.seconds + 1)
            state.sent, state.current = idx, num
            if idx % 100 == 0 and idx != len(numbers):
                await bot.send_message(chat_id, f"📊 {idx}/{len(numbers)} yuborildi (oxirgisi: {num})")
            if idx != len(numbers):
                await asyncio.sleep(state.delay)  # har safar qayta o'qiladi — tezlik darhol o'zgaradi
        await bot.send_message(chat_id, f"✅ Tayyor! @{target} ga {a} dan {b} gacha yuborildi.")
    except asyncio.CancelledError:
        next_num = a if state.current is None else state.current + step
        if state.sent < len(numbers):
            state.last = (target, next_num, b)
            await bot.send_message(
                chat_id,
                f"⏹ To'xtatildi. {state.sent}/{len(numbers)} yuborilgan edi (oxirgisi: {state.current}).\n"
                f"Qolganini ({next_num} dan {b} gacha) keyin davom ettirishingiz mumkin.",
                buttons=[[Button.inline(f"▶️ {next_num} dan davom ettirish", b"continue")]],
            )
        raise
    except Exception as e:
        await bot.send_message(chat_id, f"❌ Xatolik ({state.sent}/{len(numbers)} da): {e}")
    finally:
        state.target = None
        state.paused = False
        state.resume.set()


def single_instance_lock():
    try:
        import fcntl  # Linux/Android (Termux); Windows'da yo'q
    except ImportError:
        return None
    f = open(".bot.lock", "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Bot allaqachon ishlayapti — ikkinchi nusxa ishga tushirilmadi.")
        raise SystemExit(0)
    return f


async def main():
    state.delay = load_delay()
    state.resume = asyncio.Event()
    state.resume.set()

    user = TelegramClient("user_session", API_ID, API_HASH)
    bot = TelegramClient("bot_session", API_ID, API_HASH)

    # Akkauntga kirish bot chatining o'zidan (/login) qilinadi.
    await user.connect()
    await bot.start(bot_token=BOT_TOKEN)

    async def try_delete(event):
        # Kod va parol chatda qolib ketmasin.
        try:
            await event.delete()
        except Exception:
            pass

    def reset_flow():
        state.flow = state.flow_target = state.flow_from = None

    async def start_job(event, target: str, a: int, b: int):
        reset_flow()
        if not await user.is_user_authorized():
            await event.respond("🔐 Avval akkauntga kiring: /login")
            return
        if is_busy():
            await event.respond(f"⚠️ Hozir @{state.target} ga yuboryapman. Avval ⏹ To'xtatish ni bosing.")
            return
        if abs(b - a) + 1 > MAX_COUNT:
            await event.respond(f"⚠️ Bir martada eng ko'pi {MAX_COUNT} ta xabar yuborish mumkin.")
            return
        state.task = asyncio.create_task(run_job(user, bot, event.chat_id, target, a, b))

    async def set_delay(d: float) -> bool:
        if not MIN_DELAY <= d <= MAX_DELAY:
            return False
        state.delay = round(d, 2)
        save_delay(state.delay)
        return True

    async def do_stop(event):
        reset_flow()
        if is_busy():
            state.task.cancel()
        else:
            await event.respond("Hozir hech narsa yuborilmayapti.", buttons=MAIN_KB)

    async def do_pause(event):
        if not is_busy():
            await event.respond("Hozir hech narsa yuborilmayapti.")
            return
        if state.paused:
            await event.respond("⏸ Allaqachon pauzada.", buttons=job_buttons())
            return
        state.paused = True
        state.resume.clear()
        await event.respond(
            f"⏸ Pauza. {state.sent}/{state.total} yuborildi (oxirgisi: {state.current}).\n"
            "Davom ettirish uchun ▶️ Davom etish ni bosing.",
            buttons=job_buttons(),
        )

    async def do_resume(event):
        if is_busy():
            if not state.paused:
                await event.respond("▶️ Allaqachon ishlayapti.", buttons=job_buttons())
                return
            state.paused = False
            state.resume.set()
            await event.respond(
                f"▶️ Davom etyapman: {state.sent}/{state.total} dan keyin.", buttons=job_buttons()
            )
            return
        if state.last:
            target, a, b = state.last
            await start_job(event, target, a, b)
            return
        await event.respond("Davom ettiradigan narsa yo'q. ▶️ Yangi sanoq ni bosing.", buttons=MAIN_KB)

    async def ask_target(event):
        state.flow = "target"
        await event.respond(
            "🎯 Qaysi botga yozay? Username yuboring, masalan: <code>@kimdir_bot</code>\n"
            "Bekor qilish: /cancel",
            parse_mode="html",
        )

    async def ask_from(event, target: str):
        state.flow, state.flow_target = "from", target
        await event.respond(
            f"👍 @{target}\n\n🔢 Nechadan boshlay? Sonni yozing yoki tugmani bosing.",
            buttons=[[Button.inline("1 dan", b"from:1"), Button.inline("0 dan", b"from:0")]],
        )

    async def ask_to(event, a: int):
        state.flow, state.flow_from = "to", a
        await event.respond(f"✅ {a} dan.\n\n🏁 Nechigacha yozay? Sonni yozing.")

    owner_only = dict(from_users=OWNER_ID, func=lambda e: e.is_private)

    def owner_cb(e):
        return e.sender_id == OWNER_ID

    # ---------- Buyruqlar ----------

    @bot.on(events.NewMessage(pattern=r"^/(start|help)$", **owner_only))
    async def on_help(event):
        await event.respond(help_text(), parse_mode="html", buttons=MAIN_KB)

    @bot.on(events.NewMessage(pattern=r"^/new$", **owner_only))
    async def on_new(event):
        await ask_target(event)

    @bot.on(events.NewMessage(pattern=r"^/stop$", **owner_only))
    async def on_stop(event):
        await do_stop(event)

    @bot.on(events.NewMessage(pattern=r"^/pause$", **owner_only))
    async def on_pause(event):
        await do_pause(event)

    @bot.on(events.NewMessage(pattern=r"^/resume$", **owner_only))
    async def on_resume(event):
        await do_resume(event)

    @bot.on(events.NewMessage(pattern=r"^/status$", **owner_only))
    async def on_status(event):
        await event.respond(status_text(), buttons=job_buttons() if is_busy() else None)

    @bot.on(events.NewMessage(pattern=r"^/speed(?:\s+(.+))?$", **owner_only))
    async def on_speed(event):
        arg = event.pattern_match.group(1)
        if arg:
            try:
                ok = await set_delay(float(arg.replace(",", ".")))
            except ValueError:
                ok = False
            if ok:
                await event.respond(f"⚡ Tezlik o'rnatildi: <b>{fmt(state.delay)}</b>", parse_mode="html")
            else:
                await event.respond(f"⚠️ {MIN_DELAY:g} dan {MAX_DELAY} soniyagacha son yozing, masalan: /speed 2.5")
            return
        await event.respond(speed_text(), parse_mode="html", buttons=speed_buttons())

    @bot.on(events.NewMessage(pattern=r"^/cancel$", **owner_only))
    async def on_cancel(event):
        reset_flow()
        state.login_step = state.phone = state.code_hash = None
        await event.respond("❎ Bekor qilindi.", buttons=MAIN_KB)

    @bot.on(events.NewMessage(pattern=r"^/update$", **owner_only))
    async def on_update(event):
        if is_busy():
            await event.respond(f"⚠️ Hozir @{state.target} ga yuboryapman. Avval /stop bosing.")
            return
        await event.respond("🔄 GitHub'dan yangilanish tekshirilmoqda...")
        try:
            proc = await asyncio.create_subprocess_exec(
                "git", "pull", "--ff-only",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            )
            out, _ = await proc.communicate()
        except FileNotFoundError:
            await event.respond("❌ Bu qurilmada git o'rnatilmagan.")
            return
        text = out.decode(errors="replace").strip()
        if proc.returncode != 0:
            await event.respond(f"❌ Yangilab bo'lmadi:\n<pre>{text[-1500:]}</pre>", parse_mode="html")
            return
        if "Already up to date" in text:
            await event.respond("✅ Yangi o'zgarish yo'q, bot eng so'nggi versiyada.")
            return
        with open(UPDATED_MARKER, "w") as f:
            f.write(str(event.chat_id))
        await event.respond("✅ Yangi kod yuklandi. Bot qayta ishga tushmoqda (10–20 soniya)...")
        await bot.disconnect()
        await user.disconnect()

    @bot.on(events.NewMessage(pattern=r"^/login$", **owner_only))
    async def on_login(event):
        if await user.is_user_authorized():
            me = await user.get_me()
            await event.respond(f"✅ Siz allaqachon kirgansiz: {me.first_name}. Chiqish: /logout")
            return
        reset_flow()
        state.login_step = "phone"
        await event.respond(
            "📱 Telefon raqamingizni yuboring, masalan: <code>+998901234567</code>\n"
            "Bekor qilish: /cancel",
            parse_mode="html",
        )

    @bot.on(events.NewMessage(pattern=r"^/logout$", **owner_only))
    async def on_logout(event):
        if is_busy():
            await event.respond("⚠️ Avval /stop bilan yuborishni to'xtating.")
            return
        if not await user.is_user_authorized():
            await event.respond("Siz kirmagansiz. Kirish: /login")
            return
        await user.log_out()
        await user.connect()
        await event.respond("👋 Akkauntdan chiqildi. Qayta kirish: /login")

    # ---------- Inline tugmalar ----------

    @bot.on(events.CallbackQuery(data=b"stop", func=owner_cb))
    async def cb_stop(event):
        await event.answer("To'xtatilmoqda...")
        await do_stop(event)

    @bot.on(events.CallbackQuery(data=b"pause", func=owner_cb))
    async def cb_pause(event):
        await event.answer("Pauza")
        await do_pause(event)

    @bot.on(events.CallbackQuery(data=b"resume", func=owner_cb))
    async def cb_resume(event):
        await event.answer("Davom etilmoqda")
        await do_resume(event)

    @bot.on(events.CallbackQuery(data=b"continue", func=owner_cb))
    async def cb_continue(event):
        await event.answer()
        await do_resume(event)

    @bot.on(events.CallbackQuery(data=b"speedmenu", func=owner_cb))
    async def cb_speedmenu(event):
        await event.answer()
        await event.respond(speed_text(), parse_mode="html", buttons=speed_buttons())

    @bot.on(events.CallbackQuery(pattern=rb"^speed:(.+)$", func=owner_cb))
    async def cb_speed(event):
        await set_delay(float(event.pattern_match.group(1).decode()))
        await event.answer(f"Tezlik: {fmt(state.delay)}")
        await event.edit(speed_text(), parse_mode="html", buttons=speed_buttons())

    @bot.on(events.CallbackQuery(pattern=rb"^(faster|slower)$", func=owner_cb))
    async def cb_faster_slower(event):
        factor = 0.75 if event.data == b"faster" else 1.5
        if not await set_delay(state.delay * factor):
            await event.answer(f"Chegara: {MIN_DELAY:g}–{MAX_DELAY} s", alert=True)
            return
        await event.answer(f"Tezlik: {fmt(state.delay)}")
        await event.edit(speed_text(), parse_mode="html", buttons=speed_buttons())

    @bot.on(events.CallbackQuery(pattern=rb"^from:(\d+)$", func=owner_cb))
    async def cb_from(event):
        await event.answer()
        if state.flow != "from":
            return
        await ask_to(event, int(event.pattern_match.group(1)))

    # ---------- Akkauntga kirish ----------

    async def finish_login(event):
        state.login_step = state.phone = state.code_hash = None
        me = await user.get_me()
        await event.respond(
            f"✅ Kirildi: {me.first_name}. Endi ▶️ Yangi sanoq ni bosing.", buttons=MAIN_KB
        )

    async def handle_login(event, text: str):
        if state.login_step == "phone":
            phone = "+" + re.sub(r"\D", "", text)
            try:
                sent = await user.send_code_request(phone)
            except PhoneNumberInvalidError:
                await event.respond("❌ Raqam noto'g'ri. Qaytadan yuboring, masalan: +998901234567")
                return
            except FloodWaitError as e:
                state.login_step = None
                await event.respond(f"⏳ Telegram {e.seconds} soniya kutishni so'radi. Keyinroq /login qiling.")
                return
            state.phone, state.code_hash, state.login_step = phone, sent.phone_code_hash, "code"
            await event.respond(
                "📨 Telegram'ga kod keldi.\n\n"
                "⚠️ Kodni <b>bo'shliq bilan</b> yozing, masalan: <code>1 2 3 4 5</code>\n"
                "Aks holda Telegram kodni boshqa chatga yuborilgan deb bekor qiladi.",
                parse_mode="html",
            )
            return

        if state.login_step == "code":
            await try_delete(event)
            code = re.sub(r"\D", "", text)
            try:
                await user.sign_in(phone=state.phone, code=code, phone_code_hash=state.code_hash)
            except SessionPasswordNeededError:
                state.login_step = "password"
                await event.respond(
                    "🔑 Akkauntingizda 2 bosqichli parol bor. Parolni yuboring.\n"
                    "(Xabaringizni darhol o'chirib tashlayman.)"
                )
                return
            except PhoneCodeInvalidError:
                await event.respond("❌ Kod noto'g'ri. Qaytadan yuboring (bo'shliq bilan: 1 2 3 4 5).")
                return
            except PhoneCodeExpiredError:
                state.login_step = None
                await event.respond("⌛ Kod eskirgan yoki bekor qilingan. Qaytadan: /login")
                return
            await finish_login(event)
            return

        if state.login_step == "password":
            await try_delete(event)
            try:
                await user.sign_in(password=text)
            except PasswordHashInvalidError:
                await event.respond("❌ Parol noto'g'ri. Qaytadan yuboring.")
                return
            await finish_login(event)

    # ---------- Oddiy matn va pastki tugmalar ----------

    @bot.on(events.NewMessage(**owner_only))
    async def on_text(event):
        text = (event.raw_text or "").strip()
        if text.startswith("/"):
            return
        if state.login_step:
            await handle_login(event, text)
            return

        key = btn_key(text)
        if key == btn_key(BTN_NEW):
            await ask_target(event)
            return
        if key == btn_key(BTN_SPEED):
            await event.respond(speed_text(), parse_mode="html", buttons=speed_buttons())
            return
        if key == btn_key(BTN_STATUS):
            await event.respond(status_text(), buttons=job_buttons() if is_busy() else None)
            return
        if key == btn_key(BTN_STOP):
            await do_stop(event)
            return
        if key == btn_key(BTN_PAUSE):
            await do_pause(event)
            return
        if key == btn_key(BTN_RESUME):
            await do_resume(event)
            return

        parts = text.split()
        first = USERNAME_RE.match(parts[0]) if parts else None
        nums = [p for p in parts[1:] if p.isdigit()]

        # "@username 100"  yoki  "@username 5 100"
        if first and len(parts) in (2, 3) and len(nums) == len(parts) - 1:
            target = first.group(1)
            if len(nums) == 1:
                await start_job(event, target, 1, int(nums[0]))
            else:
                await start_job(event, target, int(nums[0]), int(nums[1]))
            return

        # faqat "@username"
        if first and len(parts) == 1 and not parts[0].isdigit():
            await ask_from(event, first.group(1))
            return

        # faqat son — suhbat bosqichiga qarab
        if len(parts) == 1 and parts[0].isdigit():
            n = int(parts[0])
            if state.flow == "from":
                await ask_to(event, n)
            elif state.flow == "to":
                await start_job(event, state.flow_target, state.flow_from, n)
            else:
                await event.respond("Avval ▶️ Yangi sanoq ni bosing yoki username yuboring.", buttons=MAIN_KB)
            return

        if state.flow == "target":
            await event.respond("⚠️ Username noto'g'ri. Masalan: <code>@kimdir_bot</code>", parse_mode="html")
            return

        await event.respond(
            "Tushunmadim. ▶️ Yangi sanoq ni bosing yoki yozing: <code>@kimdir_bot 5 100</code>",
            parse_mode="html",
            buttons=MAIN_KB,
        )

    # ---------- Ishga tushish ----------

    bot_me = await bot.get_me()
    try:
        await bot(functions.bots.SetBotCommandsRequest(
            scope=types.BotCommandScopeDefault(),
            lang_code="",
            commands=[types.BotCommand(command=c, description=d) for c, d in COMMANDS],
        ))
    except Exception as e:
        print(f"Buyruqlar menyusini o'rnatib bo'lmadi: {e}")

    if await user.is_user_authorized():
        me = await user.get_me()
        print(f"Ishga tushdi. Akkaunt: {me.first_name} | Bot: @{bot_me.username}")
    else:
        print(f"Ishga tushdi. Bot: @{bot_me.username} | Akkauntga kirilmagan — botga /login yozing")
        try:
            await bot.send_message(OWNER_ID, "🔐 Bot ishga tushdi, lekin akkauntga kirilmagan. /login bosing.")
        except Exception:
            pass

    if os.path.exists(UPDATED_MARKER):
        os.remove(UPDATED_MARKER)
        try:
            await bot.send_message(OWNER_ID, "✅ Bot yangilandi va qayta ishga tushdi.", buttons=MAIN_KB)
        except Exception:
            pass

    await bot.run_until_disconnected()


if __name__ == "__main__":
    _lock = single_instance_lock()
    asyncio.run(main())
