"""Small numeric/date helpers shared by the engines.

The engines were ported from the hub's browser calculators (JavaScript). JavaScript's
``Math.round`` rounds half towards +infinity while Python's ``round`` is banker's
rounding, so every place where the originals used ``Math.round`` goes through
:func:`js_round` to keep the two implementations bit-for-bit comparable.
"""

from __future__ import annotations

import math
from datetime import date

DAY_MS = 86_400_000


def js_round(value: float) -> int:
    """JavaScript ``Math.round`` semantics (half up)."""
    return int(math.floor(value + 0.5))


def floor10(value: float) -> int:
    return int(math.floor(value / 10.0) * 10)


def clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def parse_date_ms(text: str) -> int | None:
    """Parse ``YYYY-MM-DD`` into UTC epoch milliseconds (None when invalid)."""
    if not text or not isinstance(text, str):
        return None
    parts = text.strip().split("-")
    if len(parts) != 3:
        return None
    try:
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        dt = date(y, m, d)
    except (ValueError, TypeError):
        return None
    return (dt.toordinal() - date(1970, 1, 1).toordinal()) * DAY_MS


def add_days(ms: int, days: int) -> int:
    return ms + days * DAY_MS


def ms_to_date(ms: int) -> date:
    return date.fromordinal(date(1970, 1, 1).toordinal() + ms // DAY_MS)


def add_months_clamped(ms: int, months: int) -> int:
    d = ms_to_date(ms)
    total = d.year * 12 + (d.month - 1) + months
    ny, nm = divmod(total, 12)
    nm += 1
    # last day of the target month
    if nm == 12:
        last = 31
    else:
        last = (date(ny, nm + 1, 1) - date(ny, nm, 1)).days
    return (
        date(ny, nm, min(d.day, last)).toordinal() - date(1970, 1, 1).toordinal()
    ) * DAY_MS


def iso_date(ms: int) -> str:
    return ms_to_date(ms).isoformat()


def diff_days(a_ms: int, b_ms: int) -> int:
    return js_round((b_ms - a_ms) / DAY_MS)
