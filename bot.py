"""Aether on Telegram. Answers only its owner.

Secrets come from environment variables, never from this file:
  TELEGRAM_BOT_TOKEN        the token from BotFather
  TELEGRAM_ALLOWED_USER_ID  your numeric Telegram user ID
  ANTHROPIC_API_KEY         the key from the Claude Console

If the user ID isn't set yet, the bot starts in setup mode: it replies to
nobody and prints the ID of anyone who messages it, so you can find yours.
"""

import logging
import os
import sys

from anthropic import APIStatusError
from telegram import Update
from telegram.constants import ChatAction, MessageLimit
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from brain import MONTHLY_BUDGET, Brain
from database import Database

logging.basicConfig(
    format="%(asctime)s  %(levelname)s  %(message)s", level=logging.INFO
)
# httpx logs full web addresses, and Telegram's contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)
log = logging.getLogger("aether")


async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Setup mode: print the sender's ID in the terminal. Never replies."""
    user = update.effective_user
    if user:
        print(f"\nMessage from {user.full_name}. User ID: {user.id}\n", flush=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Aether is online. Just talk to me.\n\n"
        "/usage shows this month's spending\n"
        "/pause stops me using Claude\n"
        "/resume starts me again"
    )


async def talk(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Pass a message to the brain and send back its answer."""
    brain: Brain = context.bot_data["brain"]
    if brain.db.get_setting("paused") == "yes":
        await update.message.reply_text("I'm paused. Send /resume to start me again.")
        return
    if brain.over_budget():
        await update.message.reply_text(
            f"I've reached this month's ${MONTHLY_BUDGET:.2f} budget, so I've stopped."
        )
        return

    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)
    answer = await brain.reply(update.message.text)
    limit = MessageLimit.MAX_TEXT_LENGTH
    for i in range(0, len(answer), limit):
        await update.message.reply_text(answer[i : i + limit])

    warning = brain.budget_warning()
    if warning:
        await update.message.reply_text(warning)


async def usage(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    spent = context.bot_data["brain"].db.spent_this_month()
    await update.message.reply_text(
        f"This month: about ${spent:.2f} of ${MONTHLY_BUDGET:.2f}."
    )


async def pause(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """The kill switch. It is saved, so it survives a restart."""
    context.bot_data["brain"].db.set_setting("paused", "yes")
    await update.message.reply_text("Paused. Send /resume to start me again.")


async def resume(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.bot_data["brain"].db.set_setting("paused", "no")
    await update.message.reply_text("I'm back.")


async def not_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("I can only read text messages for now.")


async def break_on_purpose(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/break: fail deliberately, to prove that error alerts work."""
    raise RuntimeError("Test error from /break")


async def alert_owner(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Runs whenever anything above fails, so failures are never silent."""
    log.error("Something failed", exc_info=context.error)
    text = f"⚠️ Aether hit an error: {type(context.error).__name__}."
    if isinstance(context.error, APIStatusError):
        text += f"\n{context.error.message[:300]}"  # why Claude refused the request
    try:
        await context.bot.send_message(
            chat_id=context.bot_data["owner_id"],
            text=f"{text}\nCheck the terminal for details.",
        )
    except Exception:
        log.exception("Could not send the error alert")


def build_app(token: str, owner_id: int | None, brain: Brain | None) -> Application:
    app = Application.builder().token(token).build()

    if owner_id is None:
        app.add_handler(MessageHandler(filters.ALL, show_id))
        return app

    app.bot_data["owner_id"] = owner_id
    app.bot_data["brain"] = brain
    # Messages from anyone else match no handler, so they are ignored.
    only_me = (
        filters.User(user_id=owner_id)
        & filters.ChatType.PRIVATE
        & filters.UpdateType.MESSAGE
    )
    commands = {
        "start": start,
        "usage": usage,
        "pause": pause,
        "resume": resume,
        "break": break_on_purpose,
    }
    for name, function in commands.items():
        app.add_handler(CommandHandler(name, function, filters=only_me))
    app.add_handler(MessageHandler(only_me & filters.TEXT, talk))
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

    brain = None
    if owner_id is None:
        print("SETUP MODE: send your bot a message and your user ID will show here.")
    else:
        if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
            sys.exit("ANTHROPIC_API_KEY is not set. See the README.")
        brain = Brain(Database())
        print("Aether is running and locked to you. Press Ctrl+C to stop.")
    build_app(token, owner_id, brain).run_polling()


if __name__ == "__main__":
    main()
