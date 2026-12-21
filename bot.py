"""Aether, Phase 1: a Telegram echo bot that only answers its owner.

It reads two secrets from environment variables (never from this file):
  TELEGRAM_BOT_TOKEN        the token from BotFather
  TELEGRAM_ALLOWED_USER_ID  your numeric Telegram user ID

If the user ID isn't set yet, the bot starts in setup mode: it replies to
nobody and prints the ID of anyone who messages it, so you can find yours.
"""

import logging
import os
import sys

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s  %(levelname)s  %(message)s", level=logging.INFO
)
# httpx logs full web addresses, and Telegram's contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("aether")


async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Setup mode: print the sender's ID in the terminal. Never replies."""
    user = update.effective_user
    if user:
        print(f"\nMessage from {user.full_name}. User ID: {user.id}\n", flush=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Aether is online. Send me anything.")


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Repeat the message back. Phase 2a replaces this with the brain."""
    await update.message.reply_text(f"You said: {update.message.text}")


async def not_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("I can only read text messages for now.")


async def break_on_purpose(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/break: fail deliberately, to prove that error alerts work."""
    raise RuntimeError("Test error from /break")


async def alert_owner(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs whenever anything above fails, so failures are never silent."""
    log.error("Something failed", exc_info=context.error)
    try:
        # Only the type of error is sent. The details stay in the terminal.
        await context.bot.send_message(
            chat_id=context.bot_data["owner_id"],
            text=f"⚠️ Aether hit an error: {type(context.error).__name__}. "
            "Check the terminal for details.",
        )
    except Exception:
        log.exception("Could not send the error alert")


def build_app(token: str, owner_id: int | None) -> Application:
    app = Application.builder().token(token).build()

    if owner_id is None:
        app.add_handler(MessageHandler(filters.ALL, show_id))
        return app

    app.bot_data["owner_id"] = owner_id
    # Messages from anyone else match no handler, so they are ignored.
    only_me = (
        filters.User(user_id=owner_id)
        & filters.ChatType.PRIVATE
        & filters.UpdateType.MESSAGE
    )
    app.add_handler(CommandHandler("start", start, filters=only_me))
    app.add_handler(CommandHandler("break", break_on_purpose, filters=only_me))
    app.add_handler(MessageHandler(only_me & filters.TEXT, echo))
    app.add_handler(MessageHandler(only_me, not_text))
    app.add_error_handler(alert_owner)
    return app


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set. See the README.")

    raw_id = os.environ.get("TELEGRAM_ALLOWED_USER_ID", "").strip()
    if raw_id and not raw_id.isdigit():
        sys.exit("TELEGRAM_ALLOWED_USER_ID must be a number, not a username.")
    owner_id = int(raw_id) if raw_id else None

    if owner_id is None:
        print("SETUP MODE: send your bot a message and your user ID will show here.")
    else:
        print("Aether is running and locked to you. Press Ctrl+C to stop.")
    build_app(token, owner_id).run_polling()


if __name__ == "__main__":
    main()
