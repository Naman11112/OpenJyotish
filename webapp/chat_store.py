"""Conversation memory for the OpenJyotish chat edition.

Conversations live in a small SQLite database (default
``~/.openjyotish/chat.sqlite3``; override with ``OPENJYOTISH_CHAT_DB``).
Each browser receives an unguessable client identifier stored in
``localStorage`` and sent as ``X-OJ-Client``; the server stores only its hash
and scopes every conversation lookup to that hash so one browser cannot read
another browser's history.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

MAX_CONVERSATIONS_PER_CLIENT = 100
MAX_MESSAGES_PER_CONVERSATION = 400
MAX_TITLE_CHARS = 80
MESSAGE_PRUNE_BATCH = 2

CLIENT_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
DEFAULT_DB_FILENAME = "chat.sqlite3"


class ConversationNotFound(Exception):
    """Raised when a conversation does not exist for the requesting client."""


class ChatLimitError(Exception):
    """Raised when a client exceeds a bounded storage limit."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def client_scope(raw_client: Optional[str]) -> str:
    """Return a non-reversible scope key for an optional ``X-OJ-Client``.

    Requests without the header use a shared anonymous scope (handy for curl
    and API exploration). Browser clients always send a random identifier.
    """
    if raw_client is None:
        return "anonymous"
    value = raw_client.strip()
    if not CLIENT_RE.match(value):
        raise ValueError("invalid client identifier")
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:40]


def _default_db_path() -> Path:
    override = os.environ.get("OPENJYOTISH_CHAT_DB")
    if override:
        return Path(override).expanduser()
    home = os.environ.get("HOME")
    base = Path(home) if home else Path.home()
    return base / ".openjyotish" / DEFAULT_DB_FILENAME


def _decode_json(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default


class ConversationStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._ensure_schema()

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _ensure_schema(self) -> None:
        with self._lock, self._db() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    client_hash TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    profile_json TEXT,
                    remember_details INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    meta_json TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_conv_client
                    ON conversations(client_hash, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_msg_conv
                    ON messages(conversation_id, created_at);
                """
            )

    # ------------------------------------------------------------------
    # Conversations
    # ------------------------------------------------------------------

    def create_conversation(
        self, client_hash: str, title: str, profile: Optional[Dict[str, Any]] = None,
        remember_details: bool = False,
    ) -> str:
        now = utc_now()
        conv_id = str(uuid.uuid4())
        clean_title = _clean_title(title)
        with self._lock, self._db() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM conversations WHERE client_hash = ?",
                (client_hash,),
            ).fetchone()[0]
            if count >= MAX_CONVERSATIONS_PER_CLIENT:
                raise ChatLimitError("Too many saved conversations; delete one and try again.")
            conn.execute(
                """
                INSERT INTO conversations
                    (id, client_hash, title, created_at, updated_at, profile_json, remember_details)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conv_id,
                    client_hash,
                    clean_title,
                    now,
                    now,
                    json.dumps(profile) if profile else None,
                    1 if (profile and remember_details) else 0,
                ),
            )
        return conv_id

    def _fetch_conversation(
        self, conn: sqlite3.Connection, conv_id: str, client_hash: str
    ) -> Optional[sqlite3.Row]:
        return conn.execute(
            "SELECT * FROM conversations WHERE id = ? AND client_hash = ?",
            (conv_id, client_hash),
        ).fetchone()

    def conversation_exists(self, conv_id: str, client_hash: str) -> bool:
        with self._lock, self._db() as conn:
            return self._fetch_conversation(conn, conv_id, client_hash) is not None

    def get_conversation(
        self, conv_id: str, client_hash: str, include_messages: bool = True
    ) -> Optional[Dict[str, Any]]:
        with self._lock, self._db() as conn:
            row = self._fetch_conversation(conn, conv_id, client_hash)
            if row is None:
                return None
            profile = _decode_json(row["profile_json"], None)
            data: Dict[str, Any] = {
                "id": row["id"],
                "title": row["title"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "remember_details": bool(row["remember_details"]) and bool(profile),
            }
            if not include_messages:
                return data
            rows = conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at, rowid",
                (conv_id,),
            ).fetchall()
            data["messages"] = [self._message_from_row(m) for m in rows]
            data["profile"] = profile if row["remember_details"] else None
            return data

    def list_conversations(self, client_hash: str) -> List[Dict[str, Any]]:
        with self._lock, self._db() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at, c.remember_details,
                       c.profile_json,
                       (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id)
                           AS message_count,
                       (SELECT m.content FROM messages m WHERE m.conversation_id = c.id
                         ORDER BY m.created_at DESC, m.rowid DESC LIMIT 1) AS preview
                FROM conversations c
                WHERE c.client_hash = ?
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                (client_hash, MAX_CONVERSATIONS_PER_CLIENT),
            ).fetchall()
            return [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "remember_details": bool(row["remember_details"])
                    and bool(row["profile_json"]),
                    "message_count": int(row["message_count"] or 0),
                    "preview": _clean_preview(row["preview"]),
                }
                for row in rows
            ]

    def rename_conversation(self, conv_id: str, client_hash: str, title: str) -> bool:
        clean_title = _clean_title(title)
        with self._lock, self._db() as conn:
            cursor = conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ? AND client_hash = ?",
                (clean_title, utc_now(), conv_id, client_hash),
            )
            return cursor.rowcount > 0

    def delete_conversation(self, conv_id: str, client_hash: str) -> bool:
        with self._lock, self._db() as conn:
            cursor = conn.execute(
                "DELETE FROM conversations WHERE id = ? AND client_hash = ?",
                (conv_id, client_hash),
            )
            return cursor.rowcount > 0

    def clear_conversations(self, client_hash: str) -> int:
        with self._lock, self._db() as conn:
            cursor = conn.execute(
                "DELETE FROM conversations WHERE client_hash = ?",
                (client_hash,),
            )
            return int(cursor.rowcount)

    # ------------------------------------------------------------------
    # Birth-detail profile (consent gated)
    # ------------------------------------------------------------------

    def get_profile(self, conv_id: str, client_hash: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._db() as conn:
            row = self._fetch_conversation(conn, conv_id, client_hash)
            if row is None or not row["remember_details"]:
                return None
            profile = _decode_json(row["profile_json"], None)
            return profile if isinstance(profile, dict) else None

    def set_profile(self, conv_id: str, client_hash: str, profile: Dict[str, Any]) -> bool:
        with self._lock, self._db() as conn:
            cursor = conn.execute(
                """
                UPDATE conversations
                SET profile_json = ?, remember_details = 1, updated_at = ?
                WHERE id = ? AND client_hash = ?
                """,
                (json.dumps(profile, ensure_ascii=False), utc_now(), conv_id, client_hash),
            )
            return cursor.rowcount > 0

    def forget_profile(self, conv_id: str, client_hash: str) -> bool:
        with self._lock, self._db() as conn:
            cursor = conn.execute(
                """
                UPDATE conversations
                SET profile_json = NULL, remember_details = 0, updated_at = ?
                WHERE id = ? AND client_hash = ?
                """,
                (utc_now(), conv_id, client_hash),
            )
            return cursor.rowcount > 0

    def touch(self, conv_id: str, client_hash: str) -> None:
        with self._lock, self._db() as conn:
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ? AND client_hash = ?",
                (utc_now(), conv_id, client_hash),
            )

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    def last_user_message(self, conv_id: str, client_hash: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._db() as conn:
            if self._fetch_conversation(conn, conv_id, client_hash) is None:
                return None
            row = conn.execute(
                """
                SELECT * FROM messages
                WHERE conversation_id = ? AND role = 'user'
                ORDER BY created_at DESC, rowid DESC LIMIT 1
                """,
                (conv_id,),
            ).fetchone()
            return self._message_from_row(row) if row is not None else None

    def drop_trailing_assistant(self, conv_id: str, client_hash: str) -> int:
        """Remove assistant replies after the last user turn (for regenerate)."""
        with self._lock, self._db() as conn:
            if self._fetch_conversation(conn, conv_id, client_hash) is None:
                return 0
            cursor = conn.execute(
                """
                DELETE FROM messages
                WHERE conversation_id = ? AND role = 'assistant'
                  AND rowid > COALESCE((
                      SELECT MAX(rowid) FROM messages
                      WHERE conversation_id = ? AND role = 'user'
                  ), 0)
                """,
                (conv_id, conv_id),
            )
            return int(cursor.rowcount)

    def append_message(
        self, conv_id: str, client_hash: str, role: str, content: str,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = utc_now()
        msg_id = str(uuid.uuid4())
        meta_json = json.dumps(meta, ensure_ascii=False) if meta else None
        with self._lock, self._db() as conn:
            row = self._fetch_conversation(conn, conv_id, client_hash)
            if row is None:
                raise ConversationNotFound(conv_id)
            conn.execute(
                """
                INSERT INTO messages (id, conversation_id, role, content, meta_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (msg_id, conv_id, role, content, meta_json, now),
            )
            count = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE conversation_id = ?",
                (conv_id,),
            ).fetchone()[0]
            if count > MAX_MESSAGES_PER_CONVERSATION:
                excess = count - MAX_MESSAGES_PER_CONVERSATION
                trim = max(excess, MESSAGE_PRUNE_BATCH)
                conn.execute(
                    """
                    DELETE FROM messages WHERE rowid IN (
                        SELECT rowid FROM messages WHERE conversation_id = ?
                        ORDER BY created_at, rowid LIMIT ?
                    )
                    """,
                    (conv_id, trim),
                )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conv_id),
            )
        result: Dict[str, Any] = {
            "id": msg_id,
            "role": role,
            "content": content,
            "created_at": now,
        }
        if meta:
            result.update(_public_meta(meta))
        return result

    def _message_from_row(self, row: sqlite3.Row) -> Dict[str, Any]:
        meta = _decode_json(row["meta_json"], {})
        message: Dict[str, Any] = {
            "id": row["id"],
            "role": row["role"],
            "content": row["content"],
            "created_at": row["created_at"],
        }
        message.update(_public_meta(meta if isinstance(meta, dict) else {}))
        return message


def _public_meta(meta: Dict[str, Any]) -> Dict[str, Any]:
    allowed = (
        "intent", "engine", "lang", "explanation", "suggestions",
        "needs_details", "chart", "charts", "redacted", "remembered",
    )
    return {key: meta[key] for key in allowed if key in meta}


def _clean_title(value: str) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    text = "".join(ch for ch in text if ch.isprintable())
    if not text:
        text = "New chat"
    return text[:MAX_TITLE_CHARS]


def _clean_preview(value: Optional[str]) -> str:
    if not value:
        return ""
    text = re.sub(r"\s+", " ", value).strip()
    return text[:120]


# ---------------------------------------------------------------------------
# Store registry (env-aware so tests and deployments can isolate storage)
# ---------------------------------------------------------------------------

_STORES: Dict[str, ConversationStore] = {}
_STORES_LOCK = threading.Lock()


def get_store() -> ConversationStore:
    path = _default_db_path().resolve()
    key = str(path)
    with _STORES_LOCK:
        store = _STORES.get(key)
        if store is None:
            store = ConversationStore(path)
            _STORES[key] = store
        return store


def reset_store_cache() -> None:
    """Clear cached store handles (used by tests after changing the path)."""
    with _STORES_LOCK:
        _STORES.clear()
