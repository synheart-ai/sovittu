"""`sovittu export`: the decisions as files a coding agent reads cheaply.

Agents pay for every token they read, so the export is layered (progressive
disclosure): a short guide, one index line per item, and a detail file per item
read only when that item matters. A JSON Lines file carries the same records for
tools.

    AGENTS.md            how to use the rest, and the areas (read first, ~700 tokens)
    open.md              what isn't settled: open or clashing decisions, open or overdue
                         commitments, open questions; one line each
    areas/<area>.md      one line per item in an area (engineering, product, ..., a fixed list):
                         id, state, tags, date, what holds now
    items/<id>.md        one item: what holds now, its history, evidence, clashes, sources
    items.jsonl          the same records, one JSON object per line

What an item says *now* comes first: a decision that was revised or reversed shows
its latest statement, with the earlier ones as history, so an agent doesn't act on
a choice the team has since changed. Open items say so.

People are left out by default ("a teammate"), following the rule that Sovittu
reports nothing per person; `--names` keeps the names, for an export that stays
private. Rejected items are never exported; unreviewed ones are, marked, unless
`--confirmed-only`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from sovittu.analysis.results import CONFIRMED, REJECTED, Item, resolve
from sovittu.files import load_json, write_private
from sovittu.inputs.links import WORK_LINK
from sovittu.pipeline import topics as topics_mod
from sovittu.pipeline.classify import STATUS

# A pseudonym as Sovittu writes them, and nothing that merely looks like one ("APP-1234", "P-1").
PSEUDONYM = re.compile(r"(?<![\w-])P-(?:[0-9a-f]{4,12}|\?)(?!\w)")
MARKER = ".sovittu-export"  # in a folder this command writes, so a re-export knows it may replace it
# Stances that state what holds; a question reopens without changing it.
STATING = {"new", "restates", "revises", "reverses", "settles"}


def _day(ts: str) -> str:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date().isoformat()


class _People:
    """Pseudonyms to names (`--names`) or to "a teammate"."""

    def __init__(self, private: dict, names: bool):
        self.people = private.get("people", {}) if names else {}

    def __call__(self, s: str) -> str:
        return PSEUDONYM.sub(lambda m: self.people.get(m[0], "a teammate"), s or "")


class ExportDirError(Exception):
    pass


def _channel(name: str) -> str:
    if name.startswith("gh."):
        return name[3:].replace(".", "/", 1)
    if name.startswith(("linear.", "notion.")):
        return name.split(".", 1)[0].capitalize()
    return "#" + name


def _state(i: Item, open_questions: set[str]) -> str:
    """Whether it still needs attention: a decision open or settled; a commitment
    done, dropped, overdue or open; a question open or answered."""
    c = i.cluster
    if c.type == "decision":
        return "open" if i.open else "settled"
    if c.type == "question":  # as the report counts them: answered in review, or by a later decision
        return "open" if i.id in open_questions else "answered"
    return {"done": "done", "reversed": "dropped"}.get(i.proof_status, "overdue" if i.overdue else "open")


# The proof status (classify.STATUS) in the words an index line uses.
PROOF_WORDS = {
    "done": "carried out",
    "reversed": "reversed",
    "not_found": "no proof found",
    "outside": "proof outside",
    "too_early": "too early",
    "no_action": "nothing to carry out",
    "not_decision": "not a decision",
    "not_checked": "not checked yet",
}


def _current(i: Item) -> dict:
    """The candidate that says what holds now: the latest that states it."""
    stating = [c for c in i.cluster.candidates if c["stance"] in STATING]
    return stating[-1] if stating else i.cluster.first


def record(i: Item, topic: str, ctx: _Context) -> dict:
    c = i.cluster
    person = ctx.person
    now = _current(i)
    links = []
    for x in i.evidence.items:
        m = WORK_LINK.search(ctx.original(x["unit"], x["ts"]))
        links.append(
            {
                k: v
                for k, v in {
                    "date": _day(x["ts"]),
                    "sign": "against" if x["kind"] in ("contrary", "reversed", "rejected") else "for",
                    "where": ctx.where(x["unit"], ""),
                    "why": person(x.get("why", "")),
                    "url": ctx.url(m[0], x) if m else "",
                }.items()
                if v
            }
        )
    clashes = [x for x in i.live_conflicts if x in ctx.exported] if i.settled is not True else []
    out = {
        "id": c.id,
        "type": c.type,
        "state": _state(i, ctx.open_questions),
        "area": i.labels.area if i.labels else "unlabelled",
        **({"kind": i.labels.kind} if i.labels and c.type != "question" else {}),
        **({"proof": i.proof_status} if i.proof_status else {}),
        **({"proof_tool": i.labels.tool} if i.proof_status == "outside" and i.labels and i.labels.tool else {}),
        "topic": person(topic),
        "subject": person(now["subject"]),
        "now": person(now["statement"]),
        "since": _day(now["ts"]),
        "first": _day(c.first["ts"]),
        "scope": person(c.first.get("scope", "")),
        "systems": sorted({person(s) for x in c.candidates for s in x["systems"]}),
        "reopened": len(c.reopenings),
        "evidence_items": links,
        "clashes": clashes,
        "history": [
            {
                "date": _day(x["ts"]),
                "stance": x["stance"],
                "said": person(x["statement"]),
                "where": ctx.where(x["unit"], x["channel"]),
            }
            for x in c.candidates
        ],
        "reviewed": i.status == CONFIRMED,
    }
    if c.type == "commitment":
        out["due"] = c.first.get("due", "")
        out["owed"] = person(c.first.get("owed", ""))
    return {k: v for k, v in out.items() if v not in ("", [], None)} | {"reviewed": out["reviewed"]}


class _Context:
    """What a record needs besides its item: names or not, channel names, original
    text for links, and which items are exported."""

    def __init__(self, private: dict, by_unit: dict, names: bool, exported: set[str], open_questions: set[str]):
        self.private, self.by_unit, self.names = private, by_unit, names
        self.person = _People(private, names)
        self.exported, self.open_questions = exported, open_questions

    def where(self, unit: str, fallback: str) -> str:
        """The channel: its real name with --names; otherwise the name the model saw,
        in which a person's name was already replaced (#sarah-onboarding → a teammate)."""
        if self.names:
            name = self.private.get("channels", {}).get(unit) or fallback
        else:
            name = self.person(self.by_unit.get(unit, {}).get("channel") or fallback)
        return _channel(name)

    def original(self, unit: str, ts: str) -> str:
        return self.private.get("text", {}).get(unit, {}).get(ts) or ""

    def url(self, url: str, x: dict) -> str:
        """A work link from the original text. Without --names, only when the
        pseudonymized copy has it unchanged: a personal account in it would be a name."""
        if self.names:
            return url
        msg = next((m for m in self.by_unit.get(x["unit"], {}).get("messages", []) if m["ts"] == x["ts"]), None)
        return url if msg and url in msg["text"] else ""


def _line(r: dict) -> str:
    tags = [r["state"]]
    if r.get("reopened"):
        tags.append(f"reopened {r['reopened']}x")
    # The proof status; a commitment's state already says done or dropped.
    if r.get("proof") and not (r["type"] == "commitment" and r["proof"] in ("done", "reversed")):
        tags.append(PROOF_WORDS[r["proof"]] + (f" ({r['proof_tool']})" if r.get("proof_tool") else ""))
    if r.get("clashes"):
        tags.append("clashes " + " ".join(r["clashes"]))
    if r.get("due"):
        tags.append("due " + r["due"])
    if not r["reviewed"]:
        tags.append("unreviewed")
    return f"- {r['id']} · {' · '.join(tags)} · {r['since']} · {r['now']}"


def _detail(r: dict) -> str:
    out = [f"# {r['id']} · {r['type']} · {r['state']}", "", f"**Now:** {r['now']} (since {r['since']})", ""]
    meta = (
        [f"area: {r['area']}"]
        + ([f"kind: {r['kind']}"] if r.get("kind") else [])
        + [f"topic: {r['topic']}", f"subject: {r['subject']}"]
    )
    if r.get("scope"):
        meta.append(f"scope: {r['scope']}")
    if r.get("systems"):
        meta.append("systems: " + ", ".join(r["systems"]))
    if r.get("due"):
        meta.append(f"due: {r['due']}")
    if not r["reviewed"]:
        meta.append("not reviewed by the team yet")
    out += [" · ".join(meta), ""]
    if r.get("clashes"):
        out += ["**May clash with:** " + ", ".join(f"[{x}]({x}.md)" for x in r["clashes"]), ""]
    out.append("## History")
    out += [f"- {h['date']} · {h['stance']} · {h['where']}: {h['said']}" for h in r["history"]]
    out += [
        "",
        "## Evidence",
        f"Status: {r['proof']} ({STATUS[r['proof']]})" if r.get("proof") else "Status: none (a question)",
    ]
    for e in r.get("evidence_items", []):
        out.append(
            f"- {e['date']} · {e['sign']} · {e.get('where', '')}"
            + (f": {e['why']}" if e.get("why") else "")
            + (f" <{e['url']}>" if e.get("url") else "")
        )
    return "\n".join(out) + "\n"


GUIDE = """# Team decisions ({since} to {until})

What this team decided, promised and left open, found in its conversations by
Sovittu{reviewed}. Read only what your task needs:

1. `open.md`: everything not settled (open or clashing decisions, overdue or open
   commitments, open questions). Check it before changing anything these touch.
2. `areas/<area>.md`: one line per item in an area (table below).
3. `items/<id>.md`: one item in full: what holds now, history, evidence, sources.
   To find items about a tool or system: `grep -ril "<name>" items/`.
4. `items.jsonl`: the same records as JSON, for tools.

Each line: `id · state · tags · since · what holds now`. Every value comes from a
fixed list, so nothing is left to guess.

- **Decisions** are `settled` or `open` (reopened since, or in a clash). Follow a
  settled decision. Don't treat an open one as settled: flag it, or ask.
- **What holds now** is the latest statement: a revised or reversed decision
  shows its newest form; the item file has the history.
- **Commitments** are `done`, `dropped`, `overdue` (past due, no proof where it
  would show) or `open`.
- **Questions** are `open` or `answered`.
- **Proof tags** (decisions and commitments), exactly one:
  `carried out`, `reversed` (a later message, pull request or issue was checked
  and shows it); `no proof found` (proof would show in what was read, and none
  did); `proof outside (tool)` (it would be in a tool that wasn't read);
  `too early` (made or due near the end of the period); `nothing to carry out`
  (a choice or a standing rule); `not a decision`; `not checked yet` (not
  labelled yet: run `sovittu audit` again). Area `unlabelled` means the same.
- **clashes D-…**: another decision it may contradict.
- **unreviewed**: the team hasn't confirmed it yet.

| Area | File | Decisions | Commitments | Open questions |
|---|---|---:|---:|---:|
{table}

{counts}
"""


def _slugs(topics: list[str]) -> dict[str, str]:
    """A file name for each topic: its words in any script, made unique."""
    out: dict[str, str] = {}
    used: set[str] = set()
    for t in topics:
        base = re.sub(r"[^\w]+", "-", t.casefold()).strip("-_")[:60] or "other"
        slug, k = base, 2
        while slug in used:
            slug, k = f"{base}-{k}", k + 1
        used.add(slug)
        out[t] = slug
    return out


def _section(title: str, rs: list[dict]) -> list[str]:
    if not rs:
        return []
    rs = sorted(rs, key=lambda r: r["since"], reverse=True)  # newest first, then open ones on top
    return [f"## {title}", "", *(_line(r) for r in sorted(rs, key=lambda r: r["state"] not in ("open", "overdue"))), ""]


def _prepare(out_dir: Path) -> None:
    """Make `out_dir`, or check that an existing one was written by this command:
    a re-export replaces only its own files, never a folder of yours."""
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ExportDirError(f"{out_dir} is a file, not a folder")
        if any(out_dir.iterdir()) and not (out_dir / MARKER).exists():
            raise ExportDirError(
                f"{out_dir} isn't empty and wasn't written by `sovittu export`: choose a new folder with --out"
            )
        for sub in ("items", "areas", "topics"):
            if (out_dir / sub).is_symlink():
                raise ExportDirError(f"{out_dir / sub} is a link: remove it, or choose another folder")
            shutil.rmtree(out_dir / sub, ignore_errors=True)
    else:
        out_dir.mkdir(parents=True)
    os.chmod(out_dir, 0o700)  # it holds the team's decisions: owner-only, like the report
    write_private(out_dir / MARKER, "Written by `sovittu export`; a re-export replaces this folder's files.\n")
    (out_dir / "items").mkdir()
    (out_dir / "areas").mkdir()


def export(cache: Path, out_dir: Path, *, names: bool = False, confirmed_only: bool = False) -> dict:
    from sovittu.analysis import insights as insights_mod
    from sovittu.analysis import results

    # With --confirmed-only, clashes and open states count confirmed items only, as share does.
    settings, items = resolve(cache, unreviewed=not confirmed_only)
    private = load_json(cache / "private.json", {})
    mapping = topics_mod.load(cache)
    keep = [i for i in items if i.status != REJECTED and (i.status == CONFIRMED or not confirmed_only)]
    ins = insights_mod.build(items, mapping, settings)
    ctx = _Context(
        private, results._memo.get("by_unit", {}), names, {i.id for i in keep}, {q.id for q in ins.open_questions}
    )
    records = [record(i, topics_mod.of(i.cluster.candidates, mapping) or "other", ctx) for i in keep]
    _prepare(out_dir)

    counts: dict[str, dict[str, int]] = {}
    for r in records:
        counts.setdefault(r["type"], {}).setdefault(r["state"], 0)
        counts[r["type"]][r["state"]] += 1
    count_line = "Counts: " + "; ".join(
        f"{sum(v.values()):,} {t}{'' if sum(v.values()) == 1 else 's'} ("
        + ", ".join(f"{n:,} {s}" for s, n in sorted(v.items()))
        + ")"
        for t, v in sorted(counts.items())
    )

    by_area: dict[str, list[dict]] = {}
    for r in records:
        by_area.setdefault(r["area"], []).append(r)
    order = sorted(by_area, key=lambda t: (-len(by_area[t]), t))
    slug = _slugs(order)
    table = []
    for topic in order:
        rs = by_area[topic]
        kinds = {k: [r for r in rs if r["type"] == k] for k in ("decision", "commitment", "question")}
        open_q = [r for r in kinds["question"] if r["state"] == "open"]
        lines = [
            f"# {topic}",
            "",
            *_section("Decisions", kinds["decision"]),
            *_section("Commitments", kinds["commitment"]),
            *_section("Open questions", open_q),
        ]
        write_private(out_dir / "areas" / f"{slug[topic]}.md", "\n".join(lines))
        table.append(
            f"| {topic.replace('|', '/')} | areas/{slug[topic]}.md | {len(kinds['decision']):,} | "
            f"{len(kinds['commitment']):,} | {len(open_q):,} |"
        )
    # Not settled, and real: what the labeller calls not a decision isn't listed.
    unsettled = [r for r in records if r["state"] in ("open", "overdue") and r.get("proof") != "not_decision"]
    write_private(
        out_dir / "open.md",
        "\n".join(
            [
                f"# Not settled ({len(unsettled):,})",
                "",
                *_section("Decisions", [r for r in unsettled if r["type"] == "decision"]),
                *_section("Commitments", [r for r in unsettled if r["type"] == "commitment"]),
                *_section("Open questions", [r for r in unsettled if r["type"] == "question"]),
            ]
        ),
    )
    write_private(
        out_dir / "AGENTS.md",
        GUIDE.format(
            since=settings["since"],
            until=settings["until"],
            counts=count_line,
            table="\n".join(table),
            reviewed="" if confirmed_only else ", confirmed by the team or marked unreviewed",
        ),
    )
    write_private(out_dir / "items.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    for r in records:
        write_private(out_dir / "items" / f"{r['id']}.md", _detail(r))
    return {"items": len(records), "counts": counts, "unreviewed": sum(1 for r in records if not r["reviewed"])}


SETTINGS = "export.json"  # in the cache: where the last export went, and how, so it can be refreshed


def remember(cache: Path, out_dir: Path, *, names: bool, confirmed_only: bool) -> None:
    write_private(
        cache / SETTINGS, json.dumps({"out": str(out_dir.resolve()), "names": names, "confirmed_only": confirmed_only})
    )


def refresh(cache: Path) -> Path | None:
    """Write the last export again, with the same settings, after audit or a review
    change, so an agent never reads stale decisions. Only into a folder an export
    wrote and that is still there; anything else is left alone."""
    s = load_json(cache / SETTINGS, None)
    if not isinstance(s, dict) or not isinstance(s.get("out"), str):
        return None
    out = Path(s["out"])
    if not (out / MARKER).exists():
        return None
    try:
        export(cache, out, names=bool(s.get("names")), confirmed_only=bool(s.get("confirmed_only")))
    except (ExportDirError, OSError) as e:
        raise RefreshError(f"{out}: {e}") from e
    return out


class RefreshError(Exception):
    """The last export's folder is there but couldn't be written again."""
