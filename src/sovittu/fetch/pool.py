"""Shared pieces for fetching independent units (channels, repositories, teams) at the same time."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator


class Stopped(BaseException):
    """Raised in a worker once the fetch has stopped; a BaseException, so it is
    never mistaken for a unit's own error."""


class Gate:
    """One shared pause for every worker of a client.

    A rate limit answers one request but binds them all: when a worker is told to
    wait, the others wait too instead of sending requests that would be refused
    (and extend the penalty). `pause` is called by the worker that was refused;
    `wait` by every worker before it sends."""

    def __init__(self, sleep: Callable[[float], None], clock: Callable[[], float] = time.monotonic):
        self._sleep, self._clock = sleep, clock
        self._lock = threading.Lock()
        self._until = 0.0

    def pause(self, secs: float) -> None:
        """Hold every worker for `secs` (longer if another worker already holds them longer)."""
        with self._lock:
            now = self._clock()
            mine = now + secs
            self._until = max(self._until, mine)
            left = secs if self._until == mine else self._until - now  # exact when the pause is this worker's
        self._sleep(left)
        with self._lock:
            if self._until <= mine:  # nobody extended it meanwhile: the pause is over
                self._until = 0.0

    def wait(self) -> None:
        """Sleep until no pause holds. A pause another worker extended meanwhile is
        waited out too; a sleep that ends early (the fetch stopped) isn't repeated."""
        seen = None
        while True:
            with self._lock:
                until = self._until
                left = until - self._clock()
            if left <= 0 or until == seen:
                return
            seen = until
            self._sleep(left)


def in_order(fn: Callable, items: list, workers: int, name: str = "fetch") -> Iterator[tuple]:
    """(item, fn(item) or the exception it raised) for each item, in the order
    given, computed `workers` at a time on daemon threads: an interrupted fetch
    never waits for them at exit. Closing the iterator early stops workers from
    starting further items."""
    results: list = [None] * len(items)
    ready: list = [threading.Event() for _ in items]
    lock = threading.Lock()
    nxt = iter(range(len(items)))
    cancelled = threading.Event()
    # Run-ahead bound: a unit holds a permit from its start until the reader takes its
    # result, so a slow first unit can't let the rest pile up in memory.
    permits = threading.Semaphore(2 * workers)

    def work():
        while True:
            permits.acquire()
            if cancelled.is_set():
                return
            with lock:
                k = next(nxt, None)
            if k is None:
                return
            try:
                results[k] = fn(items[k])
            except BaseException as e:  # handed to the reader, in order
                results[k] = e
            ready[k].set()

    n = min(workers, len(items))
    for _ in range(n):
        threading.Thread(target=work, name=name, daemon=True).start()
    try:
        for k, item in enumerate(items):
            ready[k].wait()
            got, results[k] = results[k], None  # the reader owns it now
            ready[k] = None
            permits.release()
            yield item, got
    finally:
        cancelled.set()
        if n:
            permits.release(n)  # wake workers waiting for a permit; they see `cancelled` and leave
