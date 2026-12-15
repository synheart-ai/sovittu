"""The report the web story reads: `web/src/contract/report.ts`, filled from the audit.

Every number comes from `results.metrics`, as in the HTML report; this only
reshapes. Like the HTML report it's owner-only: real names come back in
statements and excerpts. No field counts, scores or ranks people.

`story.html` (built from `web/` by `pnpm build:sovittu`) has an empty slot,
`<script type="application/json" id="sovittu-data">null</script>`; `embed`
puts the report there, with every "<" escaped so message text can't close the
tag. The page's Content Security Policy blocks every network request.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from importlib import resources

from sovittu.analysis.results import CHECKABLE_STATUSES, CONFIRMED, PENDING, Item, metrics
from sovittu.inputs.channels import display
from sovittu.pipeline import classify as cls_mod
from sovittu.pipeline import evidence as ev_mod

SCHEMA_VERSION = 1
SLOT = re.compile(r'(<script type="application/json" id="sovittu-data">)null(</script>)')
STANCE = {"revises": "revise", "reverses": "reverse", "questions": "question"}
FOUND_KINDS = ("linked", "confirmed", "reaction", "mention")
CONTRARY_KINDS = ("contrary", "reversed", "rejected")
PULL = re.compile(r"/(?:pull|merge_requests|pull-requests)/(\d+)")
ISSUE = re.compile(r"/(?:issues?|browse)/([A-Za-z0-9-]+)$")


def _iso(ts: str | float) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date().isoformat()


def page() -> str:
    return resources.files("sovittu").joinpath("web/story.html").read_text(encoding="utf-8")


def embed(html: str, report: dict | None, view: str = "story") -> str:
    """The page with the report inside it. `view` "explorer" opens the list of every
    item instead of the story; the bundle is the same."""
    if not SLOT.search(html):
        raise ValueError("the story page has no data slot: rebuild it with `pnpm build:sovittu` in web/")
    data = json.dumps(report, ensure_ascii=False).replace("<", "\\u003c")
    out = SLOT.sub(lambda m: m[1] + data + m[2], html, count=1)
    if view != "story":
        out = re.sub(r"<html\b", f'<html data-view="{view}"', out, count=1)
        out = out.replace(
            "<title>Sovittu · your year in decisions</title>", "<title>Sovittu · every decision</title>", 1
        )
    return out


def build(
    settings: dict,
    items: list[Item],
    names,
    mapping: dict[str, str],
    *,
    name: str,
    messages: int,
    pseudonymized: int,
    generated_at: str | None = None,
    lines: dict | None = None,
    open_questions: set[str] | None = None,
    shipped=None,
) -> dict:
    """`lines`: short lines written for statements shown in small boxes (classify.shorten).
    `open_questions`: ids of questions no decision answered (insights). `shipped`: what
    merged, as shipped.load gives it; both are for the explorer, the story ignores them."""
    from sovittu.pipeline import topics as topics_mod

    m = metrics(items)
    lines = lines or {}
    by_id = {i.id: i for i in items}

    def channel(unit: str, fallback: str) -> str:
        return display(names.channel(unit, fallback or unit.split(":", 1)[0])).removeprefix("#")

    def ref(unit: str, fallback: str, ts: str) -> dict:
        r = {"channel": channel(unit, fallback), "ts": ts}
        text = names.message(unit, ts)
        if text:
            r["excerpt"] = text
        return r

    def sources(cands: list[dict]) -> list[dict]:
        out, seen = [], set()
        for c in cands:
            for ts in c.get("sources") or [c["ts"]]:
                if (c["unit"], ts) not in seen:
                    seen.add((c["unit"], ts))
                    out.append(ref(c["unit"], c["channel"], ts))
        return out

    def evidence(i: Item) -> dict:
        ev = i.evidence
        kinds = FOUND_KINDS if ev.state == ev_mod.FOUND else CONTRARY_KINDS if ev.state == ev_mod.CONTRARY else ()
        shown = sorted((x for x in ev.items if x["kind"] in kinds), key=lambda x: float(x["ts"]))
        out: dict = {
            "state": ev.state,
            "status": i.proof_status,
            "sources": [ref(x["unit"], "", x["ts"]) for x in shown],
        }
        if i.proof_status == "outside" and i.labels and i.labels.tool:
            out["outsideTool"] = i.labels.tool
        if ev.state == ev_mod.FOUND and shown:
            first = shown[0]
            if ev.days_to_evidence is not None:
                out["date"] = _iso(float(i.cluster.first["ts"]) + ev.days_to_evidence * 86400)
            url = first.get("url") or ""
            if first["kind"] == "linked" and (p := PULL.search(url)):
                out.update(kind="pull_request", label=f"PR #{p[1]} linked")
            elif first["kind"] == "linked":
                q = ISSUE.search(url)
                out.update(kind="issue", label=f"Issue {q[1]} linked" if q else "Issue linked")
            elif first["kind"] == "confirmed":
                out.update(kind="reply", label="Reply: done")
            elif first["kind"] == "mention":
                out.update(kind="reply", label="Message: done")
            else:
                out.update(kind="reply", label="Reaction: done")
        elif ev.state == ev_mod.CONTRARY:
            out["label"] = "Reversed or rolled back"
        if shown and shown[0].get("why"):
            out["why"] = names.name(shown[0]["why"])
        return out

    def labels(i: Item) -> dict:
        if not i.labels:
            return {}
        out = {"area": i.labels.area, "kind": i.labels.kind}
        if i.labels.title:  # short forms written to fit (classify.TITLE_*, LINE_*)
            out.update(title=names.name(i.labels.title), line=names.name(i.labels.line))
        return out

    def scope(i: Item) -> str:
        t = topics_mod.of(i.cluster.candidates, mapping) or "other"
        return t[:1].upper() + t[1:]

    dec = [by_id[x] for x in m.decisions]
    com = [by_id[x] for x in m.commitments]
    conflict_ids = set(m.conflicts)

    decisions = []
    for i in dec:
        c = i.cluster
        d = {
            "id": i.id,
            "subject": names.name(c.first["subject"]),
            "statement": names.name(c.first["statement"]),
            "scope": scope(i),
            "firstDate": _iso(c.first["ts"]),
            "channels": sorted({channel(x["unit"], x["channel"]) for x in c.candidates}),
            "state": "open" if i.open else "settled",
            "reopenings": [
                {
                    "date": _iso(r["ts"]),
                    "kind": STANCE.get(r["stance"], "revisit"),
                    "summary": names.name(r["statement"]),
                    "channel": channel(r["unit"], r["channel"]),
                    "sources": sources([r]),
                    **({"line": names.name(ln)} if (ln := cls_mod.line_for(r["statement"], lines)) else {}),
                }
                for r in c.reopenings
            ],
            "evidence": evidence(i),
            "sources": sources(c.candidates),
            "reviewed": i.status == CONFIRMED,
            **labels(i),
        }
        if i.open:
            d["openReason"] = (
                "unsettled"
                if i.settled is False
                else "reopened"
                if c.reopenings and not c.settled_after_last_reopening
                else "conflict"
                if i.id in conflict_ids or i.live_conflicts
                else "unsettled"
            )
        decisions.append(d)

    commitments = []
    for i in com:
        c = i.cluster
        k = {
            "id": i.id,
            "what": names.name(c.first["statement"]),
            "firstDate": _iso(c.first["ts"]),
            "evidence": evidence(i),
            "overdueNoEvidence": i.overdue,
            "sources": sources(c.candidates),
            "reviewed": i.status == CONFIRMED,
            **labels(i),
        }
        if due := ev_mod.due_date(c.first.get("due", "")):
            k["dueDate"] = due.isoformat()
        commitments.append(k)

    questions = []
    for i in items:
        if i.cluster.type != "question" or not i.counted:
            continue
        c = i.cluster
        questions.append(
            {
                "id": i.id,
                "subject": names.name(c.first["subject"]),
                "statement": names.name(c.first["statement"]),
                "firstDate": _iso(c.first["ts"]),
                "lastDate": _iso(c.candidates[-1]["ts"]),
                "raised": len(c.candidates),
                "channels": sorted({channel(x["unit"], x["channel"]) for x in c.candidates}),
                "open": open_questions is not None and i.id in open_questions,
                "sources": sources(c.candidates),
                "reviewed": i.status == CONFIRMED,
                **labels(i),
            }
        )

    counted = {i.id for i in dec}
    pairs = sorted({tuple(sorted((i.id, o))) for i in dec for o in i.live_conflicts if o in counted})
    conflicts = [
        {
            "id": f"{a}~{b}",
            "a": a,
            "b": b,
            "scope": scope(by_id[a]),
            "resolved": by_id[a].settled is True or by_id[b].settled is True,
        }
        for a, b in pairs
    ]

    year = date.fromisoformat(settings["since"]).year
    by_month = [0] * 12
    by_day: Counter = Counter()
    for d in decisions:
        day = date.fromisoformat(d["firstDate"])
        by_day[d["firstDate"]] += 1
        if day.year == year:
            by_month[day.month - 1] += 1

    def ranked(counter: Counter, key: str) -> list[dict]:
        return [{key: k, "count": n} for k, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))]

    def breakdown(kind: str, group: list[Item]) -> dict:
        e = m.evidence[kind]
        # found / contrary / none count only items whose proof could be checked (`checkable`);
        # every item is in exactly one of `byStatus`.
        return {
            "total": len(group),
            "checkable": sum(len(e[s]) for s in CHECKABLE_STATUSES),
            "found": len(e["done"]),
            "contrary": len(e["reversed"]),
            "none": len(e["not_found"]),
            "byStatus": {s: len(ids) for s, ids in e.items()},
            "medianDaysToEvidence": m.median_days[kind],
        }

    out = {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "workspace": {"name": name, "sample": bool(settings.get("sample"))},
        "period": {"since": settings["since"], "until": settings["until"]},
        "input": {
            "source": "slack_export",
            "channels": [display(x).removeprefix("#") for x in settings.get("channels", [])],
            "excludedChannels": [],
            "messages": messages,
            "pseudonymized": pseudonymized,
            "candidates": sum(len(i.cluster.candidates) for i in items),
        },
        "review": {
            "confirmed": sum(1 for i in items if i.counted and i.status == CONFIRMED),
            "notReviewed": sum(1 for i in items if i.counted and i.status == PENDING),
        },
        "decisions": decisions,
        "commitments": commitments,
        "questions": questions,
        "conflicts": conflicts,
        "metrics": {
            "decisionsMade": len(dec),
            "decisionsByMonth": by_month,
            "decisionsByDay": dict(sorted(by_day.items())),
            "decisionsByScope": ranked(Counter(d["scope"] for d in decisions), "scope"),
            "decisionsByChannel": ranked(
                Counter(channel(i.cluster.first["unit"], i.cluster.first["channel"]) for i in dec), "channel"
            ),
            "reopened": {"decisions": len(m.reopened), "reopenings": m.reopenings, "ranking": m.reopened},
            "oldestOpen": m.oldest_open,
            "commitments": {
                "made": len(com),
                "withEvidence": len(m.commitments_with_evidence),
                "checkable": len(m.commitments_checkable),
                "overdueNoEvidence": len(m.overdue),
            },
            "evidence": {"decisions": breakdown("decision", dec), "commitments": breakdown("commitment", com)},
            "threeToSettle": m.to_settle,
            "decisionDebt": {
                "open": len(m.open_decisions),
                "conflicts": len(m.conflicts),
                "overdueCommitments": len(m.overdue),
                "total": len(m.debt),
            },
            "potentialConflicts": {
                "flagged": len(conflicts),
                "unresolved": sum(1 for c in conflicts if not c["resolved"]),
            },
        },
    }
    if shipped is not None and shipped.features:
        from sovittu.pipeline import shipped as shipped_mod

        since, until = date.fromisoformat(settings["since"]), date.fromisoformat(settings["until"])
        st = shipped_mod.stats(shipped, since, until)
        feats = [f for f in shipped.features if shipped_mod._in(f.shipped_ts, since, until)]
        out["shipped"] = {
            "prsMerged": st.prs_merged,
            "repositories": st.repositories,
            "features": [
                {
                    "id": f.id,
                    "title": names.name(f.title),
                    "summary": names.name(f.summary),
                    "kind": f.kind,
                    "date": _iso(f.shipped_ts),
                    "prs": len(f.prs),
                }
                for f in sorted(feats, key=lambda f: -float(f.shipped_ts))
            ],
        }
    return out
