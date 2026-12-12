
"""Manage persistent factual context for Retail Agent conversations."""

import json
import re
from pathlib import Path
from typing import Any


# Store .context.json in the project root, alongside pyproject.toml.
STORE = Path(__file__).resolve().parent.parent / ".context.json"

# Maximum estimated tokens retained for one chat.
MAX_CONTEXT_TOKENS = 2000

# Approximate token estimation: one token per four characters.
CHARS_PER_TOKEN = 4

# Allowed fact categories.
ALLOWED_CATEGORIES = {
    "reporting_period",
    "filter",
    "metric_definition",
    "query_result",
    "finding",
    "business_context",
}


class ContextNotOwner(Exception):
    """Raised when a user attempts to access another user's context."""


def load_context() -> dict[str, dict[str, Any]]:
    """Load saved conversation context."""

    if not STORE.exists():
        return {}

    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))

        if not isinstance(data, dict):
            raise ValueError("Context file must contain a JSON object.")

        return data

    except (json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(
            f"Context file is invalid: {STORE}"
        ) from exc


def estimate_tokens(facts: list[dict[str, Any]]) -> int:
    """Estimate the token count of a list of facts."""

    serialized = json.dumps(
        facts,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return (len(serialized) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN


def get_context(
    chat_id: str,
    user: str,
) -> list[dict[str, Any]]:
    """Return saved facts for a chat after verifying ownership."""

    contexts = load_context()
    saved = contexts.get(chat_id)

    if not saved:
        return []

    if saved.get("user") != user:
        raise ContextNotOwner(chat_id)

    facts = saved.get("facts", [])

    if not isinstance(facts, list):
        raise RuntimeError(
            f"Saved facts for chat '{chat_id}' have an invalid format."
        )

    return facts


def make_query_fact(
    rows: list[dict[str, Any]],
) -> dict[str, str] | None:
    """
    Convert the final PII-masked query result into a context fact.

    This function must receive rows only after the PII masking hook
    has successfully processed the query result.
    """

    if not isinstance(rows, list) or not rows:
        return None

    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("Query results must contain dictionaries.")

    content = json.dumps(
        {
            "row_count": len(rows),
            "results": rows,
        },
        ensure_ascii=False,
        default=str,
    )

    # Reject results containing an unmasked email address.
    if re.search(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        content,
        flags=re.IGNORECASE,
    ):
        raise ValueError(
            "Query result contains an unmasked email address."
        )

    return {
        "category": "query_result",
        "key": "final_query_result",
        "content": content,
    }


def trim_context(
    facts: list[dict[str, Any]],
    max_tokens: int = MAX_CONTEXT_TOKENS,
) -> list[dict[str, Any]]:
    """
    Keep the most recent facts within the configured token limit.

    Facts are considered newest-first. Older facts are discarded
    when the context exceeds the limit.
    """

    if max_tokens <= 0:
        return []

    retained = []
    current_tokens = 0

    for fact in reversed(facts):
        fact_tokens = estimate_tokens([fact])

        if fact_tokens > max_tokens:
            continue

        if current_tokens + fact_tokens > max_tokens:
            continue

        retained.append(fact)
        current_tokens += fact_tokens

    # Restore chronological order.
    retained.reverse()

    return retained


def update_facts(
    existing_facts: list[dict[str, Any]],
    new_facts: list[dict[str, Any]],
    max_tokens: int = MAX_CONTEXT_TOKENS,
) -> list[dict[str, Any]]:
    """
    Add new facts, replace matching facts, and enforce the token limit.

    Facts with the same category and key are treated as updates
    to the same piece of context.
    """

    updated = list(existing_facts)

    for fact in new_facts:
        if not isinstance(fact, dict):
            raise ValueError("Every fact must be a dictionary.")

        category = fact.get("category")
        key = fact.get("key")
        content = fact.get("content")

        if category not in ALLOWED_CATEGORIES:
            raise ValueError(
                f"Unsupported fact category: {category}"
            )

        if not isinstance(key, str) or not key.strip():
            raise ValueError("Every fact must have a non-empty key.")

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Every fact must have non-empty content.")

        cleaned_fact = {
            "category": category,
            "key": key.strip(),
            "content": content.strip(),
        }

        # Remove the previous version of this fact.
        updated = [
            old_fact
            for old_fact in updated
            if not (
                old_fact.get("category") == category
                and old_fact.get("key") == key.strip()
            )
        ]

        # Append the updated fact as the newest version.
        updated.append(cleaned_fact)

    return trim_context(updated, max_tokens)


def save_context(
    chat_id: str,
    user: str,
    facts: list[dict[str, Any]],
    max_tokens: int = MAX_CONTEXT_TOKENS,
) -> None:
    """Save conversation facts without changing session metadata."""

    if not chat_id or not user:
        raise ValueError("Chat ID and user are required.")

    trimmed_facts = trim_context(facts, max_tokens)

    contexts = load_context()
    existing = contexts.get(chat_id)

    # Prevent one user from overwriting another user's context.
    if existing and existing.get("user") != user:
        raise ContextNotOwner(chat_id)

    contexts[chat_id] = {
        "user": user,
        "facts": trimmed_facts,
        "estimated_tokens": estimate_tokens(trimmed_facts),
    }

    temporary_file = STORE.with_suffix(".json.tmp")

    temporary_file.write_text(
        json.dumps(contexts, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    temporary_file.replace(STORE)
