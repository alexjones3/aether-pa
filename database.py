"""Aether's memory: one SQLite file, kept outside this repo so that private
messages can never be committed by accident."""

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(
    os.environ.get("AETHER_DATA_DIR")
    or Path(__file__).resolve().parent.parent / "aether-data"
)

TABLES = """
CREATE TABLE IF NOT EXISTS messages (
    id      INTEGER PRIMARY KEY,
    sent_at TEXT NOT NULL,
    role    TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    text    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS token_usage (
    id            INTEGER PRIMARY KEY,
    used_at       TEXT NOT NULL,
    model         TEXT NOT NULL,
    input_tokens  INTEGER NOT NULL,
    cache_write   INTEGER NOT NULL,
    cache_read    INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cost_usd      REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    name  TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: Path | str | None = None) -> None:
        if path is None:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            path = DATA_DIR / "aether.db"
        self.db = sqlite3.connect(path)
        self.db.executescript(TABLES)

    def save_message(self, role: str, text: str) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO messages (sent_at, role, text) VALUES (?, ?, ?)",
                (now(), role, text),
            )

    def recent_messages(self) -> list[tuple[str, str, str]]:
        """The last 20 to 40 messages, oldest first.

        The starting point moves in jumps of 20, not one at a time. That keeps
        the start of the conversation identical between messages, so Claude
        can reuse its cached copy, which is much cheaper.
        """
        total = self.db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        skip = max(0, (total - 1) // 20 * 20 - 20)
        return self.db.execute(
            "SELECT sent_at, role, text FROM messages ORDER BY id LIMIT -1 OFFSET ?",
            (skip,),
        ).fetchall()

    def save_usage(
        self, model: str, tokens: tuple[int, int, int, int], cost_usd: float
    ) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO token_usage (used_at, model, input_tokens, cache_write,"
                " cache_read, output_tokens, cost_usd) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (now(), model, *tokens, cost_usd),
            )

    def spent_this_month(self) -> float:
        return self.db.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) FROM token_usage WHERE used_at LIKE ?",
            (now()[:7] + "%",),
        ).fetchone()[0]

    def get_setting(self, name: str, default: str = "") -> str:
        row = self.db.execute(
            "SELECT value FROM settings WHERE name = ?", (name,)
        ).fetchone()
        return row[0] if row else default

    def set_setting(self, name: str, value: str) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO settings (name, value) VALUES (?, ?)"
                " ON CONFLICT(name) DO UPDATE SET value = excluded.value",
                (name, value),
            )
