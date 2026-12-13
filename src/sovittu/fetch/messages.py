"""Export-shaped messages built from other tools: the shared pieces every fetcher uses."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime

MAX_BODY = 4000  # characters of one description or comment
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_MD_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.I)
_ALT = re.compile(r'\balt="([^"]*)"', re.I)
_TAGS = re.compile(r"</?(?:details|summary|p|br|div|sub|sup|picture|source)\b[^>]*>", re.I)
_BLANKS = re.compile(r"\n{3,}")


# Slack's reaction names for GitHub's, so emoji meanings apply (👍 agreed, 🚀 done...).
REACTIONS = {
    "+1": "+1",
    "-1": "-1",
    "laugh": "laughing",
    "hooray": "tada",
    "confused": "confused",
    "heart": "heart",
    "rocket": "rocket",
    "eyes": "eyes",
}


def counted(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def digits(s: str) -> str:
    return str(int(hashlib.sha256(s.encode()).hexdigest()[:12], 16))


class Stamps:
    """Slack-style timestamps, unique within one fetched source (a repository, a
    Linear team, the Notion pages): seconds from the tool's time, and a fraction
    from the item's key, so two posts in one second stay apart and a later fetch
    gives the same item the same timestamp."""

    def __init__(self):
        self.used: set[str] = set()

    def at(self, iso, key: str) -> str | None:
        t = parse_time(iso)
        if t is None:
            return None
        frac = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) % 1_000_000
        while True:
            ts = f"{int(t)}.{frac:06d}"
            if ts not in self.used:
                self.used.add(ts)
                return ts
            frac = (frac + 1) % 1_000_000


def parse_time(iso) -> float | None:
    if not isinstance(iso, str):
        return None
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def message(ts: str | None, thread_ts: str, uid: str, text: str, reactions=None) -> dict | None:
    if ts is None:
        return None
    m = {"type": "message", "ts": ts, "thread_ts": thread_ts, "text": text.strip()}
    if uid:
        m["user"] = uid
    r = _reactions(reactions)
    if r:
        m["reactions"] = r
    return m


def _reactions(r) -> list[dict]:
    if not isinstance(r, dict):
        return []
    out = []
    for k, name in REACTIONS.items():
        n = r.get(k)
        if isinstance(n, int) and not isinstance(n, bool) and n > 0:
            out.append({"name": name, "count": n})
    return out


def one_line(s) -> str:
    return " ".join(str(s or "").split())[:300]


def clean_body(s) -> str:
    """A description or comment as plain text: template comments dropped, images
    as notes (never downloaded), long text cut."""
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFC", s.replace("\r\n", "\n"))
    s = _COMMENT.sub("", s)
    s = _MD_IMAGE.sub(lambda m: f"[image: {m[1].strip()}]" if m[1].strip() else "[image]", s)
    s = _HTML_IMAGE.sub(_img_note, s)
    s = _TAGS.sub("", s)
    s = _BLANKS.sub("\n\n", s).strip()
    return s if len(s) <= MAX_BODY else s[:MAX_BODY].rstrip() + " …(cut)"


def _img_note(m: re.Match) -> str:
    alt = _ALT.search(m[0])
    return f"[image: {alt[1].strip()}]" if alt and alt[1].strip() else "[image]"
