"""Step 6: look for signs each decision and commitment was carried out.

Code finds candidates, the model judges them, code counts:

1. Candidates, by code, within `horizon` days after the decision:
   - in the conversations it was decided in: later messages with a work link, a
     "shipped" / "done" reply, a contrary word ("reverted", "abandoned") or, for a
     commitment, a done reaction;
   - elsewhere: the messages that best share its rare words (BM25 over every
     message). Words in more than 1% of messages ("slack", "dev", "prod") never
     count, and a long message counts only when its matching words sit close
     together, so a 4,000-word pull request that names Slack once is not a match.
2. The model reads each decision with its candidates and says, for each, whether
   it shows the decision carried out ("done"), undone ("reversed") or neither.
   Only "done" and "reversed" count. Answers are cached, so a re-run asks only
   about new pairs. A candidate not yet judged counts as nothing (`unchecked`).
3. Two signs need no model: a done or blocked reaction on a commitment's own
   message, and a later mention the extraction step already read as reversing it.

Each item gets one state: contrary (a contrary sign after the last sign it
happened), found, or none. None is never a failure: much work happens elsewhere.
"""

from __future__ import annotations

import hashlib
import math
import re
from bisect import bisect_left, bisect_right
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sovittu.inputs import emoji as emoji_mod
from sovittu.inputs.links import WORK_LINK
from sovittu.pipeline.cues import may_match
from sovittu.pipeline.group import Cluster, positions, words
from sovittu.pipeline.model import Model, ModelError

FOUND, CONTRARY, NONE = "found", "contrary", "none"
MAX_SHOWN = 8
PROMPT_VERSION = "5"

MAX_THREAD = 8  # candidates from its own conversations
RANK = {"linked": 0, "reaction": 1, "confirmed": 2}
MAX_ELSEWHERE = 10  # candidates from other conversations, best first
COMMON = 0.01  # a word in more than this share of messages names nothing in particular
RARE_FLOOR = 20  # ...or in more than this many, on a small workspace
NEAR = 240  # characters: matching words further apart than this don't support each other
SNIPPET = 420  # characters of a candidate the model reads, around its matching words
PRESELECT = 40  # messages per decision whose text is read for closeness
BATCH_ITEMS = 40  # candidates judged in one call
WORKERS = 8

DONE = re.compile(
    r"\b(shipped|done|merged|deployed|released|landed|completed|finished|it'?s live|now live|rolled out)\b",
    re.IGNORECASE,
)
CONTRA = re.compile(
    r"\b(reverted|revert(?:ing)?|rolled back|roll(?:ing)? back|abandon(?:ed|ing)?|scrapped|"
    r"backed out|backing out|cancell?ed|no longer (?:doing|using|going)|undid|undoing)\b",
    re.IGNORECASE,
)
NEGATION = re.compile(r"\b(not|n't|never|no|isn't|aren't|wasn't|haven't|hasn't|yet)\W+(?:\w+\W+){0,2}$", re.IGNORECASE)

VERIFY_SYSTEM = """You check whether a team carried out its decisions and commitments.

You get numbered decisions or commitments, each with numbered items: messages,
pull requests and issues written after it. For each item, answer:

- done: the item shows this exact decision or commitment being carried out:
  work that implements it, a merge or release of that work, or someone saying
  it is done. Carrying out a decision to move away from something ("stop using
  X", "migrate to Y") is done, not reversed.
- reversed: the item says this decision or commitment was undone, abandoned,
  dropped or replaced by a different choice, or that the promised work was
  refused or will not happen. The item must be about the same subject and say so
  itself. A later change that builds on the decision, an unrelated revert or
  cancellation, or work elsewhere that merely doesn't match it, is unrelated.
- unrelated: anything else. That includes items that only mention the same
  tools, systems or topic, work on something nearby, plans or discussion that
  don't show it happening, and items you are unsure about.

For each item also give why: at most 12 words naming what in the item shows
it ("merges the Postgres billing migration"), or "" when unrelated.

A decision made in a pull request's discussion is carried out by that pull
request's merge when the decision is about the change it makes: its "decided in"
line names it.

Judge each item only against the decision or commitment it is listed under.
Most items are unrelated. People appear as pseudonyms such as P-3fa1."""

VERIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["done", "reversed", "unrelated"]},
                    "why": {"type": "string"},
                },
                "required": ["item", "verdict", "why"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["verdicts"],
    "additionalProperties": False,
}
VERDICTS = ("done", "reversed", "unrelated")


@dataclass
class Evidence:
    state: str = NONE
    items: list[dict] = field(default_factory=list)  # {kind, unit, ts, url?}, the first few of each kind
    total: int = 0
    days_to_evidence: float | None = None
    unchecked: int = 0  # candidates the model hasn't judged yet: run audit to check them


@dataclass
class Candidate:
    unit: str
    ts: str
    kind: str  # what it would count as if judged "done": linked | confirmed | reaction | mention
    snippet: str  # what the model reads
    url: str | None = None


@dataclass
class VerifyStats:
    asked: int = 0  # candidates judged this run
    cached: int = 0
    failed: int = 0  # candidates in calls that failed: asked again next run
    calls: int = 0


def _ts(m) -> float:
    return float(m["ts"])


_MAY = {DONE: may_match(DONE), CONTRA: may_match(CONTRA)}


def _signal(pattern: re.Pattern, text: str) -> bool:
    if (may := _MAY.get(pattern)) is not None and not may(text):
        return False
    # "not done yet": a negation just before a match cancels it
    return any(not NEGATION.search(text[max(0, m.start() - 40) : m.start()]) for m in pattern.finditer(text))


class _Index:
    """Every message in time order, and an inverted index of their words, so each
    decision only looks at messages in its window that share a word with it."""

    def __init__(self, rows: list[dict], emoji_table: dict[str, str] | None = None):
        emoji_table = emoji_table if emoji_table is not None else emoji_mod.table()
        self.msgs = sorted(((float(m["ts"]), r["id"], m) for r in rows for m in r["messages"]), key=lambda x: x[0])
        self.times = [t for t, _, _ in self.msgs]
        self.postings: dict[str, list[int]] = {}
        self.at: dict[tuple[str, str], int] = {}
        self.lengths: list[int] = []  # counted words per message, for BM25's length norm
        # Each message's signs, found once:
        # (contrary, done, work link or None, done reaction, blocked reaction).
        self.signs: list[tuple[bool, bool, str | None, bool, bool]] = []
        for i, (_, uid, m) in enumerate(self.msgs):
            text = m["text"]
            self.at[(uid, m["ts"])] = i
            link = WORK_LINK.search(text) if "://" in text else None
            meanings = {emoji_mod.meaning(r, emoji_table) for r in (m.get("reactions") or {})}
            self.signs.append(
                (
                    _signal(CONTRA, text),
                    _signal(DONE, text),
                    link[0] if link else None,
                    "done" in meanings,
                    "blocked" in meanings,
                )
            )
            ws = words(text)
            self.lengths.append(len(ws))
            for w in ws:
                self.postings.setdefault(w, []).append(i)
        self._positions: dict[int, list[tuple[int, int, str]]] = {}
        self.emoji = emoji_table
        self.n = max(1, len(self.msgs))
        self.avg_len = max(1.0, sum(self.lengths) / self.n)

    def window(self, start: float, end: float) -> tuple[int, int]:
        return bisect_right(self.times, start), bisect_right(self.times, end)

    def df(self, w: str) -> int:
        return len(self.postings.get(w, ()))

    def rare(self, w: str, own: int = 0) -> bool:
        """In a few messages only: a word that names something in particular. `own`:
        how many of those are the decision's own conversation, which don't count
        (a much-discussed decision mustn't lose its own words)."""
        return 0 < self.df(w) - own <= max(RARE_FLOOR, COMMON * self.n)

    def positions(self, i: int) -> list[tuple[int, int, str]]:
        """Message i's words with where they are, read once."""
        got = self._positions.get(i)
        if got is None:
            got = self._positions[i] = positions(self.msgs[i][2]["text"])
        return got

    def idf(self, w: str) -> float:
        d = self.df(w)
        return math.log(1 + (self.n - d + 0.5) / (d + 0.5))

    def hits(self, terms: set[str], lo: int, hi: int) -> dict[int, set[str]]:
        """Messages in [lo, hi) with the terms of `terms` each holds."""
        out: dict[int, set[str]] = {}
        for w in terms:
            p = self.postings.get(w)
            if p:
                for i in p[bisect_left(p, lo) : bisect_left(p, hi)]:
                    out.setdefault(i, set()).add(w)
        return out


def _closest(pos: list[tuple[int, int, str]], terms: set[str]) -> tuple[int, int, set[str]]:
    """The stretch at most NEAR characters long holding the most of `terms`, from
    a message's word positions: (start, end, the terms in it)."""
    pos = [p for p in pos if p[2] in terms]
    best = (0, 0, set())
    j = 0
    for i in range(len(pos)):
        while pos[i][0] - pos[j][0] > NEAR:
            j += 1
        found = {w for _, _, w in pos[j : i + 1]}
        if len(found) > len(best[2]):
            best = (pos[j][0], pos[i][1], found)
    return best


def _snippet(text: str, start: int = 0, end: int = 0) -> str:
    """The text as the model reads it: whole when short; else its first line (a
    pull request's title) and the part around [start, end)."""
    flat = " ".join(text.split())
    if len(flat) <= SNIPPET:
        return flat
    head = " ".join(text.split("\n", 1)[0].split())[:160]
    room = SNIPPET - len(head) - 5
    lo = max(0, (start + end) // 2 - room // 2)
    if end <= start or lo <= len(head):  # nothing to centre on, or it's near the top
        return flat[:SNIPPET].rstrip() + " …"
    return f"{head} … {' '.join(text[lo : lo + room].split())} …"


def candidates(cl: Cluster, by_unit: dict, index: _Index, horizon_days: int) -> list[Candidate]:
    """What the model is asked to judge for one decision or commitment."""
    start = float(cl.first["ts"])
    end = start + horizon_days * 86400
    source_ts = {s for c in cl.candidates for s in c["sources"]}
    own_units = {c["unit"] for c in cl.candidates}
    out: list[Candidate] = []

    # In the conversations it was decided in: later messages with a sign.
    thread: list[tuple[float, Candidate]] = []
    for uid in own_units:
        for m in by_unit.get(uid, {}).get("messages", []):
            t = _ts(m)
            if t <= start or t > end or m["ts"] in source_ts:
                continue
            contra, done, link, reacted, _ = index.signs[index.at[(uid, m["ts"])]]
            reacted = reacted and cl.type == "commitment"  # on a decision's thread ✅ usually means "agreed"
            kind = "linked" if link else "confirmed" if done or contra else "reaction" if reacted else None
            if kind:
                text = _snippet(m["text"])
                if reacted:  # the model can't see reactions otherwise
                    text += (
                        "   [reactions "
                        + " ".join(
                            f":{r}:×{k}"
                            + (f" ({emoji_mod.meaning(r, index.emoji)})" if emoji_mod.meaning(r, index.emoji) else "")
                            for r, k in (m.get("reactions") or {}).items()
                        )
                        + "]"
                    )
                thread.append((RANK[kind], -t if kind == "confirmed" else t, Candidate(uid, m["ts"], kind, text, link)))
    # Links and merges first, then contrary words, then the latest "done"s: a pull
    # request's many "Done." replies to review comments mustn't crowd out its merge.
    out += [c for *_, c in sorted(thread, key=lambda x: (x[0], x[1], x[2].unit))[:MAX_THREAD]]

    # Elsewhere: the messages that best share its rare words.
    first = cl.first
    systems = [s for s in (words(x) for c in cl.candidates for x in c["systems"]) if s]
    own: dict[str, int] = {}  # word → how many of its own conversations' messages hold it
    for uid in own_units:
        for m in by_unit.get(uid, {}).get("messages", []):
            for w in words(m["text"]):
                own[w] = own.get(w, 0) + 1
    terms = {
        w
        for w in words(first["subject"]) | words(first["statement"]) | set().union(*systems, set())
        if index.rare(w, own.get(w, 0))
    }
    named = [s for s in systems if any(index.rare(w, own.get(w, 0)) for w in s)]  # a system with a word of its own
    lo, hi = index.window(start, end)
    # Messages holding every word of a named system ("Google Cloud Storage").
    with_system: dict[int, frozenset[str]] = {}
    for s in named:
        found = None
        for w in s:
            p = index.postings.get(w, [])
            here = set(p[bisect_left(p, lo) : bisect_left(p, hi)])
            found = here if found is None else found & here
        for i in found or ():
            with_system.setdefault(i, s)
    hits = index.hits(terms, lo, hi)
    # Cheap first cut, on which words a message holds; the closeness check that
    # follows reads the text, so it runs on the PRESELECT best only.
    pre = []
    for i in set(hits) | set(with_system):
        got = hits.get(i, set())
        if len(got) < 2 and i not in with_system:
            continue
        _, uid, m = index.msgs[i]
        if uid in own_units or m["ts"] in source_ts:
            continue
        pre.append(
            (
                -sum(index.idf(w) for w in got | with_system.get(i, set()))
                / (0.25 + 0.75 * index.lengths[i] / index.avg_len),
                i,
            )
        )
    scored = []
    for _, i in sorted(pre)[:PRESELECT]:
        _, uid, m = index.msgs[i]
        pos = index.positions(i)
        a, b, near = _closest(pos, terms)
        system = with_system.get(i)
        if system:
            sa, sb, together = _closest(pos, set(system))
            if len(together) < len(system):
                system = None  # its words are there, but apart: not the system's name
        if len(near) < 2 and not system:
            continue
        if system and len(near) < 2:
            a, b = sa, sb
        k = index.lengths[i] / index.avg_len
        score = sum(index.idf(w) for w in near | (system or set())) * 2.2 / (1 + 1.2 * (0.25 + 0.75 * k))
        link = index.signs[i][2]
        scored.append(
            (
                -score,
                index.times[i],
                Candidate(uid, m["ts"], "linked" if link else "mention", _snippet(m["text"], a, b), link),
            )
        )
    scored.sort(key=lambda x: (x[0], x[1]))
    out += [c for _, _, c in scored[:MAX_ELSEWHERE]]
    return out


def _origin(cl: Cluster, by_unit: dict) -> str:
    """For a decision made in a pull request or issue, its title line."""
    f = cl.first
    if not f["channel"].startswith(("gh.", "linear.")):
        return ""
    msgs = by_unit.get(f["unit"], {}).get("messages") or []
    return " ".join(msgs[0]["text"].split("\n", 1)[0].split())[:160] if msgs else ""


def verdict_key(cl: Cluster, c: Candidate) -> str:
    """From what the model reads: a changed statement or message is asked again."""
    blob = "\0".join([PROMPT_VERSION, cl.type, cl.first["statement"], c.unit, c.ts, c.snippet])
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


def _verdict(got) -> str | None:
    """A stored verdict, or None when there is none, it can't be read, or it was
    given to another version of the prompt."""
    if not isinstance(got, dict) or got.get("p") != PROMPT_VERSION:
        return None
    v = got.get("v")
    return v if v in VERDICTS else None


def _day(ts: str) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date().isoformat()


def _where(channel: str) -> str:
    if channel.startswith("gh."):
        return "GitHub " + channel[3:].replace(".", "/", 1)
    if channel.startswith(("linear.", "notion.")):
        return channel.split(".", 1)[0].capitalize()
    return "#" + channel


def verify(
    todo: list[tuple[Cluster, list[Candidate]]], by_unit: dict, model: Model, verdicts: dict, progress=None
) -> VerifyStats:
    """Ask the model about every candidate without a cached verdict; answers go
    into `verdicts` (key → {"v": done | reversed | unrelated, "why": "..."})."""
    stats = VerifyStats()
    asks: list[tuple[Cluster, list[Candidate]]] = []
    seen: set[str] = set()
    for cl, cands in todo:
        new = []
        for c in cands:
            k = verdict_key(cl, c)
            if _verdict(verdicts.get(k)) or k in seen:
                stats.cached += 1
            else:
                seen.add(k)  # two clusters with one statement: ask once
                new.append(c)
        if new:
            asks.append((cl, new))
    batches: list[list[tuple[Cluster, list[Candidate]]]] = []
    cur, size = [], 0
    for cl, new in asks:
        if cur and size + len(new) > BATCH_ITEMS:
            batches.append(cur)
            cur, size = [], 0
        cur.append((cl, new))
        size += len(new)
    if cur:
        batches.append(cur)

    def run(batch):
        parts, keys = [], {}
        for d, (cl, new) in enumerate(batch, 1):
            f = cl.first
            origin = _origin(cl, by_unit)
            parts.append(
                f"### D{d} · {cl.type} · {_day(f['ts'])} · {_where(f['channel'])}"
                + (f"\ndecided in: {origin}" if origin else "")
                + f"\n{f['statement']}\nItems:"
            )
            for k, c in enumerate(new, 1):
                label = f"D{d}.{k}"
                keys[label] = verdict_key(cl, c)
                ch = by_unit.get(c.unit, {}).get("channel", "")
                parts.append(f"[{label}] {_day(c.ts)} · {_where(ch)} · {c.snippet}")
            parts.append("")
        answer = model.complete_json(VERIFY_SYSTEM, "\n".join(parts), VERIFY_SCHEMA, max_tokens=4000)
        got = {}
        for v in answer.get("verdicts") or []:
            if isinstance(v, dict) and v.get("item") in keys and v.get("verdict") in VERDICTS:
                why = " ".join(str(v.get("why") or "").split())[:120] if v["verdict"] != "unrelated" else ""
                got[keys[v["item"]]] = {"v": v["verdict"], "p": PROMPT_VERSION, **({"why": why} if why else {})}
        return got, len(keys)

    done = 0
    total = sum(len(n) for b in batches for _, n in b)
    pool = ThreadPoolExecutor(max_workers=WORKERS)
    futures = {pool.submit(run, b): b for b in batches}
    collected: set = set()
    try:
        for f in as_completed(futures):
            collected.add(f)
            try:
                got, n = f.result()
            except ModelError as e:
                if e.fatal:
                    raise
                stats.failed += sum(len(x) for _, x in futures[f])
                continue
            verdicts.update(got)
            stats.asked += len(got)
            stats.failed += n - len(got)  # left out of the answer: asked again next run
            stats.calls += 1
            done += n
            if progress:
                print(f"\r  Checking execution evidence ... {done:,}/{total:,}", end="", file=progress, flush=True)
    except BaseException:
        # Keep what finished before the stop: it was paid for.
        for f in futures:
            if f not in collected and f.done() and not f.cancelled() and f.exception() is None:
                verdicts.update(f.result()[0])
        raise
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    if progress and total:
        print(file=progress)
    return stats


def assess_one(cl: Cluster, by_unit: dict, index: _Index, horizon_days: int, verdicts: dict | None = None) -> Evidence:
    if cl.type == "question":
        return Evidence()
    verdicts = verdicts or {}
    start = float(cl.first["ts"])
    signs: list[tuple[float, str, dict]] = []  # (time, kind, item)
    unchecked = 0

    # A "done" reaction on a commitment's own message ("can you fix this?" ✅).
    # On a decision's message it usually means "agreed", so it doesn't count there.
    # Slack doesn't record when a reaction was added: these count toward the state,
    # not toward the time to evidence.
    if cl.type == "commitment":
        for c in cl.candidates:
            for s in c["sources"]:
                i = index.at.get((c["unit"], s))
                if i is not None and index.signs[i][3]:
                    signs.append((float(s), FOUND, {"kind": "reaction", "unit": c["unit"], "ts": s, "untimed": True}))
                if i is not None and index.signs[i][4]:  # ❌ on the request itself: it won't happen
                    signs.append(
                        (float(s), CONTRARY, {"kind": "rejected", "unit": c["unit"], "ts": s, "untimed": True})
                    )

    for c in candidates(cl, by_unit, index, horizon_days):
        got = verdicts.get(verdict_key(cl, c))
        v = _verdict(got)
        item = {
            "kind": c.kind,
            "unit": c.unit,
            "ts": c.ts,
            **({"url": c.url} if c.url else {}),
            **({"why": got["why"]} if isinstance(got, dict) and got.get("why") else {}),
        }
        if v is None:
            unchecked += 1
        elif v == "done":
            signs.append((float(c.ts), FOUND, item))
        elif v == "reversed":
            signs.append((float(c.ts), CONTRARY, {**item, "kind": "contrary"}))

    # A later mention that reverses the decision.
    for c in cl.candidates[1:]:
        if c["stance"] == "reverses":
            signs.append((float(c["ts"]), CONTRARY, {"kind": "reversed", "unit": c["unit"], "ts": c["ts"]}))

    ordered = sorted(signs, key=lambda s: s[0])
    shown = [s for s in ordered if s[1] == CONTRARY][:MAX_SHOWN] + [s for s in ordered if s[1] == FOUND][:MAX_SHOWN]
    ev = Evidence(items=[s[2] for s in sorted(shown, key=lambda s: s[0])], total=len(signs), unchecked=unchecked)
    found = [s[0] for s in signs if s[1] == FOUND]
    timed = [s[0] for s in signs if s[1] == FOUND and not s[2].get("untimed")]
    contra = [s[0] for s in signs if s[1] == CONTRARY]
    if contra and (not found or max(contra) >= max(found)):
        ev.state = CONTRARY
    elif found:
        ev.state = FOUND
    if timed:
        ev.days_to_evidence = (min(timed) - start) / 86400
    return ev


def due_date(due: str) -> date | None:
    m = re.search(r"\d{4}-\d{2}-\d{2}", due or "")
    if not m:
        return None
    try:
        return date.fromisoformat(m[0])
    except ValueError:
        return None


def overdue(cluster: Cluster, ev: Evidence, until: date) -> bool:
    """Past its due date with no evidence: a prompt to check, never a finding."""
    d = due_date(cluster.first.get("due", ""))
    return d is not None and d < until and ev.state == NONE


def iso(ts: str) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date().isoformat()
