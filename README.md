# aether-pa

A personal AI assistant and second brain, built in Python and used through Telegram.

**Status: Phase 2a, the first version of the brain.** Aether holds a conversation using Claude and saves it to a database. Long-term memory comes next.

## What works now

- Talks to its owner through Claude, and remembers the recent conversation.
- Replies only to one Telegram account, in a private chat. Everyone else is ignored.
- Tracks what it spends, warns at 50% and 80% of a monthly budget, and stops at 100%.
- Has a kill switch: `/pause` and `/resume`.
- Sends its owner a Telegram alert when something fails. `/break` triggers a test error.

## The files

| File | What it does |
|---|---|
| `bot.py` | Telegram: who can talk to Aether, commands and error alerts |
| `brain.py` | Claude: builds the conversation, gets the answer, tracks the cost |
| `database.py` | SQLite: messages, spending and settings |
| `rulebook.example.md` | How Aether behaves. A private `rulebook.md` replaces it if there is one |

## Run it

1. Create a bot with [@BotFather](https://t.me/BotFather) on Telegram, and an API key in the [Claude Console](https://platform.claude.com).
2. Set `TELEGRAM_BOT_TOKEN` and `ANTHROPIC_API_KEY` as environment variables or GitHub Codespaces secrets.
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
- **Private data stays out.** The database and the real rulebook live in an `aether-data` folder next to this repo, not inside it.
