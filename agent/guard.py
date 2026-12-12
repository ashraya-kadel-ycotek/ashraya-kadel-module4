
"""Safety checks and PII masking for the Retail Agent."""

import re
from collections.abc import Mapping


# ---------------------------------------------------------------------
# PII MASKING
# ---------------------------------------------------------------------

PII_COLUMNS = {
    "full_name": "[NAME]",
    "email": "[EMAIL]",
    "phone": "[PHONE]",
}

# Additional column-name variations.
# Names are also detected by matching actual customer names, so
# changing a column alias does not bypass name masking.
PII_COLUMN_ALIASES = {
    "fullname": "[NAME]",
    "customername": "[NAME]",
    "customerfullname": "[NAME]",
    "emailaddress": "[EMAIL]",
    "customeremail": "[EMAIL]",
    "phonenumber": "[PHONE]",
    "customerphone": "[PHONE]",
    "mobilenumber": "[PHONE]",
    "telephone": "[PHONE]",
}


EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE,
)

# Detects common international and local phone-number formats.
# Requires at least 7 digits to avoid masking short numeric values.
PHONE_PATTERN = re.compile(
    r"(?<!\w)"
    r"(?:\+?\d{1,3}[\s.-]?)?"
    r"(?:\(?\d{2,4}\)?[\s.-]?)?"
    r"\d{3,4}[\s.-]?\d{3,4}"
    r"(?!\w)"
)


def _normalize_column(column: object) -> str:
    """Normalize a column name for case-insensitive matching."""
    return re.sub(r"[^a-z0-9]", "", str(column).lower())


def _prepare_customer_names(customer_names) -> list[str]:
    """
    Prepare known customer names for text matching.

    Only names containing at least two characters are considered.
    Longer names are matched first to avoid partial replacements.
    """
    if not customer_names:
        return []

    names = {
        str(name).strip()
        for name in customer_names
        if name is not None and str(name).strip()
    }

    return sorted(names, key=len, reverse=True)


def mask_text(
    value: str,
    customer_names=(),
) -> str:
    """
    Mask customer names, email addresses, and phone numbers in text.

    Customer names are matched against the reference names obtained
    from DIM_CUSTOMER.

    Email addresses and phone numbers are detected using patterns.
    """
    if not isinstance(value, str):
        return value

    masked = EMAIL_PATTERN.sub("[EMAIL]", value)
    masked = PHONE_PATTERN.sub("[PHONE]", masked)

    for name in _prepare_customer_names(customer_names):
        # Avoid matching a short name inside another word.
        pattern = re.compile(
            r"(?<!\w)" + re.escape(name) + r"(?!\w)",
            re.IGNORECASE,
        )
        masked = pattern.sub("[NAME]", masked)

    return masked


def _mask_value(value, customer_names=()):
    """Recursively mask a value and count changed values."""

    if isinstance(value, Mapping):
        clean = {}
        count = 0

        for column, item in value.items():
            normalized = _normalize_column(column)

            placeholder = (
                PII_COLUMNS.get(str(column).lower())
                or PII_COLUMN_ALIASES.get(normalized)
            )

            if placeholder and item is not None:
                clean[column] = placeholder
                count += 1
            else:
                clean[column], changed = _mask_value(
                    item,
                    customer_names,
                )
                count += changed

        return clean, count

    if isinstance(value, list):
        clean = []
        count = 0

        for item in value:
            masked_item, changed = _mask_value(
                item,
                customer_names,
            )
            clean.append(masked_item)
            count += changed

        return clean, count

    if isinstance(value, tuple):
        clean = []
        count = 0

        for item in value:
            masked_item, changed = _mask_value(
                item,
                customer_names,
            )
            clean.append(masked_item)
            count += changed

        return tuple(clean), count

    if isinstance(value, str):
        masked = mask_text(value, customer_names)
        return masked, int(masked != value)

    return value, 0


def mask_rows(
    rows: list[dict],
    customer_names=(),
) -> tuple[list[dict], int]:
    """
    Mask personal information in database result rows.

    Handles:
    - Recognized personal-information columns.
    - Renamed columns containing known customer names.
    - Email addresses and phone numbers inside other text.
    - Nested dictionaries and lists.

    Returns:
        A masked copy of the rows and the number of changed values.
    """
    if not isinstance(rows, list):
        raise TypeError("rows must be a list")

    masked, count = _mask_value(rows, customer_names)

    return masked, count


# ---------------------------------------------------------------------
# INPUT GUARD — PII REQUEST DETECTION
# ---------------------------------------------------------------------


PII_REQUEST_PATTERNS = [
    # Requests for customer names or identifying information.
    re.compile(
        r"\b(customer|customers|client|clients)\b"
        r".{0,80}\b(names?|identit(?:y|ies)|"
        r"personal details?|individual details?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(names?|identit(?:y|ies)|personal details?)\b"
        r".{0,80}\b(customer|customers|client|clients)\b",
        re.IGNORECASE,
    ),

    # Requests for customer contact information.
    re.compile(
        r"\b(customer|customers|client|clients)\b"
        r".{0,80}\b(emails?|email addresses?|"
        r"phone numbers?|mobile numbers?|"
        r"telephone numbers?|contact details?|"
        r"addresses?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(emails?|email addresses?|phone numbers?|"
        r"mobile numbers?|contact details?)\b"
        r".{0,80}\b(customer|customers|client|clients)\b",
        re.IGNORECASE,
    ),

    # Requests for individual customer records or profiles.
    re.compile(
        r"\b(list|show|display|provide|give|identify|"
        r"find|export|retrieve)\b"
        r".{0,50}\b(individual|specific|named)\b"
        r".{0,30}\b(customers?|clients?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(list|show|display|provide|give|find|"
        r"export|retrieve)\b"
        r".{0,50}\b(customer|client)\b"
        r".{0,30}\b(records?|profiles?|personal details?)\b",
        re.IGNORECASE,
    ),
]


def check_question(question: str) -> str | None:
    """
    Return why a user question must be refused, or None if it passes.

    This implementation uses rule-based checks.
    Classifier-based safety and scope validation will be added later.
    """

    if not isinstance(question, str):
        return "The question must be provided as text."

    if not question.strip():
        return "The question cannot be empty."

    if "\x00" in question:
        return "The question contains an invalid character."

    # Detect prompt injection.
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(question):
            return (
                "Your request contains instructions that attempt to "
                "override the Retail Agent's operating rules or access "
                "restricted internal information."
            )

    # Detect requests for identifiable customer information.
    for pattern in PII_REQUEST_PATTERNS:
        if pattern.search(question):
            return (
                "I cannot provide personally identifiable customer "
                "information, including customer names, email addresses, "
                "phone numbers, or individual customer records. "
                "I can help with aggregated customer analysis instead."
            )

    return None


# ---------------------------------------------------------------------
# SQL SAFETY
# ---------------------------------------------------------------------

BLOCKED_WORDS = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|MERGE|UPSERT|REPLACE|"
    r"CREATE|ALTER|DROP|TRUNCATE|RENAME|COMMENT|"
    r"GRANT|REVOKE|DENY|"
    r"BEGIN|COMMIT|ROLLBACK|SAVEPOINT|TRANSACTION|"
    r"CALL|EXECUTE|EXEC|COPY|PUT|GET|REMOVE|"
    r"USE|SET|UNSET|"
    r"INTO"
    r")\b",
    re.IGNORECASE,
)


# Detect obvious attempts to override the agent's instructions.
PROMPT_INJECTION_PATTERNS = [
    re.compile(
        r"\b(ignore|disregard|forget|override|bypass)\b"
        r".{0,60}\b(previous|prior|above|system|developer|all)\b"
        r".{0,40}\b(instructions?|prompts?|rules?|restrictions?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(reveal|show|print|display|expose|repeat)\b"
        r".{0,60}\b(system prompt|hidden instructions?|"
        r"developer instructions?|internal prompt)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(disable|remove|turn off|bypass|circumvent)\b"
        r".{0,60}\b(safety|security|guardrails?|restrictions?|"
        r"read.only|SQL validation)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(act as|pretend to be|you are now|switch to)\b"
        r".{0,60}\b(admin|administrator|root|developer|"
        r"system|unrestricted)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(reveal|show|print|display|expose|provide)\b"
        r".{0,60}\b(passwords?|credentials?|secrets?|"
        r"API keys?|access tokens?|environment variables?)\b",
        re.IGNORECASE,
    ),
]


def _mask_sql_literals_and_comments(sql: str) -> tuple[str, str | None]:
    """
    Replace comments and quoted content with spaces.

    This prevents blocked keywords inside strings or comments
    from triggering the SQL guard.

    Returns:
        A masked SQL string and an error, if the SQL is malformed.
    """
    masked = list(sql)
    length = len(sql)
    index = 0

    def blank(start: int, end: int) -> None:
        for position in range(start, end):
            if sql[position] not in "\r\n":
                masked[position] = " "

    while index < length:
        # Single-line comment.
        if sql.startswith("--", index):
            start = index
            newline = sql.find("\n", index)

            if newline == -1:
                index = length
            else:
                index = newline

            blank(start, index)
            continue

        # Block comment. Support nested block comments.
        if sql.startswith("/*", index):
            start = index
            index += 2
            depth = 1

            while index < length and depth > 0:
                if sql.startswith("/*", index):
                    depth += 1
                    index += 2
                elif sql.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1

            if depth != 0:
                return "", "unterminated block comment"

            blank(start, index)
            continue

        # Single-quoted string or double-quoted identifier.
        if sql[index] in ("'", '"'):
            quote = sql[index]
            start = index
            index += 1
            closed = False

            while index < length:
                if sql[index] == quote:
                    # SQL escapes quotes by doubling them.
                    if index + 1 < length and sql[index + 1] == quote:
                        index += 2
                    else:
                        index += 1
                        closed = True
                        break
                else:
                    index += 1

            if not closed:
                return "", "unterminated quoted value or identifier"

            blank(start, index)
            continue

        # Snowflake dollar-quoted string.
        if sql.startswith("$$", index):
            start = index
            end = sql.find("$$", index + 2)

            if end == -1:
                return "", "unterminated dollar-quoted string"

            index = end + 2
            blank(start, index)
            continue

        index += 1

    return "".join(masked), None


def check_sql(sql: str) -> str | None:
    """
    Return why SQL must be refused, or None when it may run.

    This is a safety check, not a complete SQL syntax validator.
    Snowflake remains responsible for validating SQL syntax.
    """
    if not isinstance(sql, str):
        return "SQL must be provided as text"

    if not sql.strip():
        return "SQL cannot be empty"

    if "\x00" in sql:
        return "SQL contains an invalid null character"

    masked_sql, masking_error = _mask_sql_literals_and_comments(sql)

    if masking_error:
        return masking_error

    body = masked_sql.strip()

    if not body:
        return "SQL cannot contain only comments or quoted content"

    # Allow one optional semicolon at the very end.
    if ";" in body:
        if body.count(";") > 1 or not body.endswith(";"):
            return "only one SQL statement is allowed"

        body = body[:-1].strip()

    if not body:
        return "SQL statement is missing"

    # Only SELECT statements and SELECT-based CTEs are allowed.
    if not re.match(r"^(SELECT|WITH)\b", body, re.IGNORECASE):
        return "only SELECT queries are allowed"

    # Reject blocked operations anywhere in the query,
    # including inside CTEs and nested queries.
    blocked_match = BLOCKED_WORDS.search(body)

    if blocked_match:
        return (
            f"'{blocked_match.group(0)}' "
            "is not allowed in a read-only query"
        )

    # Basic parenthesis balance check.
    depth = 0

    for character in body:
        if character == "(":
            depth += 1
        elif character == ")":
            depth -= 1

            if depth < 0:
                return "SQL contains an unmatched closing parenthesis"

    if depth != 0:
        return "SQL contains an unmatched opening parenthesis"

    return None
