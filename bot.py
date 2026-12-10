"""
Sanoq boti.

Sizning botingizga buyruq berasiz:  @kimdir_bot 100
U esa SIZNING akkauntingizdan @kimdir_bot ga 1, 2, 3 ... 100 ni
har birini alohida xabar qilib yuboradi.

Nega akkauntdan? Telegram qoidasiga ko'ra bot boshqa botga yoza olmaydi,
shuning uchun xabarlarni sizning akkauntingiz (Telethon sessiyasi) yuboradi,
botingiz esa faqat boshqaruv pulti vazifasini bajaradi.
"""

import asyncio
import os
import re

from dotenv import load_dotenv
from telethon import TelegramClient, events, functions, types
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
OWNER_ID = int(os.environ["OWNER_ID"])          # faqat shu odam botni boshqara oladi
DELAY = float(os.getenv("DELAY", "1.5"))         # xabarlar orasidagi pauza (soniya)
MAX_COUNT = int(os.getenv("MAX_COUNT", "10000"))  # bir martada eng ko'p son

UPDATED_MARKER = ".updated"  # /update dan keyin qayta yonganda xabar berish uchun

USERNAME_RE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{3,31})$")

HELP = (
    "👋 Salom! Men sanoq botiman.\n\n"
    "Ishlatish:\n"
    "• <code>@username 100</code> — @username ga 1 dan 100 gacha yozaman\n"
    "• yoki avval <code>@username</code>, keyin <code>100</code> yuboring\n\n"
    "Buyruqlar:\n"
    "/status — hozirgi holat\n"
    "/stop — to'xtatish\n"
    "/update — GitHub'dan yangi kodni yuklab, qayta ishga tushish\n"
    "/login — akkauntga kirish\n"
    "/logout — akkauntdan chiqish\n"
    "/cancel — kirishni bekor qilish\n"
    f"\nXabarlar orasidagi pauza: {DELAY} s"
)


# Telegram'dagi "Menyu" tugmasida chiqadigan buyruqlar
COMMANDS = [
    ("start", "Yordam va ishlatish tartibi"),
    ("status", "Hozirgi holat"),
    ("stop", "Yuborishni to'xtatish"),
    ("login", "Akkauntga kirish"),
    ("logout", "Akkauntdan chiqish"),
    ("cancel", "Kirishni bekor qilish"),
    ("update", "Yangi kodni yuklab, qayta ishga tushish"),
]


class State:
    task: asyncio.Task | None = None
    target: str | None = None
    sent: int = 0
    total: int = 0
    pending_target: str | None = None  # username yuborildi, son kutilmoqda
    login_step: str | None = None  # None | "phone" | "code" | "password"
    phone: str | None = None
    code_hash: str | None = None


state = State()


async def run_job(user: TelegramClient, bot: TelegramClient, chat_id: int, target: str, n: int):
    try:
        entity = await user.get_entity(target)
    except Exception as e:
        await bot.send_message(chat_id, f"❌ @{target} topilmadi: {e}")
        return

    state.target, state.sent, state.total = target, 0, n
    await bot.send_message(chat_id, f"▶️ @{target} ga 1 dan {n} gacha yuborishni boshladim.")

    try:
        for i in range(1, n + 1):
            while True:
                try:
                    await user.send_message(entity, str(i))
                    break
                except FloodWaitError as e:
                    await bot.send_message(
                        chat_id, f"⏳ Telegram {e.seconds} soniya kutishni so'radi. Kutyapman..."
                    )
                    await asyncio.sleep(e.seconds + 1)
            state.sent = i
            if i % 100 == 0 and i != n:
                await bot.send_message(chat_id, f"📊 {i}/{n} yuborildi")
            if i != n:
                await asyncio.sleep(DELAY)
        await bot.send_message(chat_id, f"✅ Tayyor! @{target} ga 1 dan {n} gacha yuborildi.")
    except asyncio.CancelledError:
        await bot.send_message(chat_id, f"⏹ To'xtatildi. {state.sent}/{n} yuborilgan edi.")
        raise
    except Exception as e:
        await bot.send_message(chat_id, f"❌ Xatolik ({state.sent}/{n} da): {e}")
    finally:
        state.target = None


def is_busy() -> bool:
    return state.task is not None and not state.task.done()


async def main():
    user = TelegramClient("user_session", API_ID, API_HASH)
    bot = TelegramClient("bot_session", API_ID, API_HASH)

    # Akkauntga kirish endi bot chatining o'zidan (/login) qilinadi.
    await user.connect()
    await bot.start(bot_token=BOT_TOKEN)

    async def try_delete(event):
        # Kod va parol chatda qolib ketmasin.
        try:
            await event.delete()
        except Exception:
            pass

    async def start_job(event, target: str, n: int):
        if not await user.is_user_authorized():
            await event.reply("🔐 Avval akkauntga kiring: /login")
            return
        if is_busy():
            await event.reply(f"⚠️ Hozir @{state.target} ga yuboryapman. Avval /stop bosing.")
            return
        if not 1 <= n <= MAX_COUNT:
            await event.reply(f"⚠️ Son 1 dan {MAX_COUNT} gacha bo'lishi kerak.")
            return
        state.pending_target = None
        state.task = asyncio.create_task(run_job(user, bot, event.chat_id, target, n))

    owner_only = dict(from_users=OWNER_ID, func=lambda e: e.is_private)

    @bot.on(events.NewMessage(pattern=r"^/(start|help)$", **owner_only))
    async def on_help(event):
        await event.reply(HELP, parse_mode="html")

    @bot.on(events.NewMessage(pattern=r"^/stop$", **owner_only))
    async def on_stop(event):
        if is_busy():
            state.task.cancel()
        else:
            state.pending_target = None
            await event.reply("Hozir hech narsa yuborilmayapti.")

    @bot.on(events.NewMessage(pattern=r"^/update$", **owner_only))
    async def on_update(event):
        if is_busy():
            await event.reply(f"⚠️ Hozir @{state.target} ga yuboryapman. Avval /stop bosing.")
            return
        await event.reply("🔄 GitHub'dan yangilanish tekshirilmoqda...")
        try:
            proc = await asyncio.create_subprocess_exec(
                "git", "pull", "--ff-only",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            )
            out, _ = await proc.communicate()
        except FileNotFoundError:
            await event.reply("❌ Bu qurilmada git o'rnatilmagan.")
            return
        text = out.decode(errors="replace").strip()
        if proc.returncode != 0:
            await event.reply(f"❌ Yangilab bo'lmadi:\n<pre>{text[-1500:]}</pre>", parse_mode="html")
            return
        if "Already up to date" in text:
            await event.reply("✅ Yangi o'zgarish yo'q, bot eng so'nggi versiyada.")
            return
        with open(UPDATED_MARKER, "w") as f:
            f.write(str(event.chat_id))
        await event.reply("✅ Yangi kod yuklandi. Bot qayta ishga tushmoqda (10–20 soniya)...")
        await bot.disconnect()
        await user.disconnect()

    @bot.on(events.NewMessage(pattern=r"^/login$", **owner_only))
    async def on_login(event):
        if await user.is_user_authorized():
            me = await user.get_me()
            await event.reply(f"✅ Siz allaqachon kirgansiz: {me.first_name}. Chiqish: /logout")
            return
        state.login_step = "phone"
        await event.reply(
            "📱 Telefon raqamingizni yuboring, masalan: <code>+998901234567</code>\n"
            "Bekor qilish: /cancel",
            parse_mode="html",
        )

    @bot.on(events.NewMessage(pattern=r"^/cancel$", **owner_only))
    async def on_cancel(event):
        state.login_step = state.phone = state.code_hash = None
        await event.reply("❎ Kirish bekor qilindi.")

    @bot.on(events.NewMessage(pattern=r"^/logout$", **owner_only))
    async def on_logout(event):
        if is_busy():
            await event.reply("⚠️ Avval /stop bilan yuborishni to'xtating.")
            return
        if not await user.is_user_authorized():
            await event.reply("Siz kirmagansiz. Kirish: /login")
            return
        await user.log_out()
        await user.connect()
        await event.reply("👋 Akkauntdan chiqildi. Qayta kirish: /login")

    async def handle_login(event, text: str):
        if state.login_step == "phone":
            phone = "+" + re.sub(r"\D", "", text)
            try:
                sent = await user.send_code_request(phone)
            except PhoneNumberInvalidError:
                await event.reply("❌ Raqam noto'g'ri. Qaytadan yuboring, masalan: +998901234567")
                return
            except FloodWaitError as e:
                state.login_step = None
                await event.reply(f"⏳ Telegram {e.seconds} soniya kutishni so'radi. Keyinroq /login qiling.")
                return
            state.phone, state.code_hash, state.login_step = phone, sent.phone_code_hash, "code"
            await event.reply(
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
                await event.reply(
                    "🔑 Akkauntingizda 2 bosqichli parol bor. Parolni yuboring.\n"
                    "(Xabaringizni darhol o'chirib tashlayman.)"
                )
                return
            except PhoneCodeInvalidError:
                await event.reply("❌ Kod noto'g'ri. Qaytadan yuboring (bo'shliq bilan: 1 2 3 4 5).")
                return
            except PhoneCodeExpiredError:
                state.login_step = None
                await event.reply("⌛ Kod eskirgan yoki bekor qilingan. Qaytadan: /login")
                return
            await finish_login(event)
            return

        if state.login_step == "password":
            await try_delete(event)
            try:
                await user.sign_in(password=text)
            except PasswordHashInvalidError:
                await event.reply("❌ Parol noto'g'ri. Qaytadan yuboring.")
                return
            await finish_login(event)

    async def finish_login(event):
        state.login_step = state.phone = state.code_hash = None
        me = await user.get_me()
        await event.respond(f"✅ Kirildi: {me.first_name}. Endi ishlatishingiz mumkin, masalan: @kimdir_bot 100")

    @bot.on(events.NewMessage(pattern=r"^/status$", **owner_only))
    async def on_status(event):
        if is_busy():
            await event.reply(f"📊 @{state.target}: {state.sent}/{state.total} yuborildi")
        else:
            await event.reply("💤 Bo'shman. Yangi vazifa bering.")

    @bot.on(events.NewMessage(**owner_only))
    async def on_text(event):
        text = (event.raw_text or "").strip()
        if text.startswith("/"):
            return
        if state.login_step:
            await handle_login(event, text)
            return
        parts = text.split()

        # "@username 100"
        if len(parts) == 2 and USERNAME_RE.match(parts[0]) and parts[1].isdigit():
            await start_job(event, USERNAME_RE.match(parts[0]).group(1), int(parts[1]))
            return

        # faqat "@username"
        if len(parts) == 1 and USERNAME_RE.match(parts[0]) and not parts[0].isdigit():
            state.pending_target = USERNAME_RE.match(parts[0]).group(1)
            await event.reply(f"👍 @{state.pending_target}. Nechigacha yozay? Sonni yuboring.")
            return

        # faqat son (oldin username berilgan bo'lsa)
        if len(parts) == 1 and parts[0].isdigit():
            if state.pending_target:
                await start_job(event, state.pending_target, int(parts[0]))
            else:
                await event.reply("Avval bot username'ini yuboring, masalan: @kimdir_bot")
            return

        await event.reply("Tushunmadim. Masalan: <code>@kimdir_bot 100</code>", parse_mode="html")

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
        await bot.send_message(OWNER_ID, "✅ Bot yangilandi va qayta ishga tushdi.")
    await bot.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
