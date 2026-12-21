"""Aether's brain: sends the conversation to Claude and tracks what it costs."""

import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from anthropic import AsyncAnthropic

from database import DATA_DIR, Database

MODEL = "claude-sonnet-5-5"
# US dollars per million tokens for MODEL. Checked 21 December 2026 at
# https://platform.claude.com/docs/en/about-claude/pricing
PRICE_INPUT, PRICE_CACHE_WRITE, PRICE_CACHE_READ, PRICE_OUTPUT = 2.00, 4.00, 0.10, 10.00

MONTHLY_BUDGET = float(os.environ.get("AETHER_MONTHLY_BUDGET_USD") or 25)
TIMEZONE = ZoneInfo("Europe/London")


def load_rulebook() -> str:
    """Use the private rulebook if there is one, otherwise the public example."""
    private = DATA_DIR / "rulebook.md"
    example = Path(__file__).with_name("rulebook.example.md")
    return (private if private.exists() else example).read_text(encoding="utf-8")


class Brain:
    def __init__(self, db: Database, client: AsyncAnthropic | None = None) -> None:
        self.db = db
        self.client = client or AsyncAnthropic()  # reads ANTHROPIC_API_KEY
        self.rulebook = load_rulebook()

    def conversation(self) -> list[dict]:
        messages = []
        for sent_at, role, text in self.db.recent_messages():
            if role == "user":
                when = datetime.fromisoformat(sent_at).astimezone(TIMEZONE)
                text = f"[{when:%a %d %b %Y, %H:%M}]\n{text}"
            elif not messages:
                continue  # Claude needs the conversation to start with the user
            messages.append({"role": role, "content": text})
        return messages

    async def reply(self, text: str) -> str:
        """Save the message, ask Claude, then save and return the answer."""
        self.db.save_message("user", text)
        response = await self.client.messages.create(
            model=MODEL,
            max_tokens=4000,
            system=self.rulebook,
            messages=self.conversation(),
            output_config={"effort": "low"},
            cache_control={"type": "ephemeral", "ttl": "1h"},
        )
        self.record_cost(response.usage)

        answer = "".join(b.text for b in response.content if b.type == "text").strip()
        if not answer:
            answer = "I couldn't come up with an answer to that. Try asking it another way."
        elif response.stop_reason == "max_tokens":
            answer += "\n\n(I ran out of room there. Ask me to carry on.)"
        self.db.save_message("assistant", answer)
        return answer

    def record_cost(self, usage) -> None:
        tokens = (
            usage.input_tokens,
            usage.cache_creation_input_tokens or 0,
            usage.cache_read_input_tokens or 0,
            usage.output_tokens,
        )
        prices = (PRICE_INPUT, PRICE_CACHE_WRITE, PRICE_CACHE_READ, PRICE_OUTPUT)
        cost = sum(t * p for t, p in zip(tokens, prices)) / 1_000_000
        self.db.save_usage(MODEL, tokens, cost)

    def over_budget(self) -> bool:
        return self.db.spent_this_month() >= MONTHLY_BUDGET

    def budget_warning(self) -> str | None:
        """A warning the first time each month that spending passes 50% and 80%."""
        spent = self.db.spent_this_month()
        month = f"{datetime.now(ZoneInfo('UTC')):%Y-%m}"
        for level in (80, 50):
            if spent >= MONTHLY_BUDGET * level / 100:
                key = f"budget_warned_{month}"
                if int(self.db.get_setting(key, "0")) >= level:
                    return None
                self.db.set_setting(key, str(level))
                return (
                    f"⚠️ I've used {level}% of this month's budget "
                    f"(${spent:.2f} of ${MONTHLY_BUDGET:.2f})."
                )
        return None
