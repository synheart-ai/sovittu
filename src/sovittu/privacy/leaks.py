"""The leak check: a second, stricter pass over what would be sent to a model.

It reads every string of every prepared unit (text, authors, channel and reaction
names) and looks for what pseudonymizing should have removed: Slack user IDs,
anything shaped like one, email addresses (also written `name at host dot com`)
and known names. Names are looked for twice: with the rewriting rules, and again
in a folded copy of the text (NFKC, casefolded, accents and apostrophe styles
removed) where a name may carry a possessive `s`, so `Sarahs`, `sarahlee` and
`José` for a profile's `Jose` are hits. Lowercase common words that are also
and surnames ("ask will", "the price") and two-letter names are counted, not
hits.

It can't find names it doesn't know: nicknames, clients, people outside the
workspace. For those it lists capitalized words for you to look over, and you
add the real ones to `.sovittu/names.txt`.

Results are saved in the cache next to the units, and printed only as counts and
conversation IDs. `sovittu leaks` shows the text, for your eyes only.
"""

from __future__ import annotations

import functools
import hashlib
import hmac
import json
import os
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from sovittu.privacy.pseudonyms import (
    _HOST,
    _PLAIN,
    COMMON_WORDS,
    NOT_AFTER_LETTER,
    NOT_BEFORE_LETTER,
    Pseudonymizer,
    may_hold_name,
    names_pattern,
)

CONTEXT = 40  # characters of text shown on each side of a hit by `sovittu leaks`
WORDS_SHOWN = 60

# `(?<![A-Za-z0-9])` is checked after the first letter, so the search can skip ahead to a U or W.
_ANY_USER_ID = re.compile(r"[UW](?<![A-Za-z0-9][UW])(?=[A-Z0-9]*\d)[A-Z0-9]{8,11}(?![A-Za-z0-9])")
# Three ways of writing an address. A string is searched with only the ones it can
# hold (see _email_pattern): a branch that can't match leaves the others' matches
# as they were, and the first one is quadratic in the length of a long word.
_EMAIL_FORMS = (
    r"[\w.+'-]+(?:@|%40)" + _HOST,
    r"[\w.+'-]+\s*(?:\(at\)|\[at\])\s*[\w-]+(?:\.[\w-]+)*",
    r"(?<!\w)[\w.+-]+\s+at\s+[\w-]+(?:\s+dot\s+[\w-]+)+(?!\w)",
)
_BRACKET_AT = re.compile(r"\(at\)|\[at\]", re.IGNORECASE)
_SPACED_AT = re.compile(r"\sat\s", re.IGNORECASE)


@lru_cache(maxsize=8)
def _email_forms(mask: int) -> re.Pattern:
    return re.compile("|".join(f for i, f in enumerate(_EMAIL_FORMS) if mask >> i & 1), re.IGNORECASE)


def _email_pattern(s: str) -> re.Pattern | None:
    """The addresses regex for the forms `s` has the marks of, or None."""
    mask = ("@" in s or "%40" in s) | bool(_BRACKET_AT.search(s)) << 1 | bool(_SPACED_AT.search(s)) << 2
    return _email_forms(mask) if mask else None


_AUTHOR = re.compile(r"P-(?:[0-9a-f]{4,}|\?)|unknown")
_WORD = re.compile(r"[^\W\d_]+")
_CACHED = 4096  # distinct strings whose search and words are kept during a scan
LOWERCASE_RATIO = 5  # a word written lowercase this many times more often is an ordinary word
# Fields that hold IDs and times written by Sovittu, not message content.
_SKIP_FIELDS = {"id", "ts", "start", "end"}


@dataclass(frozen=True)
class Hit:
    unit: str
    kind: str  # "user ID", "email", "name", "author"
    term: str
    context: str


@dataclass
class LeakReport:
    hits: list[Hit] = field(default_factory=list)
    kept_lowercase: int = 0  # lowercase common-word and two-letter names, left as is
    words: list[tuple[str, int]] = field(default_factory=list)  # capitalized words to look over

    def counts(self) -> Counter:
        return Counter(h.kind for h in self.hits)

    def units(self) -> list[str]:
        return sorted({h.unit for h in self.hits})


_ALNUM_RUN = re.compile(r"[A-Za-z0-9]+")


class _RunsIn:
    """The IDs of a set of purely alphanumeric ones found in a string: each is a whole
    run of letters and digits, as the regex of `(?<![A-Za-z0-9])(?:id|…)(?![A-Za-z0-9])`
    finds them, without trying thousands of alternatives at every position."""

    def __init__(self, ids: frozenset[str]):
        self.ids = ids

    def finditer(self, s: str):
        return (m for m in _ALNUM_RUN.finditer(s) if m[0] in self.ids)


def _known_ids(known: frozenset[str]):
    """Something with `.finditer` for the user IDs in a string, or None without IDs.
    IDs with other characters are rare: those take the regex, longest first."""
    if not known:
        return None
    if all(i.isascii() and i.isalnum() for i in known):
        return _RunsIn(known)
    ids = sorted(known, key=len, reverse=True)
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(map(re.escape, ids)) + r")(?![A-Za-z0-9])")


def scan(units_path: Path, pseudo: Pseudonymizer) -> LeakReport:
    known_id = _known_ids(pseudo.known_ids)
    names = names_pattern(pseudo.spellings, start=NOT_AFTER_LETTER, end=NOT_BEFORE_LETTER)
    may_name = may_hold_name(pseudo.spellings)
    # The second pass: folded names of 3+ characters that aren't common words, as
    # whole words or with a possessive "s" ("Sarahs", "the Nguyens").
    folded_names = {f for f in map(fold, pseudo.spellings) if len(f) >= 3 and f not in COMMON_WORDS}
    prefixes = names_pattern(folded_names, start=NOT_AFTER_LETTER, end="(?:'?s)?" + NOT_BEFORE_LETTER)
    may_prefix = may_hold_name(folded_names)

    def find(s: str) -> tuple[list[tuple[str, str, re.Match]], int]:
        """What is in one string, apart from where it is: (kind, text searched,
        match) in the order hits are listed, and how many names were left alone."""
        out: list[tuple[str, str, re.Match]] = []
        kept = 0
        email = _email_pattern(s)
        for m in email.finditer(s) if email else ():
            out.append(("email", s, m))
        for pat in (known_id, _ANY_USER_ID):
            for m in pat.finditer(s) if pat else ():
                out.append(("user ID", s, m))
        found = set()
        for m in names.finditer(s) if names and may_name(s) else ():
            if pseudo.kept_lowercase(m[0]):
                kept += 1
            else:
                found.add(fold(m[0]))
                out.append(("name", s, m))
        folded = fold(s)
        for m in prefixes.finditer(folded) if prefixes and may_prefix(folded) else ():
            if m[0] not in found:
                out.append(("name", folded, m))
        return out, kept

    report = LeakReport()
    capitalized: Counter = Counter()
    lowercase: Counter = Counter()
    # The same strings come up again and again (authors, channels, "ok"): the most
    # recent are searched once, and their words split once. The caches are bounded,
    # since most message texts are unique and the corpus can be large.
    found_in = functools.lru_cache(maxsize=_CACHED)(find)
    split = functools.lru_cache(maxsize=_CACHED)(_WORD.findall)
    with units_path.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            unit = row["id"]
            for key, s in _strings(row):
                if key == "who" and not s.startswith("bot:") and not _AUTHOR.fullmatch(s):
                    report.hits.append(Hit(unit, "author", s, s))
                got = found_in(s)
                report.kept_lowercase += got[1]
                for kind, searched, m in got[0]:
                    report.hits.append(_hit(unit, kind, searched, m))
                if key == "text" or (key == "who" and s.startswith("bot:")):
                    text = s[4:] if key == "who" else s
                    ws = split(text)
                    for w in ws:
                        if w[0].isupper() and len(w) > 1:
                            capitalized[w] += 1
                        elif w.islower():
                            lowercase[w] += 1
    report.hits = list(dict.fromkeys(report.hits))  # one per unit, term and place
    known = {fold(n) for n in pseudo.spellings}
    report.words = [
        (w, n)
        for w, n in capitalized.most_common()
        if lowercase[w.lower()] < LOWERCASE_RATIO * n and fold(w) not in known
    ][:WORDS_SHOWN]
    return report


class _FoldTable(dict):
    """str.translate table, filled per character as met: combining marks are
    deleted and the letters in _PLAIN are replaced; anything else stays."""

    def __missing__(self, cp: int):
        c = chr(cp)
        out = None if unicodedata.category(c) == "Mn" else _PLAIN.get(cp, c)
        self[cp] = out
        return out


_FOLD = _FoldTable()


def fold(s: str) -> str:
    """NFKC, casefolded, accents and apostrophe styles removed."""
    if s.isascii():  # NFKC, NFKD and NFC change nothing, no mark to drop, casefold is lower
        return s.lower()
    s = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", s).casefold())
    s = s.translate(_FOLD)
    return unicodedata.normalize("NFC", s).replace("\u2019", "'").replace("\u02bc", "'")


def _strings(obj, key: str = ""):
    """(field, string) for every string in a unit row, dict keys included."""
    if isinstance(obj, str):
        if key not in _SKIP_FIELDS:
            yield key, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if key == "reactions":
                yield "reaction", k
            yield from _strings(v, k if key != "reactions" else "reaction")
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v, key)


def _hit(unit: str, kind: str, s: str, m: re.Match) -> Hit:
    a, b = max(0, m.start() - CONTEXT), m.end() + CONTEXT
    context = ("…" if a else "") + s[a:b].replace("\n", " ") + ("…" if b < len(s) else "")
    return Hit(unit, kind, m[0], context)


# --- saved results and approvals ---------------------------------------------------


def save(report: LeakReport, cache: Path) -> Path:
    path = cache / "leaks.json"
    _write_private(
        path,
        json.dumps(
            {"hits": [asdict(h) for h in report.hits], "kept_lowercase": report.kept_lowercase, "words": report.words},
            ensure_ascii=False,
        ),
    )
    return path


def load(cache: Path) -> LeakReport | None:
    path = cache / "leaks.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return LeakReport(
        hits=[Hit(**h) for h in data.get("hits", [])],
        kept_lowercase=data.get("kept_lowercase", 0),
        words=[tuple(w) for w in data.get("words", [])],
    )


def fingerprint(key: bytes, h: Hit) -> str:
    """Keyed, so the approvals file doesn't hold the names it approves. The text
    around the hit is part of it: an approval covers exactly what you saw."""
    msg = "\0".join((h.kind, h.unit, h.term.casefold(), h.context)).encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def accepted(cache: Path) -> set[str]:
    path = cache / "accepted"
    return set(path.read_text().split()) if path.exists() else set()


def accept(report: LeakReport, key: bytes, cache: Path) -> int:
    """Approve every current hit. Returns how many were new."""
    have = accepted(cache)
    new = {fingerprint(key, h) for h in report.hits} - have
    _write_private(cache / "accepted", "".join(f + "\n" for f in sorted(have | new)))
    return len(new)


def blocking(report: LeakReport, key: bytes, cache: Path) -> list[Hit]:
    """Hits not approved with `sovittu leaks --accept`."""
    ok = accepted(cache)
    return [h for h in report.hits if fingerprint(key, h) not in ok]


def _write_private(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    tmp.replace(path)
