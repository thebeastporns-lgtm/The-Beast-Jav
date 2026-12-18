import asyncio
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ==============================================================================
# ⚙️ The Beast BOT CONFIGURATION
# ==============================================================================
BOT_NAME = "The Beast"
BOT_TOKEN = os.getenv("BOT_TOKEN", "9076730491:AAFQWN1gPvlJx6XDcmOwkztDjNuLKBukcL4")
PRIVATE_STORAGE_ID = int(os.getenv("PRIVATE_STORAGE_ID", "-1005937768323"))
BANNER_IMAGE = os.getenv(
    "BANNER_IMAGE",
    "AgACAgUAAxkBAAMDan7onZs6va2oc5n5hz3eiVgVHl0AAnYSaxsr-PlXhID1PbDIDc0BAAMCAAN5AAM9BA",
)

# True = Forward / Save ပိတ် (protect), False = Forward / Save ဖွင့်
PROTECT_CONTENT = os.getenv("PROTECT_CONTENT", "false").lower() in ("1", "true", "yes")

# Force Subscribe Channels (3 channels)
CHANNELS = [
    {"id": -1002643323081, "url": "https://t.me/qwertyuiopasdfghjkml", "label": "📢 Channel 1 Join ရန်"},
    {"id": -1005676475602, "url": "https://t.me/kozawwgyi", "label": "📢 Channel 2 Join ရန်"},
    {"id": -1005952534495, "url": "https://t.me/+TBXfU8R_TIU5YjY1", "label": "📢 Channel 3 Join ရန်"},
]
# ==============================================================================

# --- HEALTH SERVER ---
class SimpleHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f"{BOT_NAME} bot is alive!".encode("utf-8"))

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, format, *args):
        return


def start_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), SimpleHandler)
    server.serve_forever()


threading.Thread(target=start_server, daemon=True).start()

# --- BOT LOGIC ---
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(BOT_NAME)


async def check_membership(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    for channel in CHANNELS:
        try:
            member = await context.bot.get_chat_member(
                chat_id=channel["id"],
                user_id=user_id,
            )
            if member.status not in ("member", "administrator", "creator"):
                logger.info("User %s not in channel %s (status=%s)", user_id, channel["id"], member.status)
                return False
        except BadRequest as exc:
            logger.error("Bot is not admin or invalid channel ID %s: %s", channel["id"], exc)
            return False
        except Exception as exc:
            logger.warning("Membership check failed for %s: %s", channel["id"], exc)
            return False
    return True


def get_home_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(ch.get("label", "📢 Channel Join ရန်"), url=ch["url"])]
        for ch in CHANNELS
    ]
    return InlineKeyboardMarkup(rows)


def get_force_sub_keyboard(token: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(ch.get("label", "🔗 Join ရန် နှိပ်ပါ"), url=ch["url"])]
        for ch in CHANNELS
    ]
    rows.append([InlineKeyboardButton("✅ Try Again", callback_data=f"check_{token}")])
    return InlineKeyboardMarkup(rows)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return

    user = update.effective_user
    args = context.args
    token = args[0] if args else "home"

    if token == "home":
        home_caption = (
            f"မင်္ဂလာပါ {user.first_name}! 👋\n\n"
            f"ကျွန်တော် <b>{BOT_NAME}</b> Bot ပါ။\n"
            "Japan လူကြီးကား ဖိုင်တွေကို အခမဲ့ ကြည့်ရှုဖို့အတွက် "
            "အောက်က Channel (၃) ခုကို အရင် Join ထားပေးပါ။"
        )
        try:
            await update.message.reply_photo(
                photo=BANNER_IMAGE,
                caption=home_caption,
                parse_mode="HTML",
                reply_markup=get_home_keyboard(),
            )
        except Exception:
            await update.message.reply_text(
                home_caption,
                parse_mode="HTML",
                reply_markup=get_home_keyboard(),
            )
        return

    if not await check_membership(user.id, context):
        caption_text = (
            f"🔞 <b>{BOT_NAME}</b>\n\n"
            "Japan လူကြီးကား ဖိုင်ကို ကြည့်ရှုဖို့ အောက်က Channel (၃) ခုကို အရင် Join ပါ။\n"
            "၃ ခုစလုံး Join ပြီးရင် <b>Try Again</b> ကို ပြန်နှိပ်ပေးပါ။\n\n"
            "ဖိုင်ထွက်လာရင် Forward / Save လုပ်လို့ရပါတယ်။"
        )
        try:
            await update.message.reply_photo(
                photo=BANNER_IMAGE,
                caption=caption_text,
                parse_mode="HTML",
                reply_markup=get_force_sub_keyboard(token),
            )
        except Exception:
            await update.message.reply_text(
                caption_text,
                parse_mode="HTML",
                reply_markup=get_force_sub_keyboard(token),
            )
        return

    await send_file(update, context, token)


async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query or not query.data:
        return

    data = query.data
    if data.startswith("check_"):
        token = data.split("_", 1)[1]
        user_id = query.from_user.id

        if await check_membership(user_id, context):
            await query.answer("✅ Join ပြီးပါပြီ။ ဖိုင်ပို့နေပါတယ်...", show_alert=False)
            try:
                await query.delete_message()
            except Exception:
                pass
            await send_file(update, context, token)
        else:
            await query.answer(
                "❌ Channel (၃) ခုစလုံးကို မ Join ရသေးပါ။ အရင် Join ပြီးမှ Try Again နှိပ်ပါ။",
                show_alert=True,
            )


async def send_file(update: Update, context: ContextTypes.DEFAULT_TYPE, message_id: str):
    chat_id = update.effective_chat.id
    try:
        if "-" in message_id:
            start_str, end_str = message_id.split("-", 1)
            start_msg, end_msg = int(start_str), int(end_str)
            if start_msg > end_msg:
                start_msg, end_msg = end_msg, start_msg

            sent_count = 0
            for msg_id in range(start_msg, end_msg + 1):
                try:
                    await context.bot.copy_message(
                        chat_id=chat_id,
                        from_chat_id=PRIVATE_STORAGE_ID,
                        message_id=msg_id,
                        protect_content=PROTECT_CONTENT,
                    )
                    sent_count += 1
                    await asyncio.sleep(0.5)
                except Exception:
                    continue

            if sent_count == 0:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text="❌ ဖိုင်မတွေ့ပါ သို့မဟုတ် ပျက်နေပါသည်။ Admin ကို ဆက်သွယ်ပါ။",
                )
        else:
            await context.bot.copy_message(
                chat_id=chat_id,
                from_chat_id=PRIVATE_STORAGE_ID,
                message_id=int(message_id),
                protect_content=PROTECT_CONTENT,
            )
    except ValueError:
        await context.bot.send_message(chat_id=chat_id, text="❌ Link token မမှန်ကန်ပါ။")
    except Exception:
        await context.bot.send_message(
            chat_id=chat_id,
            text="❌ ဖိုင်ပျက်နေပါသည်။ Admin အား ဆက်သွယ်ပါ။",
        )


async def get_photo_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.message.photo:
        file_id = update.message.photo[-1].file_id
        await update.message.reply_text(f"ID: <code>{file_id}</code>", parse_mode="HTML")


if __name__ == "__main__":
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_click))
    application.add_handler(MessageHandler(filters.PHOTO, get_photo_id))
    logger.info("%s Bot is running...", BOT_NAME)
    application.run_polling()
