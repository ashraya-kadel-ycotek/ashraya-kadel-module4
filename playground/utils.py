from collections.abc import Iterable
from typing import Any


def calculate_average(numbers: Iterable[float] | None) -> float:
    """Return the mean of numbers, or 0.0 when there are none."""
    numbers = list(numbers or [])
    if not numbers:
        return 0.0
    return sum(numbers) / len(numbers)


def get_user_name(user: Any) -> str:
    """Return the user's name in upper case, or "" when there is no usable name."""
    if not isinstance(user, dict):
        return ""
    name = user.get("name")
    if not isinstance(name, str):
        return ""
    return name.upper()
