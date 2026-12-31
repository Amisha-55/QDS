"""
Storage for the web chat relay.

Browsers keep the chat history. The server only stores messages that have not
been delivered yet, plus the IDs of accepted messages so none is relayed twice.
"""

import os
import sqlite3
import time
from typing import Dict, List, Optional, Tuple

DEFAULT_DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "chat_data", "chat.sqlite3")
)
RETENTION_SECONDS = 30 * 24 * 3600


class ChatStore:
    """SQLite-backed queue of undelivered messages."""

    def __init__(self, path: Optional[str] = None) -> None:
        path = path or os.getenv("QDS_CHAT_DB", DEFAULT_DB_PATH)
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        # Used only from the event loop thread, which may differ from this one
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS accepted (
                id TEXT PRIMARY KEY, sender TEXT NOT NULL,
                recipient TEXT NOT NULL, created REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pending (
                seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL,
                recipient TEXT NOT NULL, envelope TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS pending_recipient ON pending (recipient);
            """
        )
        cutoff = time.time() - RETENTION_SECONDS
        with self._db:
            self._db.execute(
                "DELETE FROM pending WHERE id IN (SELECT id FROM accepted WHERE created < ?)", (cutoff,)
            )
            self._db.execute("DELETE FROM accepted WHERE created < ?", (cutoff,))

    def sender_of(self, message_id: str) -> Optional[str]:
        row = self._db.execute("SELECT sender FROM accepted WHERE id = ?", (message_id,)).fetchone()
        return row[0] if row else None

    def add(self, message_id: str, sender: str, recipient: str, envelope: str) -> bool:
        """Queue a message. Returns False if its ID was already accepted."""
        try:
            with self._db:
                self._db.execute(
                    "INSERT INTO accepted VALUES (?, ?, ?, ?)", (message_id, sender, recipient, time.time())
                )
                self._db.execute(
                    "INSERT INTO pending (id, recipient, envelope) VALUES (?, ?, ?)",
                    (message_id, recipient, envelope),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def pending_for(self, recipient: str) -> List[str]:
        rows = self._db.execute(
            "SELECT envelope FROM pending WHERE recipient = ? ORDER BY seq", (recipient,)
        )
        return [row[0] for row in rows]

    def pending_count(self, recipient: str) -> int:
        return self._db.execute(
            "SELECT COUNT(*) FROM pending WHERE recipient = ?", (recipient,)
        ).fetchone()[0]

    def mark_delivered(self, message_id: str, recipient: str) -> Optional[str]:
        """Drop a message its recipient has saved. Returns the sender, if it was pending."""
        with self._db:
            removed = self._db.execute(
                "DELETE FROM pending WHERE id = ? AND recipient = ?", (message_id, recipient)
            ).rowcount
        return self.sender_of(message_id) if removed else None

    def statuses(self, sender: str, message_ids: List[str]) -> Dict[str, str]:
        """Report 'sent', 'delivered' or 'unknown' for the sender's own messages."""
        result = {}
        for message_id in message_ids:
            row: Optional[Tuple] = self._db.execute(
                "SELECT p.id FROM accepted a LEFT JOIN pending p ON p.id = a.id "
                "WHERE a.id = ? AND a.sender = ?",
                (message_id, sender),
            ).fetchone()
            result[message_id] = "unknown" if row is None else ("sent" if row[0] else "delivered")
        return result

    def close(self) -> None:
        self._db.close()
