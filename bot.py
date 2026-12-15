import os
import re
import time
import sqlite3
import asyncio
import logging
import threading
from urllib.parse import quote

from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TelegramError
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ChatJoinRequestHandler,
    ContextTypes,
    filters,
)

# ================= CONFIG =================

TOKEN = os.getenv("BOT_TOKEN")
GROUP_LINK = os.getenv(
    "GROUP_INVITE_LINK",
    "https://t.me/+moEllIMPptg0MDY1"
)

DB_FILE = "bot_data.db"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

web = Flask(__name__)


@web.route("/")
def home():
    return "Create VT Bot is Running ✅"


# ================= DATABASE =================

def db():
    return sqlite3.connect(DB_FILE)


def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            first_name TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            name TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS welcomes (
            chat_id INTEGER PRIMARY KEY,
            message_id INTEGER
        )
    """)

    con.commit()
    con.close()


def save_setting(name, value):
    con = db()
    con.execute(
        "INSERT OR REPLACE INTO settings(name,value) VALUES (?,?)",
        (name, str(value))
    )
    con.commit()
    con.close()


def get_setting(name):
    con = db()
    row = con.execute(
        "SELECT value FROM settings WHERE name=?",
        (name,)
    ).fetchone()
    con.close()
    return row[0] if row else None


def save_user(user):
    if not user or user.is_bot:
        return

    con = db()
    con.execute(
        "INSERT OR REPLACE INTO users(user_id,first_name) VALUES (?,?)",
        (user.id, user.first_name or "")
    )
    con.commit()
    con.close()


def get_user_ids():
    con = db()
    rows = con.execute("SELECT user_id FROM users").fetchall()
    con.close()
    return [row[0] for row in rows]


def user_count():
    con = db()
    count = con.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]
    con.close()
    return count


def save_welcome(chat_id, message_id):
    con = db()
    con.execute(
        "INSERT OR REPLACE INTO welcomes(chat_id,message_id) VALUES (?,?)",
        (chat_id, message_id)
    )
    con.commit()
    con.close()


def get_welcome(chat_id):
    con = db()
    row = con.execute(
        "SELECT message_id FROM welcomes WHERE chat_id=?",
        (chat_id,)
    ).fetchone()
    con.close()
    return row[0] if row else None


# ================= ADMIN CHECK =================

async def is_admin(update, context):
    user = update.effective_user
    chat = update.effective_chat

    if not user or not chat:
        return False

    try:
        member = await context.bot.get_chat_member(
            chat.id, user.id
        )
        return member.status in ("administrator", "creator")
    except TelegramError:
        return False


# ================= COMMANDS =================

COMMAND_TEXT = """
🤖 CREATE VT BOT COMMANDS

👤 USER COMMANDS

/start - Start Bot
/help - Help
/commands - All Commands
/command all - All Commands

👑 ADMIN COMMANDS

/status - Bot Status
/users - Total Bot Users
/members - Group Members Count
/stats - Bot Statistics
/setphoto - Set Welcome Photo
/setchannel - Set Private Channel
/broadcast - Message All Bot Users

⚙️ AUTOMATIC FEATURES

✅ Old Welcome Auto Delete
✅ Private Channel Auto Accept
✅ Personal Message After Approval
"""


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    save_user(user)

    await update.message.reply_text(
        "Welcome! Bot is running ✅\n\n"
        "Commands ನೋಡಲು /commands ಒತ್ತಿ."
    )


async def commands(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(COMMAND_TEXT)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(COMMAND_TEXT)


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return

    await update.message.reply_text(
        "🤖 Bot Status: Running ✅\n"
        f"👥 Total Bot Users: {user_count()}\n"
        f"📢 Private Channel: "
        f"{'Set ✅' if get_setting('channel_id') else 'Not Set ❌'}"
    )


async def users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return

    await update.message.reply_text(
        f"👥 Total Bot Users: {user_count()}"
    )


async def members(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return

    try:
        count = await context.bot.get_chat_member_count(
            update.effective_chat.id
        )
        await update.message.reply_text(
            f"👥 Group Members: {count}"
        )
    except TelegramError:
        await update.message.reply_text(
            "❌ Members count ಪಡೆಯಲು ಆಗಲಿಲ್ಲ."
        )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return

    text = (
        "📊 BOT STATISTICS\n\n"
        f"👥 Total Bot Users: {user_count()}\n"
        f"📢 Private Channel: "
        f"{'Set ✅' if get_setting('channel_id') else 'Not Set ❌'}"
    )

    try:
        count = await context.bot.get_chat_member_count(
            update.effective_chat.id
        )
        text += f"\n👨‍👩‍👧‍👦 Group Members: {count}"
    except TelegramError:
        pass

    await update.message.reply_text(text)


# ================= WELCOME PHOTO =================

async def setphoto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return

    await update.message.reply_text(
        "📸 Welcome Photo ಸೆಟ್ ಮಾಡಲು\n"
        "ಫೋಟೋಗೆ Caption ಆಗಿ /setphoto ಹಾಕಿ ಕಳುಹಿಸಿ."
    )


async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message

    if not message or not message.photo:
        return

    caption = message.caption or ""

    if not re.match(r"^/setphoto(?:@\w+)?(?:\s|$)", caption):
        return

    if not await is_admin(update, context):
        return

    photo_id = message.photo[-1].file_id
    save_setting("photo_id", photo_id)

    await message.reply_text("✅ Welcome Photo ಸೆಟ್ ಆಯಿತು!")


async def new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message

    if not message or not message.new_chat_members:
        return

    chat_id = update.effective_chat.id

    # ಹಿಂದಿನ Welcome Photo / Message ಡಿಲೀಟ್
    old_id = get_welcome(chat_id)

    if old_id:
        try:
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=old_id
            )
        except TelegramError:
            logger.warning("Old welcome could not be deleted.")

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📤 Share",
                url="https://t.me/share/url?url=" + quote(GROUP_LINK)
            ),
            InlineKeyboardButton(
                "🔓 Open",
                callback_data="open_group"
            )
        ]
    ])

    text = "Welcome! Share the group link and continue 📩"

    photo_id = get_setting("photo_id")

    if photo_id:
        sent = await context.bot.send_photo(
            chat_id=chat_id,
            photo=photo_id,
            caption=text,
            reply_markup=keyboard
        )
    else:
        sent = await context.bot.send_message(
            chat_id=chat_id,
            text=text,
            reply_markup=keyboard
        )

    save_welcome(chat_id, sent.message_id)


async def open_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer(
        "Complete the share to unlock the group 📩",
        show_alert=True
    )


# ================= PRIVATE CHANNEL =================

async def setchannel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        return

    if len(context.args) < 2:
        await update.message.reply_text(
            "ಈ ರೀತಿ ಕಳುಹಿಸಿ:\n\n"
            "/setchannel CHANNEL_ID JOIN_REQUEST_LINK"
        )
        return

    try:
        channel_id = int(context.args[0])
        invite_link = context.args[1]

        bot_member = await context.bot.get_chat_member(
            channel_id,
            context.bot.id
        )

        if bot_member.status not in ("administrator", "creator"):
            await update.message.reply_text(
                "❌ ಬಾಟ್ Private Channelನಲ್ಲಿ Admin ಆಗಿಲ್ಲ."
            )
            return

        if (
            bot_member.status != "creator"
            and not getattr(bot_member, "can_invite_users", False)
        ):
            await update.message.reply_text(
                "❌ Bot ಗೆ Invite Users ಅನುಮತಿ ನೀಡಿ."
            )
            return

        save_setting("channel_id", channel_id)
        save_setting("channel_link", invite_link)

        await update.message.reply_text(
            "✅ Private Channel Set ಆಯಿತು!\n"
            "Join Request Auto Accept ಸಿದ್ಧವಾಗಿದೆ."
        )

    except (ValueError, TelegramError):
        logger.exception("Channel setup failed")
        await update.message.reply_text(
            "❌ Channel ID / Link / Admin Permission ಪರಿಶೀಲಿಸಿ."
        )


async def join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    request = update.chat_join_request

    if not request:
        return

    channel_id = get_setting("channel_id")
    if not channel_id:
        return

    if request.chat.id != int(channel_id):
        return

    user = request.from_user

    try:
        # Join Request Auto Accept
        await context.bot.approve_chat_join_request(
            chat_id=request.chat.id,
            user_id=user.id
        )

        logger.info("Approved join request: %s", user.id)

        link = get_setting("channel_link")

        keyboard = None
        if link:
            keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "📢 Open Private Channel",
                        url=link
                    )
                ]
            ])

        # Personal Message
        await context.bot.send_message(
            chat_id=user.id,
            text=(
                f"Hello {user.first_name}!\n\n"
                "✅ ನಿಮ್ಮ Private Channel Join Request Accept ಆಗಿದೆ.\n"
                "Welcome! 🎉"
            ),
            reply_markup=keyboard
        )

    except TelegramError:
        logger.exception("Join request / personal message failed")


# ================= BROADCAST =================

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update, context):
        await update.message.reply_text(
            "❌ Admin ಮಾತ್ರ Broadcast ಮಾಡಬಹುದು."
        )
        return

    message_text = " ".join(context.args).strip()

    if not message_text:
        await update.message.reply_text(
            "ಮೆಸೇಜ್ ಕಳುಹಿಸುವ ವಿಧಾನ:\n\n"
            "/broadcast ನಮಸ್ಕಾರ ಎಲ್ಲರಿಗೂ ❤️"
        )
        return

    ids = get_user_ids()

    if not ids:
        await update.message.reply_text(
            "❌ Bot Users ಯಾರೂ ಇಲ್ಲ. ಮೊದಲು /start ಮಾಡಬೇಕು."
        )
        return

    sent_count = 0
    failed_count = 0

    progress = await update.message.reply_text(
        f"📢 Broadcast ಪ್ರಾರಂಭವಾಗಿದೆ...\n"
        f"👥 Total: {len(ids)}"
    )

    for user_id in ids:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=message_text
            )
            sent_count += 1

        except TelegramError:
            failed_count += 1

        await asyncio.sleep(0.05)

    await progress.edit_text(
        "✅ BROADCAST COMPLETED\n\n"
        f"👥 Total Users: {len(ids)}\n"
        f"✅ Successfully Sent: {sent_count}\n"
        f"❌ Failed: {failed_count}"
    )


# ================= MAIN =================

async def run_bot():
    application = ApplicationBuilder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("commands", commands))
    application.add_handler(CommandHandler("command", commands))
    application.add_handler(CommandHandler("help", help_command))

    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("users", users))
    application.add_handler(CommandHandler("members", members))
    application.add_handler(CommandHandler("stats", stats))

    application.add_handler(CommandHandler("setphoto", setphoto_command))
    application.add_handler(MessageHandler(filters.PHOTO, photo_handler))

    application.add_handler(MessageHandler(
        filters.StatusUpdate.NEW_CHAT_MEMBERS,
        new_member
    ))

    application.add_handler(CallbackQueryHandler(
        open_button,
        pattern="^open_group$"
    ))

    application.add_handler(CommandHandler("setchannel", setchannel))
    application.add_handler(ChatJoinRequestHandler(join_request))

    application.add_handler(CommandHandler("broadcast", broadcast))

    await application.initialize()
    await application.start()
    await application.updater.start_polling(
        allowed_updates=Update.ALL_TYPES
    )

    logger.info("Bot started successfully")

    try:
        await asyncio.Event().wait()
    finally:
        await application.updater.stop()
        await application.stop()
        await application.shutdown()


def bot_thread():
    asyncio.run(run_bot())


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN Render Environmentನಲ್ಲಿ ಹಾಕಿ.")

    init_db()

    thread = threading.Thread(
        target=bot_thread,
        daemon=True
    )
    thread.start()

    port = int(os.getenv("PORT", "10000"))

    web.run(
        host="0.0.0.0",
        port=port
    )


if __name__ == "__main__":
    main()
