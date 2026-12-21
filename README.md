# aether-pa

A personal AI assistant and second brain, built in Python and used through Telegram.

**Status: Phase 1, foundations.** The bot repeats messages back to its owner. The AI brain comes next.

## What works now

- Replies only to one Telegram account, in a private chat. Everyone else is ignored.
- Sends its owner a Telegram alert when something fails. `/break` triggers a test error.
- Keeps secrets in environment variables, never in the code.

## Run it

1. Create a bot with [@BotFather](https://t.me/BotFather) on Telegram.
2. Set `TELEGRAM_BOT_TOKEN` as an environment variable or a GitHub Codespaces secret.
3. Install and start it:

   ```
   pip install -r requirements.txt
   python bot.py
   ```

4. Message the bot. It prints your user ID in the terminal and doesn't reply.
5. Set that number as `TELEGRAM_ALLOWED_USER_ID` and start the bot again.

## Design choices

- **Python only.** An earlier plan used n8n for the connections. One system is cheaper, and easier to build and debug.
- **Polling.** The bot collects its messages from Telegram, so it needs no public web address.
- **Private data stays out.** This repo holds code only.
