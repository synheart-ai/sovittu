"""Score what the extraction step found against the scenario's answer key.

A candidate is matched to a labelled item when they share a source message, one
candidate per item, preferring a candidate of a type the key accepts. Then:

- true positive: a required item matched by a candidate of an accepted type;
- false negative: a required item with no such match;
- false positive: a candidate matched to an item with a type the key doesn't
  accept, or one whose messages hold only a hard negative or no label at all.

Gray-zone items (`required=False`) and further candidates for an item already
matched (the grouping step merges those) count neither way.

Reopenings are scored as the report shows them, after Sovittu's grouping step:
a revisit counts when its decision group lists it as a reopening and that group
holds the decision it revisits. A reopening shown for anything else is a false
reopening. The extraction step's stance alone doesn't decide this: grouping
can join a revisit labelled "new" to its decision, and a revisit reported as a
question never joins one.

The lenient score forgives citations: a false positive of an accepted type, in
the same conversation as a required item still unmatched, is counted as finding
it. The gap between the two scores is the share of right findings that cite the
wrong message, which matters because Sovittu links every item to its sources.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from bench.scenario import TYPES, Item, Key, chain_root, first_decision


@dataclass
class Score:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    candidates: int = 0
    duplicates: int = 0
    gray: int = 0
    rescued: int = 0  # false positives the lenient score counts as found (right type, wrong message)
    negatives_hit: int = 0  # hard negatives with a candidate on them
    negatives: int = 0
    by_type: dict = field(default_factory=dict)  # expected type → [found, of]
    confusion: dict = field(default_factory=dict)  # expected type → Counter of what was reported
    stance: list = field(default_factory=lambda: [0, 0])  # right, of
    reopenings: list = field(default_factory=lambda: [0, 0])  # shown as a reopening of the right decision, of
    false_reopenings: list = field(default_factory=list)  # statements shown as reopenings that aren't
    due: list = field(default_factory=lambda: [0, 0])  # right date, of
    misses: list = field(default_factory=list)  # item ids
    false_positives: list = field(default_factory=list)  # (statement, why)

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    @property
    def lenient_precision(self) -> float:
        tp = self.tp + self.rescued
        return tp / (tp + self.fp - self.rescued) if tp + self.fp - self.rescued else 0.0

    @property
    def lenient_recall(self) -> float:
        return (self.tp + self.rescued) / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def lenient_f1(self) -> float:
        p, r = self.lenient_precision, self.lenient_recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def as_dict(self) -> dict:
        return {
            "precision": round(self.precision, 3),
            "recall": round(self.recall, 3),
            "f1": round(self.f1, 3),
            "lenient": {
                "precision": round(self.lenient_precision, 3),
                "recall": round(self.lenient_recall, 3),
                "f1": round(self.lenient_f1, 3),
                "rescued": self.rescued,
            },
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "candidates": self.candidates,
            "duplicates": self.duplicates,
            "gray": self.gray,
            "negatives_hit": self.negatives_hit,
            "negatives": self.negatives,
            "recall_by_type": {t: {"found": f, "of": n} for t, (f, n) in self.by_type.items()},
            "confusion": {t: dict(c) for t, c in self.confusion.items()},
            "stance": {"right": self.stance[0], "of": self.stance[1]},
            "reopenings": {"found": self.reopenings[0], "of": self.reopenings[1]},
            "false_reopenings": self.false_reopenings,
            "due": {"right": self.due[0], "of": self.due[1]},
            "misses": self.misses,
            "false_positives": [{"statement": s, "why": w} for s, w in self.false_positives],
        }


def score(key: Key, candidates: list[dict], clusters: list | None = None) -> Score:
    """`clusters` is what the grouping step made of `candidates`; without it,
    reopenings aren't scored."""
    positives = [i for i in key.items if i.kind != "none"]
    negatives = [i for i in key.items if i.kind == "none"]
    s = Score(candidates=len(candidates), negatives=len(negatives))
    srcs = [frozenset(c.get("sources") or ()) for c in candidates]

    pairs = []
    for ci, c in enumerate(candidates):
        for ii, item in enumerate(positives):
            shared = len(srcs[ci] & item.sources)
            if shared:
                pairs.append(((c.get("type") in item.accepted, item.required, shared), ci, ii))
    pairs.sort(key=lambda p: (p[0], -p[1], -p[2]), reverse=True)
    item_of: dict[int, int] = {}  # candidate → item
    cand_of: dict[int, int] = {}  # item → candidate
    for _, ci, ii in pairs:
        if ci not in item_of and ii not in cand_of:
            item_of[ci], cand_of[ii] = ii, ci

    wrong: list[int] = []  # candidates counted as false positives
    for ci, c in enumerate(candidates):
        if ci in item_of:
            item = positives[item_of[ci]]
            if not item.required:
                s.gray += 1
            elif c.get("type") not in item.accepted:
                s.fp += 1
                wrong.append(ci)
                s.false_positives.append((c.get("statement", ""), f"type {c.get('type')}, expected {item.kind}"))
            continue
        if any(srcs[ci] & i.sources for i in positives):
            s.duplicates += 1
            continue
        s.fp += 1
        wrong.append(ci)
        on = [i for i in negatives if srcs[ci] & i.sources]
        s.false_positives.append((c.get("statement", ""), f"hard negative: {on[0].note}" if on else "unlabelled"))
    s.negatives_hit = sum(1 for i in negatives if any(src & i.sources for src in srcs))

    s.by_type = {t: [0, 0] for t in TYPES}
    s.confusion = {t: Counter() for t in TYPES}
    for ii, item in enumerate(positives):
        if not item.required:
            continue
        c = candidates[cand_of[ii]] if ii in cand_of else None
        got = c.get("type") if c else None
        right = got in item.accepted
        s.by_type[item.kind][1] += 1
        s.confusion[item.kind][got or "missed"] += 1
        if right:
            s.tp += 1
            s.by_type[item.kind][0] += 1
        else:
            s.fn += 1
            s.misses.append(item.id)
        _details(s, item, c, right)

    # Lenient: each false positive may stand for one unmatched required item of an
    # accepted type in its conversation.
    open_items = [
        i
        for ii, i in enumerate(positives)
        if i.required and not (ii in cand_of and candidates[cand_of[ii]].get("type") in i.accepted)
    ]
    for ci in wrong:
        convs = {key.conversation_of.get(ts) for ts in srcs[ci]}
        hit = next(
            (i for i in open_items if i.conversation in convs and candidates[ci].get("type") in i.accepted), None
        )
        if hit is not None:
            open_items.remove(hit)
            s.rescued += 1
    if clusters is not None:
        _reopenings(s, key, clusters)
    return s


def _details(s: Score, item: Item, c: dict | None, right: bool) -> None:
    if item.stances:
        s.stance[1] += 1
        if right and c.get("stance") in item.stances:
            s.stance[0] += 1
    if item.kind == "commitment" and item.due:
        s.due[1] += 1
        if right and c.get("due") == item.due:
            s.due[0] += 1


def _reopenings(s: Score, key: Key, clusters: list) -> None:
    revisits = [i for i in key.items if i.reopens]
    for item in revisits:
        if "new" in item.stances or not item.required:
            continue  # optional: showing it as a reopening is fine, and so is not
        s.reopenings[1] += 1
        decision = first_decision(key, chain_root(key, item.reopens))
        if any(
            set(r["sources"]) & item.sources and any(set(c["sources"]) & decision.sources for c in cl.candidates)
            for cl in clusters
            for r in cl.reopenings
        ):
            s.reopenings[0] += 1
    for cl in clusters:
        for r in cl.reopenings:
            if not any(set(r["sources"]) & i.sources for i in revisits):
                s.false_reopenings.append(r.get("statement", ""))


def mean(scores: list[Score]) -> dict:
    """Averages over runs, with the range, for the summary table."""
    out = {}
    for name in ("precision", "recall", "f1", "lenient_precision", "lenient_recall", "lenient_f1"):
        vals = [getattr(x, name) for x in scores]
        out[name] = {"mean": round(sum(vals) / len(vals), 3), "min": round(min(vals), 3), "max": round(max(vals), 3)}
    for name, vals in (
        ("reopenings_found", [x.reopenings[0] for x in scores]),
        ("false_reopenings", [len(x.false_reopenings) for x in scores]),
    ):
        out[name] = {"mean": round(sum(vals) / len(vals), 2), "min": min(vals), "max": max(vals)}
    out["reopenings_of"] = scores[0].reopenings[1]
    return out
