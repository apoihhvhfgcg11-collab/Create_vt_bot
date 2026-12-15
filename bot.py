import os
import logging
from urllib.parse import quote

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")
GROUP_LINK = os.getenv(
    "GROUP_INVITE_LINK",
    "https://t.me/+moEllIMPptg0MDY1"
)

PHOTO_ID = None
LAST_WELCOME_ID = None

logging.basicConfig(level=logging.INFO)


async def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat

    if not user or not chat:
        return False

    member = await context.bot.get_chat_member(chat.id, user.id)
    return member.status in ("administrator", "creator")


async def setphoto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global PHOTO_ID

    if not await is_admin(update, context):
        return

    if not update.message or not update.message.photo:
        await update.message.reply_text(
            "ಫೋಟೋಗೆ caption ಆಗಿ /setphoto ಹಾಕಿ ಕಳುಹಿಸಿ."
        )
        return

    PHOTO_ID = update.message.photo[-1].file_id
    await update.message.reply_text("ಫೋಟೋ ಸೆಟ್ ಆಯಿತು ✅")


async def save_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global PHOTO_ID

    if not await is_admin(update, context):
        return

    PHOTO_ID = update.message.photo[-1].file_id
    await update.message.reply_text("ಫೋಟೋ ಸೆಟ್ ಆಯಿತು ✅")


async def new_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global LAST_WELCOME_ID

    if not update.message:
        return

    members = update.message.new_chat_members
    if not members:
        return

    # ಹಿಂದಿನ ವೆಲ್ಕಮ್ ಮೆಸೇಜ್ ಡಿಲೀಟ್
    if LAST_WELCOME_ID:
        try:
            await context.bot.delete_message(
                chat_id=update.effective_chat.id,
                message_id=LAST_WELCOME_ID
            )
        except Exception:
            pass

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

    if PHOTO_ID:
        sent = await context.bot.send_photo(
            chat_id=update.effective_chat.id,
            photo=PHOTO_ID,
            caption=text,
            reply_markup=keyboard
        )
    else:
        sent = await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=text,
            reply_markup=keyboard
        )

    LAST_WELCOME_ID = sent.message_id


async def open_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer(
        "Complete the share to unlock the group 📩",
        show_alert=True
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot is running ✅")


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN Render Environment-ში ಹಾಕಿ.")

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(
        filters.PHOTO & filters.CaptionRegex(r"^/setphoto"),
        save_photo
    ))
    app.add_handler(MessageHandler(
        filters.StatusUpdate.NEW_CHAT_MEMBERS,
        new_member
    ))
    app.add_handler(CallbackQueryHandler(
        open_button,
        pattern="^open_group$"
    ))

    app.run_polling()


if __name__ == "__main__":
    main()
