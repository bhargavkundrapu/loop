"""Local SQLite storage for optional conversation history and practice progress."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SQLiteStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    glosses_json TEXT NOT NULL,
                    english_sentence TEXT NOT NULL,
                    direction TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS practice_logs (
                    id TEXT PRIMARY KEY,
                    sign_id TEXT NOT NULL,
                    gloss TEXT NOT NULL,
                    model_score REAL NOT NULL,
                    feedback_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def list_history(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, glosses_json, english_sentence, direction "
                "FROM conversations ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "createdAt": r["created_at"],
                "glosses": json.loads(r["glosses_json"]),
                "englishSentence": r["english_sentence"],
                "direction": r["direction"],
            }
            for r in rows
        ]

    def add_history(
        self, glosses: list[str], english_sentence: str, direction: str = "isl_to_english"
    ) -> dict[str, Any]:
        entry_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (id, created_at, glosses_json, english_sentence, direction) "
                "VALUES (?, ?, ?, ?, ?)",
                (entry_id, created_at, json.dumps(glosses), english_sentence, direction),
            )
            conn.commit()
        return {
            "id": entry_id,
            "createdAt": created_at,
            "glosses": glosses,
            "englishSentence": english_sentence,
            "direction": direction,
        }

    def delete_history(self, entry_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM conversations WHERE id = ?", (entry_id,))
            conn.commit()
            return cur.rowcount > 0

    def clear_history(self) -> int:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM conversations")
            conn.commit()
            return cur.rowcount

    def log_practice(
        self, sign_id: str, gloss: str, model_score: float, feedback: list[str]
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO practice_logs (id, sign_id, gloss, model_score, feedback_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    str(uuid.uuid4()),
                    sign_id,
                    gloss,
                    float(model_score),
                    json.dumps(feedback),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()

    def get_practice_summary(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT sign_id, gloss, COUNT(*) as attempts, MAX(model_score) as best_score, "
                "MAX(created_at) as last_practiced "
                "FROM practice_logs GROUP BY sign_id, gloss ORDER BY last_practiced DESC"
            ).fetchall()
        return [dict(r) for r in rows]
