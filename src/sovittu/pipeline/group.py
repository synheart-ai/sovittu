"""Steps 4 and 5: group restatements into decisions, then find reopenings.

Grouping is plain code: candidates are compared by subject words, named systems
and scope. Pairs that clearly match are merged; borderline pairs are asked of the
model as one question each ("same decision, a conflict, or different?"), never
more than MAX_ASKS. One cluster is one decision.

A later decision or question worded too differently to be grouped by words is
offered, with the closest earlier decisions, to the model, which says which one
it changes, questions or restates, if any. Extraction reads a few conversations
at a time and can't know an earlier decision exists, so this step, not the
extracted stance, finds most revisits.

A later candidate in a cluster is a reopening when its stance revisits the
decision (revises, reverses, questions, or decides it again as new) and it comes
at least `gap` days after the previous mention, or after a message that settled
the matter. Every rule here is deterministic; the model only answers the
borderline questions and which decision a revisit is about.
"""

from __future__ import annotations

import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from itertools import combinations

from sovittu.pipeline.model import Model, ModelError

SAME = 0.6  # at or above: one decision
BORDERLINE = 0.35  # between this and SAME: ask the model
COMMITMENT_SAME = 0.75  # commitments merge only when nearly identical
MAX_ASKS = 400
MAX_LINKS = 300  # revisits whose earlier decision is looked for, a run
SHORTLIST = 8  # earlier decisions offered for one revisit
LINK_STANCES = {"revises", "reverses", "questions", "restates", "settles"}  # these name an earlier decision
REOPENING_STANCES = {"revises", "reverses", "questions", "new"}

_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?")
STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "of",
        "to",
        "for",
        "in",
        "on",
        "at",
        "by",
        "with",
        "from",
        "as",
        "is",
        "are",
        "be",
        "we",
        "our",
        "us",
        "it",
        "its",
        "this",
        "that",
        "these",
        "those",
        "will",
        "would",
        "should",
        "can",
        "could",
        "use",
        "using",
        "used",
        "new",
        "go",
        "going",
        "our",
        "team",
        "p",
    ]
)


@dataclass
class Cluster:
    id: str
    type: str  # decision | commitment | question
    candidates: list[dict]  # in time order
    reopenings: list[dict] = field(default_factory=list)  # candidates that reopened it
    settlers: list[str] = field(default_factory=list)  # candidates that settled it after a reopening
    settled_after_last_reopening: bool = False
    conflicts: list[str] = field(default_factory=list)  # IDs of clusters it may contradict

    @property
    def first(self) -> dict:
        return self.candidates[0]

    @property
    def channels(self) -> list[str]:
        return sorted({c["channel"] for c in self.candidates})


_PSEUDONYM_PART = re.compile(r"p-?[0-9a-f]{4,}")


@lru_cache(maxsize=1 << 18)  # a corpus repeats a small vocabulary millions of times
def norm(w: str) -> str | None:
    """One word as `words` counts it, or None for a stopword."""
    w = w.casefold().replace("’", "'").removesuffix("'s")
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]  # databases → database
    return None if w in STOPWORDS or _PSEUDONYM_PART.fullmatch(w) else w


def words(text: str) -> set[str]:
    return {w for w in map(norm, _WORD.findall(text.casefold())) if w}


def positions(text: str) -> list[tuple[int, int, str]]:
    """Each counted word of `text` with where it starts and ends, in order."""
    return [(m.start(), m.end(), w) for m in _WORD.finditer(text) if (w := norm(m[0]))]


def similarity(a: dict, b: dict) -> float:
    sa = a.get("_words") if a.get("_words") is not None else words(a["subject"])
    sb = b.get("_words") if b.get("_words") is not None else words(b["subject"])
    subject = len(sa & sb) / len(sa | sb) if sa | sb else 0.0
    ya = a.get("_systems") if a.get("_systems") is not None else {s.casefold() for s in a["systems"]}
    yb = b.get("_systems") if b.get("_systems") is not None else {s.casefold() for s in b["systems"]}
    systems = len(ya & yb) / len(ya | yb) if ya | yb else 0.0
    scope = 1.0 if a["scope"] and a["scope"].casefold() == b["scope"].casefold() else 0.0
    if not (ya | yb):  # nothing named: let the subject carry the systems' weight
        return 0.85 * subject + 0.15 * scope
    return 0.6 * subject + 0.3 * systems + 0.1 * scope


ASK_SYSTEM = """You compare two items found in a team's chat history. People appear
as pseudonyms. Answer with one relation:
- same: both are about the same decision (or the same commitment), even if one
  restates, revises or reverses the other;
- conflict: both are about the same choice in the same scope, but they decide it
  differently and neither refers to the other;
- different: they're about different things."""
ASK_SCHEMA = {
    "type": "object",
    "properties": {"relation": {"type": "string", "enum": ["same", "conflict", "different"]}},
    "required": ["relation"],
    "additionalProperties": False,
}


LINK_SYSTEM = """You get a decision or open question found in a team's chat history, and a
numbered list of decisions made before it. People appear as pseudonyms.

Answer with the number of the earlier decision it is about, and how:
- changes: it changes, reverses or replaces that decision, or narrows or widens it;
- questions: it asks to reconsider that decision, or doubts it still holds;
- restates: it repeats or confirms that decision.

Answer 0 when it is about none of them: a separate decision, even one that
builds on an earlier one or involves the same system (a caching layer for a
service built earlier is a separate decision from building it), or a question
about how to carry a decision out. When unsure, 0, with any relation."""
LINK_SCHEMA = {
    "type": "object",
    "properties": {
        "refers_to": {"type": "integer"},
        "relation": {"type": "string", "enum": ["changes", "questions", "restates"]},
    },
    "required": ["refers_to", "relation"],
    "additionalProperties": False,
}
# The stance a linked candidate takes when extraction couldn't know what it revisits.
LINKED_STANCE = {"changes": "revises", "questions": "questions", "restates": "restates"}


@dataclass
class GroupStats:
    asks: int = 0  # borderline pairs asked about this run
    unchecked: int = 0  # borderline pairs left for a later run (over MAX_ASKS)
    linked: int = 0  # revisits joined to the earlier decision they're about
    link_asks: int = 0  # revisits asked about this run
    links_unchecked: int = 0  # revisits left for a later run (over MAX_LINKS)


def _describe(c: dict) -> str:
    return (
        f"{c['type']} on {c['ts_iso'][:10]} in #{c['channel']}\nsubject: {c['subject']}\n"
        f"statement: {c['statement']}\nscope: {c['scope'] or '-'}\nsystems: {', '.join(c['systems']) or '-'}"
    )


def group(
    candidates: list[dict], model: Model | None, *, gap_days: int = 14, asked: dict[str, str] | None = None
) -> tuple[list[Cluster], GroupStats]:
    """Clusters in order of first appearance, and what the model was asked. `asked`
    caches answers between runs, so a later run asks only what's new or was left
    over a budget."""
    for c in candidates:
        c["ts_iso"] = datetime.fromtimestamp(float(c["ts"]), tz=timezone.utc).isoformat()
    parent = list(range(len(candidates)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        a, b = find(i), find(j)
        if a != b:
            parent[max(a, b)] = min(a, b)

    for c in candidates:  # word sets once, not once per pair
        c["_words"] = frozenset(words(c["subject"]))
        c["_systems"] = frozenset(s.casefold() for s in c["systems"])
    # The same subject, word for word, is the same decision (or commitment).
    same_subject: dict[tuple, int] = {}
    for i, c in enumerate(candidates):
        if c["_words"]:
            j = same_subject.setdefault((c["type"], c["_words"]), i)
            if j != i:
                union(j, i)
    # Otherwise compare only candidates that share a subject word, a pair of
    # subject words, or a system. A word shared by hundreds of items says little
    # alone, so for those only the pairs count.
    index: dict[object, list[int]] = {}
    for i, c in enumerate(candidates):
        keys = set(c["_words"]) | {("sys", s) for s in c["_systems"]}
        keys |= set(combinations(sorted(c["_words"]), 2))
        for k in keys:
            index.setdefault(k, []).append(i)
    pairs = set()
    for ids in index.values():
        if len(ids) <= 200:
            pairs.update(combinations(ids, 2))

    asked = asked if asked is not None else {}
    prefix = (model.name if model else "") + "|"
    conflicts: set[tuple[int, int]] = set()
    borderline = []
    for i, j in sorted(pairs):
        a, b = candidates[i], candidates[j]
        if a["type"] != b["type"]:
            continue
        s = similarity(a, b)
        need = COMMITMENT_SAME if a["type"] == "commitment" else SAME
        if s >= need:
            union(i, j)
        elif a["type"] == "decision" and s >= BORDERLINE:
            borderline.append((s, i, j))
    # Ask about the most similar pairs first, so the budget goes where it matters,
    # several at a time; then apply the answers in that order.
    borderline.sort(reverse=True)
    to_ask = []
    unchecked = 0
    for _, i, j in borderline:  # at most MAX_ASKS new questions a run; answers already cached are free
        key = prefix + pair_key(candidates[i], candidates[j])
        if key not in asked and model is not None:
            if len(to_ask) < MAX_ASKS:
                to_ask.append((key, candidates[i], candidates[j]))
            else:
                unchecked += 1

    def ask(item):
        key, a, b = item
        try:
            return key, model.complete_json(
                ASK_SYSTEM, f"A:\n{_describe(a)}\n\nB:\n{_describe(b)}", ASK_SCHEMA, max_tokens=2000
            ).get("relation")
        except ModelError as e:
            if e.fatal:
                raise
            return key, None

    stats = GroupStats(unchecked=unchecked)
    if to_ask:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for key, rel in pool.map(ask, to_ask):
                if rel in ("same", "conflict", "different"):
                    asked[key] = rel
                    stats.asks += 1
    for _, i, j in borderline:
        rel = asked.get(prefix + pair_key(candidates[i], candidates[j]))
        if rel == "same":
            union(i, j)
        elif rel == "conflict":
            conflicts.add((i, j))
    if model is not None:
        _link_revisits(candidates, find, union, model, asked, prefix, stats)

    members: dict[int, list[int]] = {}
    for i in range(len(candidates)):
        members.setdefault(find(i), []).append(i)
    clusters = []
    by_member: dict[int, Cluster] = {}
    for root in sorted(members):
        cs = sorted((candidates[i] for i in members[root]), key=lambda c: (float(c["ts"]), c["id"]))
        if cs[0]["type"] == "decision":
            for c in cs[1:]:
                if c["type"] == "question":  # a question about a decision doubts it, however it was found
                    c["stance"] = "questions"
        cl = Cluster(id=cluster_id(cs), type=cs[0]["type"], candidates=cs)
        find_reopenings(cl, gap_days)
        clusters.append(cl)
        for i in members[root]:
            by_member[i] = cl
    for i, j in conflicts:
        a, b = by_member[i], by_member[j]
        if a is not b:
            a.conflicts.append(b.id) if b.id not in a.conflicts else None
            b.conflicts.append(a.id) if a.id not in b.conflicts else None
    clusters.sort(key=lambda c: (float(c.first["ts"]), c.id))
    for c in candidates:
        c.pop("_words", None)
        c.pop("_systems", None)
    return clusters, stats


def _link_revisits(
    candidates: list[dict], find, union, model: Model, asked: dict[str, str], prefix: str, stats: GroupStats
) -> None:
    """A revisit of an earlier decision ("switching back to Redis", "are we still sure
    about Postgres?") is often worded too differently to be grouped with it by subject
    words, and extraction, which reads a few conversations at a time, usually calls it
    new. For each decision or question with nothing earlier in its group, offer the
    model the closest earlier decisions and join it to the one it names, taking the
    stance the model gives when extraction's was "new". Earlier decisions qualify by
    a shared subject word or system; for a candidate extraction already marked as a
    revisit, a shared topic is enough. Cached by the candidate and the list offered."""
    dec = [i for i, c in enumerate(candidates) if c["type"] == "decision"]
    asks = [i for i, c in enumerate(candidates) if c["type"] in ("decision", "question")]
    earliest: dict[int, float] = {}
    for i in asks:
        r = find(i)
        earliest[r] = min(earliest.get(r, float("inf")), float(candidates[i]["ts"]))
    todo = []
    for i in asks:
        c = candidates[i]
        if float(c["ts"]) > earliest[find(i)]:
            continue  # already grouped with something earlier
        marked = c["type"] == "decision" and c["stance"] in LINK_STANCES
        ts, root = float(c["ts"]), find(i)
        scored = []
        for j in dec:
            o = candidates[j]
            if float(o["ts"]) >= ts or find(j) == root:
                continue
            same_topic = bool(c.get("topic")) and c.get("topic") == o.get("topic")
            shares = c["_words"] & o["_words"] or c["_systems"] & o["_systems"]
            if not (shares or (marked and same_topic)):
                continue
            scored.append((similarity(c, o) + (0.1 if same_topic else 0.0), -float(o["ts"]), j))
        if not scored:
            continue
        best: dict[int, int] = {}  # one entry per group: its closest mention
        for _score, _, j in sorted(scored, reverse=True):
            best.setdefault(find(j), j)
            if len(best) == SHORTLIST:
                break
        offered = list(best.values())
        key = (
            prefix
            + "revisit|"
            + c["id"]
            + "|"
            + hashlib.sha256("\0".join(sorted(candidates[j]["id"] for j in offered)).encode()).hexdigest()[:12]
        )
        todo.append((key, i, offered))

    def ask(item):
        key, i, offered = item
        listing = "\n\n".join(f"{n}. {_describe(candidates[j])}" for n, j in enumerate(offered, 1))
        try:
            got = model.complete_json(
                LINK_SYSTEM,
                f"{candidates[i]['type'].capitalize()}:\n{_describe(candidates[i])}\n\n"
                "Earlier decisions:\n\n" + listing,
                LINK_SCHEMA,
                max_tokens=500,
            )
        except ModelError as e:
            if e.fatal:
                raise
            return key, None
        n, rel = got.get("refers_to"), got.get("relation")
        if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= len(offered):
            return key, None
        if not n:
            return key, ""
        if rel not in LINKED_STANCE:
            return key, None
        return key, candidates[offered[n - 1]]["id"] + "|" + rel

    new = [t for t in todo if t[0] not in asked]
    stats.links_unchecked = max(0, len(new) - MAX_LINKS)
    if new[:MAX_LINKS]:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for key, ans in pool.map(ask, new[:MAX_LINKS]):
                if ans is not None:
                    asked[key] = ans
                    stats.link_asks += 1
                else:  # failed or unusable: asked again next run
                    stats.links_unchecked += 1
    by_id = {c["id"]: n for n, c in enumerate(candidates)}
    for key, i, _ in todo:
        target, _, rel = (asked.get(key) or "").partition("|")
        j = by_id.get(target)
        if j is not None and find(i) != find(j):
            union(i, j)
            stats.linked += 1
            c = candidates[i]
            if c["type"] == "question" or c["stance"] == "new":
                c["stance"] = "questions" if c["type"] == "question" else LINKED_STANCE[rel]


def cluster_id(cs: list[dict], salt: str = "") -> str:
    """From the earliest mention in time (its ID comes from its content), so it
    stays the same across runs while that mention does."""
    first = min(cs, key=lambda c: (float(c["ts"]), c["id"]))
    prefix = {"decision": "D-", "question": "Q-"}.get(first["type"], "C-")
    return prefix + hashlib.sha256((salt + first["id"]).encode()).hexdigest()[:8]


def pair_key(a: dict, b: dict) -> str:
    x, y = sorted((a["id"], b["id"]))
    return f"{x}|{y}"


def find_reopenings(cl: Cluster, gap_days: int) -> None:
    """A mention that revisits the decision (revises, reverses, questions it, or
    decides it differently) is a reopening when it comes at least `gap_days` after
    the decision as it last stood (first made, last reopened, or last settled), or
    at least a day after a message that treated it as settled ("final call",
    "as we decided").

    A later "new" decision that says the same thing is a restatement, not a
    reopening: one batch of conversations can't know about another. After a
    reopening, a restatement or a new decision on it settles it again; a question
    doesn't. The messages that settled it are kept for the report's timeline."""
    gap = gap_days * 86400
    cl.reopenings, cl.settlers, cl.settled_after_last_reopening = [], [], False
    if cl.type == "question":  # asked again is counted, not reopened
        return
    anchor = None  # time of the decision as it last stood
    statement = frozenset()
    settled_at = None
    cl.reopenings = []
    cl.settlers = []
    cl.settled_after_last_reopening = False
    for c in cl.candidates:
        t = float(c["ts"])
        stance = c["stance"]
        said = frozenset(words(c["statement"]))
        if anchor is None:
            anchor, statement = t, said
            settled_at = t if stance == "settles" else None
            continue
        if stance == "new" and _same(said, statement):
            stance = "restates"
        revisits = stance in REOPENING_STANCES
        if revisits and (t - anchor >= gap or (settled_at is not None and t - settled_at >= 86400)):
            cl.reopenings.append(c)
            anchor, statement, settled_at = t, said or statement, None
            cl.settled_after_last_reopening = False
        elif stance in ("settles", "restates") or (cl.reopenings and stance in ("new", "revises", "reverses")):
            anchor, settled_at = t, t
            if stance != "restates" and said:
                statement = said
            if cl.reopenings:
                cl.settled_after_last_reopening = True
                cl.settlers.append(c["id"])


def _same(a: frozenset, b: frozenset) -> bool:
    return bool(a and b) and len(a & b) / len(a | b) >= 0.5
