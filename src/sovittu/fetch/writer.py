"""Write an export-shaped zip that `sovittu audit` reads like a Slack export.

Used by `sovittu fetch` for Slack channels and GitHub repositories alike: one
folder per channel with one JSON file per day, plus `channels.json`,
`groups.json` and `users.json`. The zip is written owner-only to a temporary
file and moved into place only when everything succeeded; on any error it is
removed, so a half-written zip never sits next to a good one.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path


class ExportWriter:
    def __init__(self, out_path: Path):
        self.path = Path(out_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=self.path.name + ".", suffix=".tmp")
        self._tmp = Path(tmp)
        try:
            os.fchmod(fd, 0o600)
            self._file = os.fdopen(fd, "wb")
        except BaseException:
            os.close(fd)
            self._tmp.unlink(missing_ok=True)
            raise
        self._zip = zipfile.ZipFile(self._file, "w", zipfile.ZIP_DEFLATED)
        self._done = False
        self._lock = threading.Lock()  # sources are fetched at the same time
        self.names: set[str] = set()  # entries written, so a carried-over file never doubles one

    def __enter__(self) -> ExportWriter:
        return self

    def __exit__(self, exc_type, *exc) -> None:
        if not self._done:
            self.abort()

    def messages(self, folder: str, msgs: list[dict]) -> None:
        """One channel's messages, a file per UTC day, written now rather than held."""
        per_day: dict[str, list[dict]] = {}
        for m in msgs:
            day = datetime.fromtimestamp(float(m["ts"]), tz=timezone.utc).date().isoformat()
            per_day.setdefault(day, []).append(m)
        files = [
            (f"{folder}/{day}.json", json.dumps(day_msgs, ensure_ascii=False))
            for day, day_msgs in sorted(per_day.items())
        ]
        with self._lock:
            for name, data in files:
                self._zip.writestr(name, data)
                self.names.add(name)

    def file(self, name: str, data: bytes) -> None:
        with self._lock:
            self._zip.writestr(name, data)
            self.names.add(name)

    def finish(self, public: list[dict], private: list[dict], users: list[dict], about: dict | None = None) -> None:
        """`about`: what was fetched, for audit's defaults (written as sovittu.json)."""
        if about is not None:
            self._zip.writestr("sovittu.json", json.dumps({"written_by": "sovittu fetch", **about}, ensure_ascii=False))
        self._zip.writestr("channels.json", json.dumps(public, ensure_ascii=False))
        self._zip.writestr("groups.json", json.dumps(private, ensure_ascii=False))
        self._zip.writestr("users.json", json.dumps(users, ensure_ascii=False))
        self._zip.close()
        self._file.close()
        os.replace(self._tmp, self.path)
        self._done = True

    def abort(self) -> None:
        with self._lock:  # a source still running waits, then finds the zip closed
            with contextlib.suppress(Exception):
                self._zip.close()
            try:
                self._file.close()
            finally:
                self._tmp.unlink(missing_ok=True)
                self._done = True
