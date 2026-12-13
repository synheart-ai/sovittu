"""The year as data safe to post: `share.json`.

`share.json` is what `sovittu share` writes for a public post: numbers only,
plus the shipped features you approve, one by one. (The team's own view, with
names, is the report's explorer.) It never holds a name,
a quote, a decision's wording, a channel or a repository name.

Every number comes from `results.metrics` or `shipped.stats`; nothing here asks a
model. The shape is documented in docs/share.md for anyone building on it.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

from sovittu.analysis import insights as insights_mod
from sovittu.analysis.results import PENDING, Item, metrics, resolve, share_of
from sovittu.files import load_json
from sovittu.pipeline import shipped as shipped_mod
from sovittu.pipeline import topics as topics_mod

SCHEMA_SHARE = "sovittu.share/2"  # 2: acted_on is of checkable decisions
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _date(ts: str) -> date:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date()


def _period(settings: dict) -> tuple[date, date]:
    return date.fromisoformat(settings["since"]), date.fromisoformat(settings["until"])


def _full_months(since: date, until: date) -> list[str]:
    """Months wholly inside the period: a quietest month must be a whole one."""
    out, y, m = [], since.year, since.month
    while (y, m) <= (until.year, until.month):
        first = date(y, m, 1)
        nxt = date(y + 1, 1, 1) if m == 12 else date(y, m + 1, 1)
        if first >= since and nxt.toordinal() - 1 <= until.toordinal():
            out.append(f"{y:04d}-{m:02d}")
        y, m = nxt.year, nxt.month
    return out


def _rhythm(days: list[date], since: date, until: date) -> dict:
    by_day = Counter(d.isoformat() for d in days)
    by_month = Counter(d.isoformat()[:7] for d in days)
    weekday = Counter(d.weekday() for d in days)
    full = _full_months(since, until)
    busiest_day = max(by_day.items(), key=lambda kv: (kv[1], kv[0]), default=None)
    return {
        "by_day": dict(sorted(by_day.items())),
        "by_month": dict(sorted(by_month.items())),
        "busiest_day": {"date": busiest_day[0], "count": busiest_day[1]} if busiest_day else None,
        "busiest_month": max(sorted(by_month), key=lambda k: by_month[k]) if by_month else None,
        "quietest_full_month": min(full, key=lambda k: (by_month.get(k, 0), k)) if full and days else None,
        "most_active_weekday": WEEKDAYS[max(sorted(weekday), key=lambda k: weekday[k])] if weekday else None,
    }


def decisions_block(settings: dict, items: list[Item]) -> dict | None:
    """Decision numbers from confirmed items only, as in the report."""
    m = metrics(items)
    if not m.decisions:
        return None
    since, until = _period(settings)
    by_id = {i.id: i for i in items}
    dec = [by_id[i] for i in m.decisions]
    source = Counter(
        i.cluster.first["channel"].split(".", 1)[0]
        if i.cluster.first["channel"].startswith(("gh.", "linear.", "notion."))
        else "slack"
        for i in dec
    )
    found, checkable = share_of(m, "decision", "done")
    med = m.median_days["decision"]
    return {
        "total": len(dec),
        "by_source": {
            "slack": source["slack"],
            "github": source["gh"],
            "linear": source["linear"],
            "notion": source["notion"],
        },
        **_rhythm([_date(i.cluster.first["ts"]) for i in dec], since, until),
        # Of the decisions whose proof could be checked (classify.CHECKABLE), never of all.
        "acted_on": {
            "count": found,
            "checkable": checkable,
            "share": round(found / checkable, 3) if checkable else None,
        },
        "median_days_to_first_move": round(med, 1) if med is not None else None,
        "reopened": len(m.reopened),
        "reopenings": m.reopenings,
        "still_open": len(m.open_decisions),
        "commitments": len(m.commitments),
        "commitments_kept": len(m.commitments_with_evidence),
        "commitments_checkable": len(m.commitments_checkable),
    }


def shipped_block(s: shipped_mod.Shipped, settings: dict) -> dict | None:
    if not s.prs and not s.projects:
        return None
    since, until = _period(settings)
    st = shipped_mod.stats(s, since, until)
    by_month = st.by_month
    return {
        "prs_merged": st.prs_merged,
        "repositories": st.repositories,
        "features": st.features,
        "by_kind": st.by_kind,
        "by_day": st.by_day,
        "by_month": by_month,
        "features_by_month": st.features_by_month,
        "busiest_month": max(sorted(by_month), key=lambda k: by_month[k]) if by_month else None,
        "busiest_week": st.busiest_week,
        "longest_streak_weeks": st.longest_streak_weeks,
        "projects_completed": st.projects_completed,
        "issues_completed": st.issues_completed,
    }


def _month(ts: str) -> str:
    return _date(ts).isoformat()[:7]


# --- share.json ----------------------------------------------------------------

MIN_PEOPLE = 3  # fewer people than this behind a count: no day-by-day numbers in share.json
# Lowercase words that are also first names: kept in public text when written in lowercase.
COMMON = frozenset(
    [
        "will",
        "may",
        "june",
        "april",
        "august",
        "art",
        "bill",
        "bob",
        "chase",
        "chip",
        "dawn",
        "dean",
        "faith",
        "grace",
        "grant",
        "hope",
        "hunter",
        "ivy",
        "jack",
        "jay",
        "joy",
        "june",
        "lane",
        "mark",
        "max",
        "miles",
        "page",
        "pat",
        "ray",
        "rich",
        "rob",
        "rose",
        "sky",
        "summer",
        "sunny",
        "terry",
        "wade",
        "wayne",
        "win",
    ]
)
_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_LABEL = re.compile(r"\bgh\.[\w.-]+", re.IGNORECASE)
_TICKET = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d+\b|#\d+\b")
_PERSON = re.compile(r"@?\bP[-‐‑‒–](?:[0-9a-f]{4,12}|\?)(?:['’]s)?|\[(?:name|email)\](?:['’]s)?", re.IGNORECASE)
_TOKEN = re.compile(r"[^\W_](?:[\w.-]*[^\W_])?(?:['’]s)?")


def _fold(s: str) -> str:
    return unicodedata.normalize("NFKC", s).casefold()


@dataclass
class Redactor:
    """Takes out of public text what share.json must never hold: people (pseudonyms,
    placeholders, every part of a known name, names.txt entries), links, emails,
    repository labels, the organization's and repositories' names, ticket and pull
    request numbers."""

    names: set[str] = field(default_factory=set)  # folded words of people's names
    phrases: list[str] = field(default_factory=list)  # names.txt entries, folded
    orgs: set[str] = field(default_factory=set)  # folded owner and repository names, and the owner's words

    def _strip(self, s: str) -> tuple[str, int]:
        s = unicodedata.normalize("NFC", s)
        hits = 0
        for rx in (_URL, _EMAIL, _LABEL, _PERSON, _TICKET):
            s, n = rx.subn(" ", s)
            hits += n
        for ph in self.phrases:
            s, n = re.subn(r"(?<!\w)" + re.escape(ph) + r"(?:['’]s)?(?!\w)", " ", s, flags=re.IGNORECASE)
            hits += n

        def word(m: re.Match) -> str:
            nonlocal hits
            w = m[0]
            base = _fold(re.sub(r"['’]s$", "", w))
            parts = {base, *re.split(r"[.-]", base)}
            if base in self.orgs or parts & self.orgs:
                hits += 1
                return " "
            if base in self.names and not (w.islower() and (base in COMMON or len(base) < 3)):
                hits += 1
                return " "
            return w

        s = _TOKEN.sub(word, s)
        s = re.sub(r"\(\s*[,;]?\s*\)|\[\s*[,;]?\s*\]", " ", re.sub(r"(?:\s*[,;])+(\s*[,;)\]])", r"\1", s))
        s = re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"\s{2,}", " ", s))
        return s.strip(" ,;:-'’/|"), hits

    def clean(self, s: str) -> str:
        return self._strip(s)[0]

    def found(self, s: str) -> bool:
        """Anything left that clean() would take out."""
        return self._strip(s)[1] > 0


def redactor(cache: Path, home: Path | None = None) -> Redactor:
    from sovittu.privacy.pseudonyms import load_extra_names

    private = load_json(cache / "private.json", {})
    names = {_fold(w) for n in private.get("people", {}).values() for w in re.findall(r"[^\W\d_]+", n) if len(w) >= 2}
    orgs: set[str] = set()
    for ch in set(private.get("channels", {}).values()):
        if ch.startswith("gh."):
            owner, _, repo = ch[3:].partition(".")
            owner_words = {w for w in re.split(r"[._-]", _fold(owner)) if len(w) >= 4}
            orgs |= {_fold(owner)} | owner_words
            # A one-word repository name ("api", "infra") says nothing; "acme-cloud" does.
            if re.search(r"[._-]", repo) or set(re.split(r"[._-]", _fold(repo))) & owner_words:
                orgs.add(_fold(repo))
    phrases = [_fold(n) for n in load_extra_names(home if home is not None else cache.parent)]
    return Redactor(names - {""}, [p for p in phrases if p], orgs - {""})


def approval_text(f, r: Redactor) -> str:
    """What an approval covers: the exact public title and summary."""
    import hashlib

    return hashlib.sha256(f"{r.clean(f.title)}\0{r.clean(f.summary)}".encode()).hexdigest()[:16]


def share(cache: Path, approved: list[str], home: Path | None = None) -> dict:
    settings, items = resolve(cache)
    s = shipped_mod.load(cache)
    r = redactor(cache, home)
    ok = set(approved)
    since, until = _period(settings)
    highlights = []
    for f in reversed(s.features):  # newest first
        if f.id not in ok or not shipped_mod._in(f.shipped_ts, since, until):
            continue
        title = r.clean(f.title)
        if not title:
            continue
        highlights.append(
            {
                "title": title,
                "summary": r.clean(f.summary),
                "kind": f.kind,
                "month": _month(f.shipped_ts),
                "prs": len(f.prs),
            }
        )
    for h in highlights:  # the last check: what would be written, read again
        if r.found(h["title"]) or r.found(h["summary"]):
            raise ValueError("a shared feature would still name a person, link or repository")
    shipped = shipped_block(s, settings)
    if shipped is not None:
        shipped["highlights"] = highlights
        if len({p.author for p in s.prs if p.author}) < MIN_PEOPLE:
            shipped.update(by_day=None, busiest_week=None)
    decisions = decisions_block(settings, items)
    ins = insights_mod.build(items, topics_mod.load(cache), settings)
    shown = {k[len(TOPIC) :] for k in ok if k.startswith(TOPIC)}

    def tname(t: str) -> str | None:
        """A theme's name, only if you approved it, and read again before writing."""
        name = r.clean(t) if t in shown else ""
        return name if name and not r.found(name) else None

    if decisions is not None:
        confirmed = [i for i in items if i.id in set(metrics(items).decisions)]
        decisions.update(_insight_numbers(ins, decisions["total"], tname))
        if len({i.cluster.first.get("made_by") for i in confirmed} - {""}) < MIN_PEOPLE:
            decisions.update(by_day=None, busiest_day=None, top_topic_by_quarter=None)
    open_q = ins.open_questions
    return {
        "schema": SCHEMA_SHARE,
        "period": {"since": settings["since"], "until": settings["until"]},
        "decisions": decisions,
        "questions": {"open": len(open_q), "raised": sum(q.raised for q in open_q), "answered": ins.answered_questions}
        if open_q or ins.answered_questions
        else None,
        "shipped": shipped,
        "not_reviewed": sum(1 for i in items if i.status == PENDING),
    }


TOPIC = "topic:"


def _insight_numbers(ins, total: int, tname) -> dict:
    """The parts of the story that are numbers (and approved theme names)."""
    rep = ins.on_repeat
    return {
        "topics": [{"name": tname(t), "count": len(ids)} for t, ids in ins.topics[:5]],
        "top_topic_share": round(len(ins.topics[0][1]) / total, 3) if ins.topics and total else None,
        "top_topic_by_quarter": {q: tname(t) for q, t in ins.top_topic_by_quarter.items()},
        "on_repeat": {"topic": tname(rep["topic"]), "plays": rep["plays"], "tracks": len(rep["tracks"])}
        if rep
        else None,
        "clashes": {
            "total": len(ins.clashes),
            "topics": len({c.topic for c in ins.clashes if c.topic}),
            "three_way": sum(1 for c in ins.clashes if c.three_way),
            "open": sum(1 for c in ins.clashes if c.open),
            "settled": sum(1 for c in ins.clashes if not c.open),
        },
        "style": ins.style or None,
    }


def topic_choices(cache: Path) -> list[tuple[str, int]]:
    """Themes that share.json could name, biggest first: (theme, decisions)."""
    settings, items = resolve(cache)
    ins = insights_mod.build(items, topics_mod.load(cache), settings)
    return [(t, len(ids)) for t, ids in ins.topics]
