"""Persistent, application-scoped Codex thread mappings."""

import sqlite3
from pathlib import Path


class ConversationStore:
    def __init__(self, path: Path) -> None:
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.execute(
            """CREATE TABLE IF NOT EXISTS conversations (
                application_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                thread_id TEXT NOT NULL,
                PRIMARY KEY (application_id, conversation_id)
            )"""
        )
        self._connection.commit()

    def get(self, application_id: str, conversation_id: str) -> str | None:
        row = self._connection.execute(
            "SELECT thread_id FROM conversations WHERE application_id = ? AND conversation_id = ?",
            (application_id, conversation_id),
        ).fetchone()
        return row[0] if row else None

    def put(self, application_id: str, conversation_id: str, thread_id: str) -> None:
        self._connection.execute(
            "INSERT OR REPLACE INTO conversations(application_id, conversation_id, thread_id) VALUES (?, ?, ?)",
            (application_id, conversation_id, thread_id),
        )
        self._connection.commit()
