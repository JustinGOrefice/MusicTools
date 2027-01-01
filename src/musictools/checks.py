"""Checks on the values the library is given, so that each says what is wrong the same way."""

import math
import numbers


def check_int(value: int, what: str) -> int:
    """Refuse anything but an int, bools included, naming the value as `what`."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, not {value!r}")
    return value


def check_within(value: int, what: str, low: int, high: int | None = None) -> int:
    """Refuse anything but an int from `low` to `high`, or with no `high`, any above."""
    check_int(value, what)
    if value < low or (high is not None and value > high):
        limits = f"from {low} to {high}" if high is not None else f"at least {low}"
        raise ValueError(f"{what} must be {limits}, not {value}")
    return value


def check_share(value: float, what: str, *, zero: bool = True) -> None:
    """Check that a setting is a number from 0 to 1, or above 0 when `zero` is false."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{what} must be a number from 0 to 1, not {value!r}")
    if not math.isfinite(value) or not 0 <= value <= 1 or (value == 0 and not zero):
        limits = "from 0 to 1" if zero else "more than 0 and at most 1"
        raise ValueError(f"{what} must be {limits}, not {value}")
