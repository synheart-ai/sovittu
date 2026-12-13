"""The year's story beyond counts: topics, what came back, clashes, open
questions, the decision of the year, a decision style, and three calls to make.

Plain code over confirmed items (as `results.metrics` is) and the topic themes.
Every rule is here and documented in docs/share.md; nothing asks a model.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sovittu.analysis.results import Item, metrics, share_of
from sovittu.pipeline import topics as topics_mod
from sovittu.pipeline.group import SAME, similarity, words

QUARTERS = ("Q1", "Q2", "Q3", "Q4")


@dataclass
class Clash:
    ids: list[str]  # confirmed decisions that may contradict each other, in time order
    topic: str
    open: bool  # any side still open (not marked settled)

    @property
    def three_way(self) -> bool:
        return len(self.ids) >= 3


@dataclass
class Question:
    id: str
    raised: int  # times asked (mentions in its cluster)
    first_ts: str
    last_ts: str
    askers: list[str]  # pseudonyms, most frequent first
    topic: str


@dataclass
class Insights:
    topics: list[tuple[str, list[str]]] = field(default_factory=list)  # theme → decision IDs, biggest first
    top_topic_by_quarter: dict[str, str] = field(default_factory=dict)  # "2026-Q1" → theme, in time order
    on_repeat: dict | None = None  # {"topic", "plays", "tracks": [{"id", "ts", "kind"}]}
    clashes: list[Clash] = field(default_factory=list)
    open_questions: list[Question] = field(default_factory=list)
    answered_questions: int = 0
    decision_of_the_year: str | None = None
    style: dict = field(default_factory=dict)
    three_calls: list[dict] = field(default_factory=list)


def _date(ts: str) -> date:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date()


def item_topic(i: Item, mapping: dict[str, str]) -> str:
    return topics_mod.of(i.cluster.candidates, mapping)


def build(items: list[Item], mapping: dict[str, str], settings: dict) -> Insights:
    m = metrics(items)
    by_id = {i.id: i for i in items}
    dec = [by_id[x] for x in m.decisions]
    out = Insights()
    topic = {i.id: item_topic(i, mapping) for i in items}

    # What filled the year
    per: dict[str, list[str]] = {}
    for i in dec:
        if topic[i.id]:
            per.setdefault(topic[i.id], []).append(i.id)
    out.topics = sorted(per.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    by_q: dict[str, Counter] = {}
    for i in dec:
        if topic[i.id]:
            d = _date(i.cluster.first["ts"])
            by_q.setdefault(f"{d.year}-{QUARTERS[(d.month - 1) // 3]}", Counter())[topic[i.id]] += 1
    for q in sorted(by_q):
        best = max(by_q[q].values())
        out.top_topic_by_quarter[q] = min(k for k, v in by_q[q].items() if v == best)

    # On repeat: the theme whose decisions came back most
    plays = Counter()
    for i in dec:
        if topic[i.id]:
            plays[topic[i.id]] += len(i.cluster.reopenings)
    if plays and max(plays.values()) > 0:
        best = max(plays.values())
        t = min(k for k, v in plays.items() if v == best)
        tracks = []
        for i in dec:
            if topic[i.id] != t:
                continue
            tracks.append({"id": i.id, "ts": i.cluster.first["ts"], "kind": "decided"})
            tracks += [{"id": i.id, "ts": c["ts"], "kind": "reopened"} for c in i.cluster.reopenings]
        tracks.sort(key=lambda x: (float(x["ts"]), x["id"]))
        out.on_repeat = {"topic": t, "plays": best, "tracks": tracks}

    # Clashes: confirmed decisions that may contradict each other, joined into groups
    ids = set(m.decisions)
    parent = {x: x for x in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in dec:
        for other in i.live_conflicts:
            if other in ids:
                parent[find(i.id)] = find(other)
    groups: dict[str, list[str]] = {}
    for i in dec:
        if i.live_conflicts and any(o in ids for o in i.live_conflicts):
            groups.setdefault(find(i.id), []).append(i.id)
    for members in groups.values():
        if len(members) < 2:
            continue
        members.sort(key=lambda x: (float(by_id[x].cluster.first["ts"]), x))
        t = Counter(topic[x] for x in members if topic[x])
        out.clashes.append(
            Clash(
                members,
                max(sorted(t), key=lambda k: t[k]) if t else "",
                any(by_id[x].settled is not True for x in members),
            )
        )
    out.clashes.sort(key=lambda c: (-len(c.ids), not c.open, float(by_id[c.ids[0]].cluster.first["ts"])))

    # Open questions: confirmed, not marked answered in review, and no confirmed
    # decision on the same subject since it was last asked. "Still open" in review wins.
    answers = [i for i in items if i.cluster.type == "decision" and i.counted]
    index: dict[str, list[Item]] = {}
    for d in answers:
        for w in words(d.cluster.first["subject"]):
            index.setdefault(w, []).append(d)
    for q in (i for i in items if i.cluster.type == "question" and i.counted):
        c = q.cluster
        last = float(c.candidates[-1]["ts"])
        near = {d.id: d for x in c.candidates for w in words(x["subject"]) for d in index.get(w, [])}.values()
        if q.settled is not None:
            answered = q.settled
        else:
            answered = any(
                float(b["ts"]) >= last and any(answers_question(a, b) for a in c.candidates)
                for d in near
                for b in d.cluster.candidates
            )
        if answered:
            out.answered_questions += 1
            continue
        askers = Counter(x.get("made_by", "") for x in c.candidates)
        askers.pop("", None)
        out.open_questions.append(
            Question(
                q.id,
                len(c.candidates),
                c.first["ts"],
                c.candidates[-1]["ts"],
                [k for k, _ in sorted(askers.items(), key=lambda kv: (-kv[1], kv[0]))],
                topic[q.id],
            )
        )
    out.open_questions.sort(key=lambda q: (-q.raised, float(q.first_ts), q.id))

    # Decision of the year: carried out, and the most talked about across places
    def weight(i: Item) -> tuple:
        c = i.cluster
        return (
            2 * len(c.channels)
            + len(c.reopenings)
            + 0.5 * len(c.candidates)
            + (1 if any(e["kind"] == "linked" for e in i.evidence.items) else 0),
            -float(c.first["ts"]),
        )

    done = [i for i in dec if i.proof_status == "done"]
    if done:
        out.decision_of_the_year = max(done, key=weight).id

    out.style = style(m, len(dec), len(out.topics), len(out.open_questions), settings)
    out.three_calls = _three_calls(out, by_id, m.to_settle, topic)
    return out


def answers_question(q: dict, d: dict) -> bool:
    """A decision answers a question about the same subject: most subject words
    shared, or every word of the shorter subject (two or more) in the longer."""
    a, b = words(q["subject"]), words(d["subject"])
    if not a or not b:
        return False
    small, big = sorted((a, b), key=len)
    return len(a & b) / len(a | b) >= 0.5 or (len(small) >= 2 and small <= big) or similarity(q, d) >= SAME


def _score(x: float) -> int:
    return max(1, min(10, int(x + 0.5)))  # halves round up


def style(m, decisions: int, n_topics: int, open_questions: int, settings: dict) -> dict:
    """Five scores from 1 to 10, and a line picked by rules from them. The scales
    are fixed (docs/share.md), so two teams' scores mean the same thing."""
    if not decisions:
        return {}
    days = (date.fromisoformat(settings["until"]) - date.fromisoformat(settings["since"])).days + 1
    weeks = max(1.0, days / 7)
    done, checkable = share_of(m, "decision", "done")
    acted = done / checkable if checkable else 0.0
    scores = {
        "pace": _score(decisions / weeks),  # decisions a week; 10 or more a week is 10
        "follow_through": _score(10 * acted),  # share of checkable decisions carried out
        "revisits": _score(10 * min(1.0, 5 * len(m.reopened) / decisions)),  # a fifth reopened is 10
        "breadth": _score(10 * min(1.0, n_topics / topics_mod.MAX_THEMES)),  # themes the year covered
        "open_questions": _score(10 * min(1.0, 4 * open_questions / decisions)),  # one per four decisions is 10
    }
    p, f, r, q = scores["pace"], scores["follow_through"], scores["revisits"], scores["open_questions"]
    if p >= 7 and r >= 7:
        line = "Ships first, argues later."
    elif p >= 7 and f >= 7:
        line = "Decides fast, follows through."
    elif f >= 7 and r <= 3:
        line = "Says it, does it."
    elif r >= 7:
        line = "Comes back to the big calls."
    elif q >= 7:
        line = "Asks more than it answers."
    elif p <= 3 and f >= 5:
        line = "Slow to decide, sure to deliver."
    elif p <= 3:
        line = "Takes its time."
    else:
        line = "Steady deciders."
    return {"scores": scores, "line": line}


def _three_calls(ins: Insights, by_id: dict, to_settle: list[str], topic: dict) -> list[dict]:
    """The open questions, clashes and open decisions most worth settling first:
    asked most, bigger, reopened more, and older first."""
    pool = []
    for q in ins.open_questions:
        pool.append(
            (
                2 * q.raised,
                -float(q.first_ts),
                {"kind": "question", "ids": [q.id], "raised": q.raised, "since": q.first_ts, "topic": q.topic},
            )
        )
    in_clash = set()
    for c in ins.clashes:
        if not c.open:
            continue
        in_clash.update(c.ids)
        reo = sum(len(by_id[x].cluster.reopenings) for x in c.ids)
        pool.append(
            (
                3 * len(c.ids) + reo,
                -float(by_id[c.ids[0]].cluster.first["ts"]),
                {"kind": "clash", "ids": c.ids, "since": by_id[c.ids[0]].cluster.first["ts"], "topic": c.topic},
            )
        )
    for x in to_settle:
        if x in in_clash:
            continue
        i = by_id[x]
        pool.append(
            (
                2 * len(i.cluster.reopenings) + 1,
                -float(i.cluster.first["ts"]),
                {
                    "kind": "decision",
                    "ids": [x],
                    "reopenings": len(i.cluster.reopenings),
                    "since": i.cluster.first["ts"],
                    "topic": topic[x],
                },
            )
        )
    pool.sort(key=lambda p: (-p[0], -p[1]), reverse=False)
    return [p[2] for p in pool[:3]]
