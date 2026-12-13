"""Words for numbers, days and durations in what the commands print."""

from __future__ import annotations

import time
from datetime import date


def people(n: int) -> str:
    return f"{n:,} {'person' if n == 1 else 'people'}"


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def day_words(d: date) -> str:
    return f"{d:%b} {d.day}, {d.year}"


def duration(seconds: float) -> str:
    s = round(seconds)
    return f"{s // 60}m {s % 60:02d}s" if s >= 60 else f"{s}s"


def elapsed(start: float) -> str:
    return duration(time.monotonic() - start)


class Stages:
    """A stopwatch for the audit's steps: each lap is printed on its step's line
    and kept, so the run can be recorded. Given the models the run asks, each lap
    also keeps what they used since the last one (`usage`, in step order)."""

    USAGE = ("calls", "input_tokens", "output_tokens", "cache_read_tokens")

    def __init__(self, models=()) -> None:
        self.start = self._last = time.monotonic()
        self.laps: list[tuple[str, float]] = []
        self.usage: list[dict[str, int]] = []
        self._models = list({id(m): m for m in models if m is not None}.values())
        self._seen = self._used()

    def _used(self) -> dict[str, int]:
        return {f: sum(getattr(m.usage, f, 0) for m in self._models) for f in self.USAGE}

    def lap(self, name: str) -> str:
        """Close the step called `name`; returns " · 1m 05s" for its line."""
        now = time.monotonic()
        seconds = now - self._last
        self._last = now
        self.laps.append((name, round(seconds, 1)))
        used = self._used()
        self.usage.append({f: used[f] - self._seen[f] for f in self.USAGE})
        self._seen = used
        return f" · {duration(seconds)}"

    def total(self) -> float:
        return round(time.monotonic() - self.start, 1)
