"""Due dates, read by code from the words of the message that made the promise.

The model never writes a date the report relies on: "by Friday" in a message
sent on Tuesday 3 March becomes Friday 6 March here, from the message's own
timestamp (UTC).
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta, timezone

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})
MONTHS["sept"] = 9
DAYS = {d.lower(): i for i, d in enumerate(calendar.day_name)}
DAYS.update({d.lower(): i for i, d in enumerate(calendar.day_abbr)})

_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
_MONTH_DAY = re.compile(
    r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(20\d\d))?",
    re.IGNORECASE,
)
_DAY_MONTH = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?("
    + "|".join(sorted(MONTHS, key=len, reverse=True))
    + r")\b\.?(?:,?\s+(20\d\d))?",
    re.IGNORECASE,
)
_WEEKDAY = re.compile(
    r"\b(?:by|on|before|until|next|this|due)\s+(" + "|".join(sorted(DAYS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
_TOMORROW = re.compile(r"\btomorrow\b", re.IGNORECASE)
_TODAY = re.compile(r"\b(?:today|tonight|eod|end of (?:the )?day)\b", re.IGNORECASE)
_EOW = re.compile(r"\b(?:eow|end of (?:the )?week|this week)\b", re.IGNORECASE)
_EOM = re.compile(r"\b(?:eom|end of (?:the )?month)\b", re.IGNORECASE)


def due(text: str, ts: str | float) -> str:
    """The first deadline the text names, as YYYY-MM-DD, or ""."""
    sent = datetime.fromtimestamp(float(ts), tz=timezone.utc).date()
    found: list[tuple[int, date]] = []  # (position in text, date)
    for m in _ISO.finditer(text):
        d = _safe(int(m[1]), int(m[2]), int(m[3]))
        if d:
            found.append((m.start(), d))
    for m in _MONTH_DAY.finditer(text):
        d = _month_day(MONTHS[m[1].lower()], int(m[2]), m[3], sent)
        if d:
            found.append((m.start(), d))
    for m in _DAY_MONTH.finditer(text):
        d = _month_day(MONTHS[m[2].lower()], int(m[1]), m[3], sent)
        if d:
            found.append((m.start(), d))
    for m in _WEEKDAY.finditer(text):
        ahead = (DAYS[m[1].lower()] - sent.weekday()) % 7 or 7
        found.append((m.start(), sent + timedelta(days=ahead)))
    for pat, f in (
        (_TOMORROW, lambda: sent + timedelta(days=1)),
        (_TODAY, lambda: sent),
        (_EOW, lambda: sent + timedelta(days=(4 - sent.weekday()) % 7)),
        (_EOM, lambda: sent.replace(day=calendar.monthrange(sent.year, sent.month)[1])),
    ):
        m = pat.search(text)
        if m:
            found.append((m.start(), f()))
    return min(found)[1].isoformat() if found else ""


def _month_day(month: int, day: int, year: str | None, sent: date) -> date | None:
    if year:
        return _safe(int(year), month, day)
    d = _safe(sent.year, month, day)
    if d and d < sent - timedelta(days=31):  # "Jan 5" written in December means next year
        d = _safe(sent.year + 1, month, day)
    return d


def _safe(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None
