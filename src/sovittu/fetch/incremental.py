"""Fetch only what changed since the last zip.

A zip from `sovittu fetch` records what was chosen (its `selection`) and the period.
When the next fetch makes the same choices from the same start date, only the days
from a little before the last zip's end are read again; every earlier day file,
image, person and channel is carried over from the last zip.

This holds because every source files a message under its own day: a new reply in
an old Slack thread, a new comment on an old pull request or Linear issue lands on
the day it was written. Edits to old messages are not seen; `--full` reads
everything again. Notion files a page under its last edit, so an edited page would
appear twice: Notion is always read in full (it is small).
"""

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from sovittu.fetch.writer import ExportWriter

# Days read again before the last zip's end: messages Slack or GitHub list late, and
# a margin for clocks and time zones.
OVERLAP_DAYS = 3
DAY_FILE = re.compile(r"^([^/]+)/(\d{4}-\d{2}-\d{2})\.json$")


def selection(args) -> dict:
    """What was chosen, in a form that compares equal for the same choices."""
    return {
        "channels": sorted(args.channels or []),
        "repos": sorted(args.repos or []),
        "linear": sorted(args.linear or []),
        "notion": sorted(args.notion or []),
        "exclude": sorted(args.exclude or []),
        "images": bool(args.images),
    }


@dataclass
class Previous:
    path: Path
    until: date
    cut: date  # days from here on are read again; earlier ones come from `path`


def previous(out: Path, args) -> Previous | None:
    """The last zip at `out`, when this fetch can build on it; None reads everything."""
    if getattr(args, "full", False) or not out.is_file():
        return None
    try:
        with zipfile.ZipFile(out) as z:
            about = json.loads(z.read("sovittu.json"))
        if not (
            isinstance(about, dict)
            and about.get("written_by") == "sovittu fetch"
            and about.get("selection") == selection(args)
            and about.get("since") == args.since.isoformat()
        ):
            return None
        if about.get("partial"):  # something couldn't be read last time: read it all, so no gap stays
            return None
        until = date.fromisoformat(about["until"])
    except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile):
        return None
    cut = min(max(args.since, until - timedelta(days=OVERLAP_DAYS)), args.until)
    if cut <= args.since:  # nothing to save: read it all
        return None
    return Previous(out, until, cut)


def read_json(prev: Previous, name: str, default):
    try:
        with zipfile.ZipFile(prev.path) as z:
            return json.loads(z.read(name))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return default


def carry(prev: Previous, w: ExportWriter, skip_folders: set[str]) -> int:
    """Copy the last zip's day files from before the cut, and its images, into `w`;
    returns the number of day files copied. Anything `w` already holds is kept. A
    folder this fetch wrote nothing for (a channel that couldn't be read, or had no
    new messages) keeps all its days, so a failure never loses what was there."""
    cut = prev.cut.isoformat()
    fresh = {m[1] for n in w.names if (m := DAY_FILE.match(n))}
    copied = 0
    with zipfile.ZipFile(prev.path) as z:
        for info in z.infolist():
            name = info.filename
            if name in w.names:
                continue
            if m := DAY_FILE.match(name):
                if m[1] in skip_folders or (m[2] >= cut and m[1] in fresh):
                    continue
                w.file(name, z.read(name))
                copied += 1
            elif name.startswith("files/"):
                w.file(name, z.read(name))
    return copied


def merge_by_id(old: list, new: list) -> list:
    """Channels, repositories or people from both zips, the new one winning."""
    seen = {x.get("id") for x in new if isinstance(x, dict)}
    return list(new) + [x for x in old if isinstance(x, dict) and x.get("id") not in seen]


def merge_handles(old: dict, new: dict) -> dict:
    out = {k: list(v) for k, v in (old if isinstance(old, dict) else {}).items() if isinstance(v, list)}
    for k, v in new.items():
        out[k] = list(dict.fromkeys(out.get(k, []) + list(v)))
    return out
