"""What `audit` found, your review choices, and the numbers built from both.

`results.json` holds the candidates and the clusters as audit grouped them.
`review.json` holds your choices: a status per cluster (confirmed or rejected),
settled or unsettled, merges and splits. `resolve` applies the choices and
recomputes reopenings and evidence, and `metrics` computes every number in the
report from the confirmed clusters, in plain code.
"""

from __future__ import annotations

import hashlib
import json
import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

from sovittu.files import load_json, write_private
from sovittu.inputs import emoji as emoji_mod
from sovittu.pipeline import classify as cls_mod
from sovittu.pipeline import evidence as ev_mod
from sovittu.pipeline.group import Cluster, cluster_id, find_reopenings

CONFIRMED, REJECTED, PENDING = "confirmed", "rejected", "pending"
CHECKABLE_STATUSES = cls_mod.CHECKABLE


def units_digest(cache: Path) -> str:
    h = hashlib.sha256()
    with (cache / "units.jsonl").open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def save_results(cache: Path, *, candidates: list[dict], clusters: list[Cluster], settings: dict) -> int:
    """Write what audit found. Returns how many earlier review choices match nothing now."""
    data = {
        "candidates": candidates,
        "clusters": [
            {"id": c.id, "members": [x["id"] for x in c.candidates], "conflicts": c.conflicts} for c in clusters
        ],
    }
    set_aside = _carry_review(cache, data)
    settings = {**settings, "units": units_digest(cache)}
    write_private(cache / "results.json", json.dumps({"settings": settings, **data}, ensure_ascii=False))
    return set_aside


def anchor(c: dict) -> str:
    """Where a mention was found: its channel, type and source messages, not its
    wording, so a re-run that words it differently still finds it."""
    if not c.get("sources") or not c.get("unit"):
        return c["id"]
    return "\0".join([c["unit"].split(":", 1)[0], c["type"], *sorted(c["sources"])])


def _anchors(data: dict, ops: list) -> dict[str, list[str]]:
    """Cluster ID → its mentions' anchors, after your merges and splits."""
    cands = {c["id"]: c for c in data["candidates"]}
    groups = replay(data, ops)[0]
    return {cid: sorted({anchor(cands.get(m) or {"id": m}) for m in ms}) for cid, ms in groups.items()}


def _carry_review(cache: Path, data: dict) -> int:
    """Keep your review choices across runs. A choice stays with its cluster ID while
    that cluster (after your merges and splits) is found again; otherwise it moves to
    the new cluster holding most of its mentions (by `anchor`), or failing that to the one
    sharing most of its source messages (a re-run may word or group a mention differently),
    when that cluster has no choice of its own and is about the choice's mentions (its
    first mention, or most of its source messages, are the choice's own), and the merges
    and splits naming it move along. A choice that
    matches nothing is set aside in `orphaned`, counted nowhere, and comes back if a
    later run finds its mentions again. Returns how many are set aside."""
    review = load_review(cache)
    orphaned = review["orphaned"]
    if not (review["status"] or review["settled"] or orphaned):
        return 0
    ops = review["ops"]
    for op in ops:  # a merged item's choices went with the merge
        if op[0] == "merge":
            review["status"].pop(op[2], None)
            review["settled"].pop(op[2], None)
            orphaned.pop(op[2], None)
    anchors = review["anchors"]
    old = load_json(cache / "results.json", None)
    if old is not None:  # what each choice was about, in the run it was made on
        for cid, anc in _anchors(old, ops).items():
            if cid in review["status"] or cid in review["settled"]:
                anchors[cid] = anc
    new = _anchors(data, ops)
    cands = {c["id"]: c for c in data["candidates"]}
    first = {  # each item's earliest mention, which its ID comes from (members are in time order)
        cl["id"]: anchor(cands.get(cl["members"][0]) or {"id": cl["members"][0]})
        for cl in data["clusters"]
        if cl.get("members")
    }
    home: dict[str, list[str]] = {}
    for cid, anc in new.items():
        for a in anc:
            home.setdefault(a, []).append(cid)
    loose = {
        cid: {"status": review["status"].pop(cid, None), "settled": review["settled"].pop(cid, None)}
        for cid in sorted(set(review["status"]) | set(review["settled"]))
        if cid not in new
    }
    loose.update({cid: v for cid, v in orphaned.items() if cid not in loose})
    orphaned.clear()
    by_message: dict[str, list[str]] = {}
    for cid, anc in new.items():
        for m in sorted({m for a in anc for m in _messages(a)}):
            by_message.setdefault(m, []).append(cid)
    renamed: dict[str, str] = {}

    def by_anchor(cid: str) -> str | None:
        if cid in new:
            return cid
        mine = anchors.get(cid, [])
        votes = Counter(x for a in mine for x in home.get(a, []))
        if not votes:
            return None
        best, n = min(votes.items(), key=lambda kv: (-kv[1], kv[0]))
        return best if n * 2 > len(mine) else None  # else no new cluster holds most of it

    def place(cid: str, choice: dict, target: str | None) -> bool:
        if target is None or any(target in review[k] for k in ("status", "settled")):
            return False
        if target != cid:
            # Only onto an item this choice is about: one whose first mention is among
            # its own, or most of whose source messages are its own. A later "new
            # decision" joined to the decision it revisits must not hand that decision
            # its "rejected".
            mine = {m for a in anchors.get(cid, []) for m in _messages(a)}
            theirs = {m for a in new[target] for m in _messages(a)}
            head = set(_messages(first.get(target, "")))
            owns_head = bool(head) and head <= mine
            if theirs and not owns_head and len(mine & theirs) * 2 <= len(theirs):
                return False
            if choice["status"] == "rejected" and not owns_head:
                return False  # a rejected revisit, however long, never rejects the decision it revisits
        for key in ("status", "settled"):
            if choice[key] is not None:
                review[key][target] = choice[key]
        anchors[target] = new[target]
        if target != cid:
            renamed[cid] = target
        return True

    # Exact homes first, for every choice, so a looser match never takes an item that
    # another choice's own mentions point to; then the source-message fallback.
    unplaced = {cid: choice for cid, choice in loose.items() if not place(cid, choice, by_anchor(cid))}
    for cid, choice in unplaced.items():
        mine = {m for a in anchors.get(cid, []) for m in _messages(a)}
        if not place(cid, choice, _sharing_most(mine, by_message)):
            orphaned[cid] = choice
    for op in ops:
        if op[0] == "merge":
            op[1], op[2] = renamed.get(op[1], op[1]), renamed.get(op[2], op[2])
        elif op[0] == "split":
            op[1] = renamed.get(op[1], op[1])
    keep = set(review["status"]) | set(review["settled"]) | set(orphaned)
    review["anchors"] = {k: v for k, v in anchors.items() if k in keep}
    save_review(cache, review)
    return len(orphaned)


def _messages(anchor_: str) -> list[str]:
    """The source messages behind an anchor, each with its channel and type."""
    parts = anchor_.split("\0")
    return [f"{parts[0]}\0{parts[1]}\0{m}" for m in parts[2:]] if len(parts) > 2 else []


def _sharing_most(messages: set[str], by_message: dict[str, list[str]]) -> str | None:
    """The one new cluster holding most of these messages (more than half); else None."""
    votes = Counter(x for m in messages for x in by_message.get(m, []))
    top = votes.most_common(2)
    if not top or (len(top) > 1 and top[1][1] == top[0][1]) or top[0][1] * 2 <= len(messages):
        return None
    return top[0][0]


def replay(data: dict, ops: list) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, list[str]]]:
    """Audit's clusters with your merges and splits replayed in order:
    (cluster ID → member IDs, cluster ID → conflicts, kept ID → merged IDs)."""
    cands = {c["id"]: c for c in data["candidates"]}
    groups: dict[str, list[str]] = {c["id"]: list(c["members"]) for c in data["clusters"]}
    conflicts = {c["id"]: list(c["conflicts"]) for c in data["clusters"]}
    merged_from: dict[str, list[str]] = {}
    for op in ops:
        if op[0] == "split" and op[1] in groups:
            cid, moved = op[1], op[2]
            moved = [m for m in moved if m in groups[cid]]
            rest = [m for m in groups[cid] if m not in moved]
            if moved and rest:
                groups[cid] = rest
                new = cluster_id([cands[m] for m in moved if m in cands], salt="split:" + cid)
                if new in groups:
                    continue
                groups[new] = moved
                conflicts[new] = []
            continue
        if op[0] != "merge":
            continue
        keep, gone = op[1], op[2]
        if keep in groups and gone in groups and keep != gone and keep[:2] == gone[:2]:
            groups[keep] += groups.pop(gone)
            conflicts[keep] = sorted(set(conflicts.get(keep, []) + conflicts.pop(gone, [])) - {keep, gone})
            merged_from.setdefault(keep, []).append(gone)
            for other in conflicts.values():
                if gone in other:
                    other[other.index(gone)] = keep
    return groups, conflicts, merged_from


def load_review(cache: Path) -> dict:
    r = load_json(cache / "review.json", {})
    r.setdefault("status", {})  # cluster ID → confirmed | rejected
    r.setdefault("settled", {})  # cluster ID → true (settled) | false (unsettled)
    # Merges and splits, replayed in the order you made them:
    # ["merge", kept ID, merged ID] or ["split", cluster ID, [candidate IDs moved out]]
    r.setdefault("ops", [])
    r.setdefault("orphaned", {})  # cluster ID → {status, settled}: choices nothing in this run matches
    r.setdefault("anchors", {})  # cluster ID → its mentions' anchors, to follow it across runs
    return r


def save_review(cache: Path, review: dict) -> None:
    write_private(cache / "review.json", json.dumps(review, ensure_ascii=False, indent=1))


@dataclass
class Item:
    """A cluster after your review choices, with its evidence."""

    cluster: Cluster
    status: str
    settled: bool | None  # your mark in review, if any
    evidence: ev_mod.Evidence
    overdue: bool = False
    merged_from: list[str] = field(default_factory=list)
    counted: bool = False  # in the numbers: confirmed, or not reviewed yet when those count (see `resolve`)
    labels: cls_mod.Labels | None = None  # area, kind, where proof would show (classify.py)
    proof_status: str = ""  # one of classify.STATUS for decisions and commitments; "" for questions

    @property
    def id(self) -> str:
        return self.cluster.id

    live_conflicts: list[str] = field(default_factory=list)  # conflicts with counted items

    @property
    def open(self) -> bool:
        """Open: reopened with nothing settling it since, in a potential conflict
        with another confirmed decision, or marked unsettled. Marked settled in
        review: closed."""
        if self.settled is True:
            return False
        if self.settled is False:
            return True
        c = self.cluster
        return bool(c.reopenings and not c.settled_after_last_reopening) or bool(self.live_conflicts)


_memo: dict = {}


def _units(cache: Path, emoji_table: dict[str, str]):
    """The units and their evidence index, read once per change of units.jsonl."""
    path = cache / "units.jsonl"
    stamp = (str(path.resolve()), path.stat().st_mtime_ns, path.stat().st_size, emoji_mod.digest(emoji_table))
    if _memo.get("units_stamp") != stamp:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        _memo.clear()
        _memo.update(
            units_stamp=stamp,
            rows=rows,
            index=ev_mod._Index(rows, emoji_table),
            by_unit={r["id"]: r for r in rows},
            digest=units_digest(cache),
            evidence={},
        )
    return _memo


VERDICTS = "evidence.json"


def _verdicts(cache: Path) -> tuple[dict, tuple]:
    """The model's verdicts on evidence candidates (see evidence.verify), and a
    stamp that changes whenever they do."""
    path = cache / VERDICTS
    if not path.exists():
        return {}, ()
    st = path.stat()
    stamp = (st.st_mtime_ns, st.st_size)
    if _memo.get("verdicts_stamp") != stamp:
        data = load_json(path, {})
        _memo.update(verdicts_stamp=stamp, verdicts=data if isinstance(data, dict) else {})
    return _memo["verdicts"], stamp


def check_labels(cache: Path, model, progress=None) -> cls_mod.Stats:
    """Label every decision and commitment (area, kind, where proof would show) and
    save the labels."""
    settings, items = resolve(cache, unreviewed=True, evidence=False)
    store = cls_mod.load(cache)
    read = cls_mod.sources_read(settings.get("channels") or [])
    try:
        stats = cls_mod.label(
            [i.cluster for i in items], read, model, store, progress
        )  # rejected too: undoing it needs them
    finally:  # what was answered is kept; labels from an older prompt are dropped
        write_private(
            cache / "labels.json",
            json.dumps(
                {k: v for k, v in store.items() if isinstance(v, dict) and v.get("p") == cls_mod.PROMPT_VERSION}
            ),
        )
    # A reopening's own words are shown in small boxes too: a short line for each.
    lines = load_json(cache / cls_mod.LINES, {})
    lines = lines if isinstance(lines, dict) else {}
    try:
        got = cls_mod.shorten([r["statement"] for i in items for r in i.cluster.reopenings], model, lines)
    finally:
        write_private(cache / cls_mod.LINES, json.dumps(lines))
    stats.calls += got.calls  # model use only: the items counted are decisions, commitments and questions
    return stats


def share_of(m: Metrics, kind: str, status: str) -> tuple[int, int]:
    """(items with `status`, items whose proof could be checked): the base of every
    follow-through share."""
    e = m.evidence[kind]
    return len(e[status]), sum(len(e[s]) for s in cls_mod.CHECKABLE)


def check_evidence(cache: Path, model, progress=None) -> ev_mod.VerifyStats:
    """Ask the model about the evidence candidates of every decision and
    commitment as they stand after review, and save its verdicts."""
    settings, items = resolve(cache, unreviewed=True, evidence=False)
    units = _units(cache, settings.get("emoji") or emoji_mod.table())
    verdicts = dict(_verdicts(cache)[0])
    todo = [
        (i.cluster, ev_mod.candidates(i.cluster, units["by_unit"], units["index"], settings["evidence_horizon"]))
        for i in items
        if i.cluster.type != "question" and i.status != REJECTED
    ]
    try:
        stats = ev_mod.verify(todo, units["by_unit"], model, verdicts, progress)
    finally:  # what was answered is kept, even when a fatal error stops the rest. Answers
        # from an older prompt are dropped; others stay, for a later run over other channels.
        write_private(
            cache / VERDICTS,
            json.dumps(
                {k: v for k, v in verdicts.items() if isinstance(v, dict) and v.get("p") == ev_mod.PROMPT_VERSION}
            ),
        )
    return stats


def resolve(cache: Path, unreviewed: bool = False, evidence: bool = True) -> tuple[dict, list[Item]]:
    """Results with your review choices applied. Returns (settings, items).

    Every number counts the items marked `counted`: the ones you confirmed, plus, with
    `unreviewed`, the ones you haven't reviewed yet (what the model found, which the
    owner-only report shows, labelled, until you've reviewed). Rejected never count;
    what's shared publicly counts only what you confirmed."""
    data = load_json(cache / "results.json", None)
    if data is None:
        raise FileNotFoundError("no results yet: run `sovittu audit` first")
    units = _units(cache, data["settings"].get("emoji") or emoji_mod.table())
    if data["settings"].get("units") != units["digest"]:
        raise FileNotFoundError(
            "the prepared conversations changed since the last full audit (another "
            "--dry-run, or other channels or dates): run `sovittu audit` again"
        )
    review = load_review(cache)
    settings = data["settings"]
    cands = {c["id"]: c for c in data["candidates"]}
    groups, conflicts, merged_from = replay(data, review["ops"])

    clusters = []
    for gid, members in groups.items():
        cs = sorted((cands[m] for m in members if m in cands), key=lambda c: (float(c["ts"]), c["id"]))
        if not cs:
            continue
        cl = Cluster(
            id=gid,
            type=cs[0]["type"],
            candidates=cs,
            conflicts=[x for x in conflicts.get(gid, []) if x in groups and x != gid],
        )
        find_reopenings(cl, settings["reopen_gap"])
        clusters.append(cl)

    # Evidence depends only on a cluster's members and the model's verdicts:
    # compute each membership once per version of the verdicts.
    verdicts, stamp = _verdicts(cache)
    memo = units["evidence"]
    evs = {}
    if len(memo) > 4 * max(1, len(clusters)):  # older verdicts' entries, in a long-lived review page
        memo.clear()
    for cl in clusters:
        if not evidence:
            evs[cl.id] = ev_mod.Evidence()
            continue
        k = (settings["evidence_horizon"], stamp, tuple(c["id"] for c in cl.candidates))
        if k not in memo:
            memo[k] = ev_mod.assess_one(cl, units["by_unit"], units["index"], settings["evidence_horizon"], verdicts)
        evs[cl.id] = memo[k]
    until = date.fromisoformat(settings["until"])
    read = cls_mod.sources_read(settings.get("channels") or [])
    labels = cls_mod.load(cache)
    items = []

    def counts(cid: str) -> bool:
        st = review["status"].get(cid, PENDING)
        return st == CONFIRMED or (unreviewed and st == PENDING)

    for cl in clusters:
        status = review["status"].get(cl.id, PENDING)
        settled = review["settled"].get(cl.id)
        it = Item(
            cl,
            status,
            settled,
            evs[cl.id],
            merged_from=merged_from.get(cl.id, []),
            live_conflicts=[x for x in cl.conflicts if counts(x)],
            counted=counts(cl.id),
        )
        it.labels = cls_mod.labels_of(cl, read, labels)  # questions have an area too; no proof status
        if cl.type != "question":
            it.proof_status = cls_mod.status(cl, evs[cl.id], it.labels, until, confirmed=status == CONFIRMED)
        if cl.type == "commitment":  # past due, and proof was expected where we looked
            it.overdue = ev_mod.overdue(cl, evs[cl.id], until) and it.proof_status == cls_mod.NOT_FOUND
        items.append(it)
    items.sort(key=lambda i: (float(i.cluster.first["ts"]), i.id))
    return settings, items


# --- metrics: every number in the report comes from here ---------------------------


@dataclass
class Metrics:
    decisions: list[str]
    by_month: list[tuple[str, list[str]]]
    reopened: list[str]  # decisions with at least one reopening, ranked
    reopenings: int
    oldest_open: str | None
    commitments: list[str]
    commitments_with_evidence: list[str]  # carried out (status done)
    commitments_checkable: list[str]  # whose proof could be checked: the base of their share
    overdue: list[str]
    evidence: dict[str, dict[str, list[str]]]  # "decision"/"commitment" → proof status (classify.STATUS) → IDs
    median_days: dict[str, float | None]
    to_settle: list[str]
    open_decisions: list[str]
    conflicts: list[str]
    debt: list[str]


def metrics(items: list[Item]) -> Metrics:
    # What the labeller calls not a decision isn't counted until you confirm it in review.
    confirmed = [i for i in items if i.counted and i.proof_status != cls_mod.NOT_DECISION]
    dec = [i for i in confirmed if i.cluster.type == "decision"]
    com = [i for i in confirmed if i.cluster.type == "commitment"]

    months: dict[str, list[str]] = {}
    for i in dec:
        months.setdefault(_month(i.cluster.first["ts"]), []).append(i.id)

    reopened = [i for i in dec if i.cluster.reopenings]
    reopened.sort(
        key=lambda i: (
            -len(i.cluster.reopenings),
            -(float(i.cluster.reopenings[-1]["ts"]) - float(i.cluster.first["ts"])),
            float(i.cluster.first["ts"]),
        )
    )
    open_dec = [i for i in dec if i.open]
    oldest = min(open_dec, key=lambda i: (float(i.cluster.first["ts"]), i.id), default=None)

    evidence: dict[str, dict[str, list[str]]] = {}
    median: dict[str, float | None] = {}
    for kind, group in (("decision", dec), ("commitment", com)):
        evidence[kind] = {s: [i.id for i in group if i.proof_status == s] for s in cls_mod.STATUS}
        days = [
            i.evidence.days_to_evidence
            for i in group
            if i.proof_status == cls_mod.DONE and i.evidence.days_to_evidence is not None
        ]
        median[kind] = statistics.median(days) if days else None

    to_settle = sorted(
        open_dec,
        key=lambda i: (-len(i.cluster.reopenings), float(i.cluster.first["ts"]), -len(i.cluster.channels), i.id),
    )[:3]
    conflicts = [i.id for i in dec if i.live_conflicts and i.settled is not True]  # settled in review: resolved
    overdue = [i.id for i in com if i.overdue]
    debt = sorted({i.id for i in open_dec} | set(conflicts) | set(overdue))
    return Metrics(
        decisions=[i.id for i in dec],
        by_month=sorted(months.items()),
        reopened=[i.id for i in reopened],
        reopenings=sum(len(i.cluster.reopenings) for i in dec),
        oldest_open=oldest.id if oldest else None,
        commitments=[i.id for i in com],
        commitments_with_evidence=[i.id for i in com if i.proof_status == cls_mod.DONE],
        commitments_checkable=[i.id for i in com if i.proof_status in cls_mod.CHECKABLE],
        overdue=overdue,
        evidence=evidence,
        median_days=median,
        to_settle=[i.id for i in to_settle],
        open_decisions=[i.id for i in open_dec],
        conflicts=conflicts,
        debt=debt,
    )


def _month(ts: str) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).strftime("%Y-%m")


def not_labelled(cache: Path) -> int:
    """Counted items with no labels (status not_checked)."""
    _, items = resolve(cache, unreviewed=True)
    return sum(1 for i in items if i.counted and i.proof_status == "not_checked")


def unchecked_evidence(cache: Path) -> int:
    """Evidence candidates of counted items the model hasn't judged yet."""
    _, items = resolve(cache, unreviewed=True)
    return sum(i.evidence.unchecked for i in items if i.counted)
