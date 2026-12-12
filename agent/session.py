
import json
from pathlib import Path
from typing import Any


# Store .session.json in the project root, alongside pyproject.toml.
STORE = Path(__file__).resolve().parent.parent / ".session.json"


class NotOwner(Exception):
    """Raised when a user attempts to access another user's chat."""


def load() -> dict[str, dict[str, Any]]:
    """Load saved session metadata."""
    if not STORE.exists():
        return {}

    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Session metadata file is invalid: {STORE}"
        ) from exc


def save(
    chat_id: str,
    user: str,
    session_id: str,
    spent: float,
) -> None:
    """Save or update session metadata for a chat."""
    sessions = load()

    sessions[chat_id] = {
        "user": user,
        "session_id": session_id,
        "spent": spent,
    }

    temporary_file = STORE.with_suffix(".json.tmp")
    temporary_file.write_text(
        json.dumps(sessions, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(STORE)


def lookup(chat_id: str, user: str) -> tuple[str | None, float]:
    """Return the session ID and accumulated cost, or a fresh start."""
    saved = load().get(chat_id)

    if not saved:
        return None, 0.0

    if saved["user"] != user:
        raise NotOwner(chat_id)

    return saved["session_id"], float(saved["spent"])
