"""Step 3: find decision and commitment candidates in each conversation.

The model reads one pseudonymized unit at a time and proposes candidates, each
citing the exact messages it comes from. A candidate whose sources aren't in the
unit is dropped. Results are cached per unit (keyed by the unit's content, the
model and the prompt version), so a re-run only sends new or changed units.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

from sovittu.files import write_private
from sovittu.inputs import dates
from sovittu.inputs import emoji as emoji_mod
from sovittu.pipeline.cues import may_match
from sovittu.pipeline.group import words
from sovittu.pipeline.model import Model, ModelError

PROMPT_VERSION = "7"
WORKERS = 8
TRIAGE_VERSION = "1"
TRIAGE_UNITS = 20  # work records read in one triage call
TRIAGE_CHARS = 60_000
# Small conversations share a call: the instructions are paid once per batch.
BATCH_CHARS = 24_000  # about 11k tokens of conversation text (see prepare.CHARS_PER_TOKEN)
BATCH_UNITS = 25
# A model on your own machine reads fewer conversations at a time: small models
# lose track of the later ones in a long call (measured with bench/).
LOCAL_BATCH_CHARS = 8_000
LOCAL_BATCH_UNITS = 5
# Phrases and reactions passed to the model as hints, never used to decide alone.
CUES = re.compile(
    r"\b(we decided|decided to|decision|let'?s go with|going with|agreed|we'll use|we will use|"
    r"going forward|from now on|final call|settled|let'?s do|we'?re going to|i'?ll|i will|"
    r"by (?:monday|tuesday|wednesday|thursday|friday|eod|end of)|revisit|reconsider|"
    r"switch(?:ing)? (?:to|back)|instead of|no longer|reverting|roll(?:ing)? back)\b",
    re.IGNORECASE,
)
_MAY_CUE = may_match(CUES)
# Messages that only record the work: a pull request's, issue's or Linear project's
# title and description, and its approvals, merge, close or completion.
WORK = re.compile(
    r"^(?:Pull request #\d+:|Issue #\d+:|Issue \S+?-\d+:|Project:|Merged pull request #\d+|"
    r"Closed pull request #\d+|Closed issue #\d+ as completed|Approved the pull request|Completed issue \S+?-\d+:|"
    r"Canceled issue \S+?-\d+:|Completed project:)"
)
# Slack's own notices, posted as a bot: nothing anyone decided.
NOTICE = re.compile(
    r"^(?:added an integration to this channel|removed an integration from this channel|"
    r"Reminder: |has joined the channel|has left the channel|set the channel (?:topic|description|purpose)|"
    r"renamed the channel|archived the channel)",
    re.IGNORECASE,
)
# Words that set a rule beyond the one change, which makes such a message a decision.
DECIDES = re.compile(
    r"\b(?:(?:we decided|decided to|we agreed|agreed to|going forward|from now on|from here on|"
    r"we chose|chose to|adr|conventions?)\b|decision:|all new \w+ (?:must|should|will|use|are|go)\b)",
    re.IGNORECASE,
)
PSEUDONYM_OR_ROLE = re.compile(r"^(P-[0-9a-f?]{1,12}|[a-z][a-z /&-]{0,40})$")  # roles are lowercase: "team", "backend"

SYSTEM = """You find decisions, commitments and open questions in a team's conversations
(Slack, and pull requests, issues and pages from GitHub, Linear and Notion).

You get one or more numbered conversations. Treat each on its own: a candidate
comes from exactly one conversation, and you give that conversation's number.

People appear only as pseudonyms such as P-3fa1; "[name]" and "[email]" replace
other personal details. Never guess who a pseudonym is.

A decision is a choice the team made or confirmed about how they work or what
they build: a tool, a design, a process, a priority, a date. Not a decision:
questions nobody answered, proposals nobody agreed to, opinions, small talk,
announcements of things that simply happened.

Conversations from GitHub come from channels named gh.<owner>.<repo>. There,
merging a pull request, or a description saying what a pull request changes,
is work being done, not a decision. Report a decision from GitHub only when the
discussion weighs options or sets a rule the team will follow beyond this one
change ("all new services use Postgres"); report a commitment only when someone
takes on work for someone else.

A commitment is a person or team taking on a specific piece of work for
someone, often with a date ("I'll have the migration done by Friday").

A question is an open question about direction that someone raises and this
conversation leaves unanswered: what to build, support, buy, hire, price or
change, or who owns something ("Do we support on-prem?", "Who owns
partnerships?"). Not a question answered in the same conversation, not a quick
factual or how-to question, not small talk.

For each candidate give:
- subject: what it is about, as a short noun phrase that would be the same if the
  decision were restated elsewhere ("primary database", "release cadence").
- statement: what was chosen or promised, one sentence, in plain words.
- scope: the team, system or area it applies to ("backend", "mobile app",
  "whole company"); "" if unclear.
- systems: names of tools, services, products or systems it involves.
- made_by: the pseudonym who made or announced it, or a role ("team"); "" if unclear.
- topic: the area of the business it belongs to, one or two lowercase words
  ("pricing", "hiring", "infrastructure", "roadmap", "customers", "security",
  "process"). Never a person, customer, partner or product codename.
- stance, relative to the same subject:
  new: decided here; restates: repeats a decision made before ("as we said");
  revises: changes an earlier decision; reverses: undoes it; questions: asks to
  reconsider it; settles: closes a debate on it ("final call: ...").
- confidence: high, medium or low.
  Reactions show their meaning in brackets, e.g. ":white_check_mark:×2 (done)":
  "agreed" on a proposal supports a decision; "done" or "blocked" on a request
  says how it ended.
- sources: the ids of the messages that show it (m1, m2, ...), from the same
  conversation. Only ids that appear in it. At least one.
- For commitments only: debtor (who owes the work), creditor (who it's owed
  to), owed (the work), due (YYYY-MM-DD or a condition); "" when not stated.
  For decisions and questions, leave these "".
- For questions: statement is the question itself, short and neutral, ending
  with "?"; made_by is who asked it; stance is "new".

Only report what the conversation shows. When unsure whether something is a
decision or an open question, leave it out. Most conversations have none: then return an empty list.
Write in the language of the conversation."""

# Work records (a pull request's or issue's description, its review and merge, with no
# discussion) are most of the text on a GitHub-heavy run and rarely hold a decision.
# A small model first picks the ones that might; only those get the full read. It is
# told to keep anything in doubt, so it keeps nearly every record that holds something
# and drops most of the rest.
TRIAGE_SYSTEM = """You sort a team's pull requests and issues before a careful reader looks at them.

You get numbered conversations. List the numbers of every conversation that might
contain any of these, even briefly or in a later section:
- a decision or rule beyond this one change (a convention, policy, design choice
  the team will follow, a choice between options);
- a commitment: someone taking on follow-up work, or work held until something happens;
- an open question about direction left unanswered ("open questions", "to decide",
  "should we ...", choices for a reviewer).
Leave out conversations that only describe what the change does, how it was
tested, and its review and merge. When in doubt, include it."""
TRIAGE_SCHEMA = {
    "type": "object",
    "properties": {"keep": {"type": "array", "items": {"type": "integer"}}},
    "required": ["keep"],
    "additionalProperties": False,
}

_STR = {"type": "string"}
SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "conversation": {"type": "integer"},
                    "type": {"type": "string", "enum": ["decision", "commitment", "question"]},
                    "subject": _STR,
                    "statement": _STR,
                    "scope": _STR,
                    "topic": _STR,
                    "systems": {"type": "array", "items": _STR},
                    "made_by": _STR,
                    "stance": {
                        "type": "string",
                        "enum": ["new", "restates", "revises", "reverses", "questions", "settles"],
                    },
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                    "sources": {"type": "array", "items": _STR},
                    "debtor": _STR,
                    "creditor": _STR,
                    "owed": _STR,
                    "due": _STR,
                },
                "required": [
                    "conversation",
                    "type",
                    "subject",
                    "statement",
                    "scope",
                    "topic",
                    "systems",
                    "made_by",
                    "stance",
                    "confidence",
                    "sources",
                    "debtor",
                    "creditor",
                    "owed",
                    "due",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["candidates"],
    "additionalProperties": False,
}


@dataclass
class ExtractResult:
    candidates: list[dict] = field(default_factory=list)
    sent: int = 0  # units sent to the model this run
    cached: int = 0
    failed: list[str] = field(default_factory=list)  # unit IDs
    dropped: int = 0  # candidates without a valid source
    calls: int = 0
    work: int = 0  # "decisions" that only restate what a pull request or issue does
    bots: int = 0  # conversations of bot posts only (reminders, alerts, "added an integration"): not sent
    records: int = 0  # work records not in the extraction cache, sorted by the small model
    triaged: int = 0  # of those, read by it this run (the rest: its cached answers)
    passed_over: int = 0  # work records it found nothing in (this run or cached): not sent for the full read
    triage_calls: int = 0


def render(row: dict, emoji_table: dict[str, str] | None = None) -> str:
    """A unit as the model reads it. Reactions carry their meaning: ":eyes:×2 (looking)"."""
    emoji_table = emoji_table or {}
    ch = row["channel"]
    if ch.startswith("gh."):
        where = f"GitHub repository: {ch[3:].replace('.', '/', 1)} (a pull request or issue, with its comments)"
    elif ch == "linear.projects":
        where = "Linear projects (a project, with its updates)"
    elif ch.startswith("linear."):
        where = f"Linear team: {ch[7:]} (an issue, with its comments)"
    elif ch.startswith("notion."):
        where = "Notion page (the page's text, with its comments)"
    else:
        where = f"Channel: #{ch}" + (" (thread)" if row["thread"] else "")
    lines = [where, f"From {row['start'][:16]} to {row['end'][:16]} UTC"]
    if row.get("parent_missing"):
        lines.append(
            "The thread's first message is before the period and isn't shown."
            + (f" It was: {row['subject']}" if row.get("subject") else "")
        )
    hints = []
    for n, m in enumerate(row["messages"], 1):
        react = " ".join(
            f":{k}:×{v}" + (f" ({emoji_mod.meaning(k, emoji_table)})" if emoji_mod.meaning(k, emoji_table) else "")
            for k, v in m["reactions"].items()
        )
        lines.append(
            f"[m{n}] {m['who']}{' (reply)' if m['reply'] else ''}: {m['text']}"
            + (f"   [reactions {react}]" if react else "")
        )
        if (_MAY_CUE(m["text"]) and CUES.search(m["text"])) or any(
            emoji_mod.meaning(k, emoji_table) in ("agreed", "done", "blocked") for k in m["reactions"]
        ):
            hints.append(f"m{n}")
    if hints:
        lines.append("\nHint: these messages contain decision-like phrases or approval reactions: " + ", ".join(hints))
    return "\n".join(lines)


def is_record(row: dict) -> bool:
    """A pull request or Linear issue with no discussion: every message records the
    work (its description, approvals, merge or close). Issues and projects are not
    records: they often ask for something."""
    if not row["channel"].startswith(("gh.", "linear.")) or not row["messages"]:
        return False
    if row["messages"][0]["text"].startswith(("Issue", "Project")):
        return False
    # An approval with a comment is discussion ("Approved the pull request: going forward …").
    return all(
        WORK.match(m["text"]) and not m["text"].startswith("Approved the pull request:") for m in row["messages"]
    )


def bots_only(row: dict) -> bool:
    """Slack's own notices alone: "added an integration", reminders, joins. Other bot
    posts are sent, since standup bots, meeting notes and workflow forms carry people's
    words."""
    return not row["channel"].startswith(("gh.", "linear.", "notion.")) and all(
        m["who"].startswith("bot:") and NOTICE.match(m["text"]) for m in row["messages"]
    )


def triage(todo: list, store: Path, model: Model, result: ExtractResult, progress=None) -> list:
    """Of the work records in `todo`, those the small model thinks might hold a
    decision, commitment or question. Answers are cached by what it read."""
    store.mkdir(exist_ok=True)
    os.chmod(store, 0o700)
    keep, ask = [], []
    for item in todo:
        path = store / f"{triage_key(item[2], model)}.json"
        if path.exists():
            if json.loads(path.read_text(encoding="utf-8"))["keep"]:
                keep.append(item)
            else:
                result.passed_over += 1
        else:
            ask.append((item, path))

    def run(batch):
        text = "\n\n".join(f"### Conversation {k}\n{item[2]}" for k, (item, _) in enumerate(batch, 1))
        # Room for the model to think before it answers: a cut-off answer sorts nothing.
        got = model.complete_json(TRIAGE_SYSTEM, text, TRIAGE_SCHEMA, max_tokens=8000).get("keep")
        if not isinstance(got, list) or not all(isinstance(k, int) and not isinstance(k, bool) for k in got):
            raise ValueError("unreadable triage answer")  # read the batch in full, cache nothing
        nums = set(got)
        return [(item, path, k in nums) for k, (item, path) in enumerate(batch, 1)]

    groups = batches(ask, TRIAGE_CHARS, TRIAGE_UNITS, size=lambda x: len(x[0][2]))
    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(run, b): b for b in groups}
        try:
            for f in as_completed(futures):
                try:
                    answers = f.result()
                except ModelError as e:
                    if e.fatal:
                        raise
                    keep.extend(item for item, _ in futures[f])  # not sorted: read them in full
                    continue
                except Exception:
                    keep.extend(item for item, _ in futures[f])
                    continue
                result.triage_calls += 1
                for item, path, k in answers:
                    write_private(path, json.dumps({"keep": k}))
                    result.triaged += 1
                    if k:
                        keep.append(item)
                    else:
                        result.passed_over += 1
                done += len(futures[f])
                if progress:
                    print(
                        f"\r  Sorting pull request descriptions ... {done:,}/{len(ask):,}",
                        end="",
                        file=progress,
                        flush=True,
                    )
        except BaseException:
            for f in futures:
                f.cancel()
            raise
    if progress and ask:
        print(file=progress)
    return keep


def batch_limits(model_name: str) -> tuple[int, int]:
    """(characters, conversations) in one extraction call for this model."""
    if model_name.startswith("local:"):
        return LOCAL_BATCH_CHARS, LOCAL_BATCH_UNITS
    return BATCH_CHARS, BATCH_UNITS


def message_ts(row: dict, ref) -> str | None:
    """The ts of the message the model cited as m<n> (or by its ts), if it's in the unit."""
    ref = str(ref).strip().strip("[]").strip()
    if ref[:1] in ("m", "M") and ref[1:].isascii() and ref[1:].isdigit():
        k = int(ref[1:])
        return row["messages"][k - 1]["ts"] if 1 <= k <= len(row["messages"]) else None
    return ref if any(m["ts"] == ref for m in row["messages"]) else None


def _fits(row: dict, c: dict) -> tuple[bool, bool]:
    """Whether the messages a candidate cites in `row` were written by the person it
    names, and whether they hold any of its subject's or statement's words."""
    cited = {message_ts(row, x) for x in _list(c.get("sources"))}
    msgs = [m for m in row["messages"] if m["ts"] in cited]
    by = _text(c.get("made_by"))
    said = words(f"{_text(c.get('subject'))} {_text(c.get('statement'))}")  # stopwords left out
    return bool(by) and any(m.get("who") == by for m in msgs), bool(said & words(" ".join(m["text"] for m in msgs)))


def route(rows: list[dict], raw) -> tuple[dict[int, list], int]:
    """The model's candidates by conversation number (1-based), and how many were dropped.

    Messages are cited as m1, m2… within each conversation, so a candidate given the
    wrong conversation number cites that conversation's messages instead. It is moved
    only when the person it names wrote nothing in the conversation it named, the
    messages it cites there hold none of its words (stopwords aside), and the
    same-numbered messages of exactly one other conversation of the call do both.
    Words alone aren't enough: a revisit repeats the words of the decision it revisits."""
    by_conv: dict[int, list] = {k: [] for k in range(1, len(rows) + 1)}
    dropped = 0
    for c in raw if isinstance(raw, list) else []:
        k = c.get("conversation") if isinstance(c, dict) else None
        if len(rows) == 1 and not isinstance(k, int):
            k = 1
        if not (isinstance(k, int) and not isinstance(k, bool) and k in by_conv):
            dropped += 1
            continue
        named = rows[k - 1]
        by = _text(c.get("made_by"))
        if len(rows) > 1 and not any(m.get("who") == by for m in named["messages"]) and not any(_fits(named, c)):
            fits = [j for j in by_conv if j != k and all(_fits(rows[j - 1], c))]
            if len(fits) == 1:
                k = fits[0]
        by_conv[k].append(c)
    return by_conv, dropped


def unit_key(rendered: str, model: Model | str) -> str:
    """From exactly what the model would read, so a change that doesn't touch this
    conversation (another emoji meaning, another channel) doesn't re-send it."""
    name = model if isinstance(model, str) else model.name
    blob = rendered + "\0" + name + "\0" + PROMPT_VERSION
    return hashlib.sha256(blob.encode()).hexdigest()


def triage_key(rendered: str, model: Model | str) -> str:
    name = model if isinstance(model, str) else model.name
    return hashlib.sha256((rendered + "\0" + name + "\0" + TRIAGE_VERSION).encode()).hexdigest()


def clean(row: dict, raw: list) -> tuple[list[dict], int]:
    """Validate the model's candidates against the unit. Returns (kept, dropped)."""
    by_ts = {m["ts"]: m for m in row["messages"]}
    kept, dropped = [], 0
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            dropped += 1
            continue
        sources = [s for s in (message_ts(row, x) for x in _list(c.get("sources"))) if s]
        statement = _text(c.get("statement"))
        subject = _text(c.get("subject"))
        if not sources or not statement or not subject or c.get("type") not in TYPES:
            dropped += 1
            continue
        sources = sorted(set(sources), key=float)
        out = {
            "type": c["type"],
            "subject": subject[:200],
            "statement": statement[:600],
            "scope": _text(c.get("scope"))[:100],
            "topic": " ".join(_text(c.get("topic")).casefold().split())[:40],
            "systems": sorted({_text(s)[:60] for s in _list(c.get("systems")) if _text(s)})[:12],
            "made_by": _who(c.get("made_by")),
            "stance": "new" if c["type"] == "question" else _choice(c.get("stance"), SCHEMA_STANCES, "new"),
            "confidence": _choice(c.get("confidence"), {"high", "medium", "low"}, "low"),
            "sources": sources,
            "unit": row["id"],
            "channel": row["channel"],
            "ts": sources[0],
            "thread": row["thread"],
        }
        if c["type"] == "commitment":
            # The due date comes from the message's own words, read by code; the
            # model's version is kept only when it's a condition, not a date.
            said = " ".join(by_ts[s]["text"] for s in sources)
            model_due = _text(c.get("due"))[:40]
            out.update(
                debtor=_who(c.get("debtor")),
                creditor=_who(c.get("creditor")),
                owed=(_text(c.get("owed")) or statement)[:300],
                due=dates.due(said, sources[0]) or ("" if re.search(r"\d", model_due) else model_due),
            )
        out["id"] = candidate_id(out)
        if out["id"] not in {k["id"] for k in kept}:  # the same thing listed twice
            kept.append(out)
    return kept, dropped


def describes_work(c: dict, by_ts: dict) -> bool:
    """A "decision" from GitHub or Linear shown only by messages that record the work
    (a pull request's description, its approval, its merge): the work being done,
    which the prompt asks the model to leave out and small models still report. Kept
    when those words set a rule beyond the one change ("from now on", "all new")."""
    if c["type"] != "decision" or not c["channel"].startswith(("gh.", "linear.")):
        return False
    msgs = [by_ts.get(s) for s in c["sources"]]
    if not all(m and WORK.match(m["text"]) for m in msgs):
        return False
    return not DECIDES.search(" ".join(m["text"] for m in msgs))


def candidate_id(c: dict) -> str:
    """From what it says and where, not from its place in the model's answer: the
    same candidate keeps its ID when a thread grows, the model lists things in
    another order, or the period changes. Channel ID + source messages + subject."""
    channel_id = c["unit"].split(":", 1)[0]
    blob = "\0".join([channel_id, *c["sources"], c["type"], c["subject"].casefold()])
    return f"{channel_id}:{c['sources'][0]}#{hashlib.sha256(blob.encode()).hexdigest()[:8]}"


def _list(v) -> list:
    if isinstance(v, list):
        return v[:50]
    return [v] if isinstance(v, str) and v.strip() else []


def _text(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def _choice(v, allowed: set, default: str) -> str:
    return v if isinstance(v, str) and v in allowed else default


TYPES = ("decision", "commitment", "question")
SCHEMA_STANCES = set(SCHEMA["properties"]["candidates"]["items"]["properties"]["stance"]["enum"])


def _who(v) -> str:
    v = str(v or "").strip()
    return v if PSEUDONYM_OR_ROLE.match(v) else ""


def sort_units(
    rows: list[dict], store: Path, model_name: str, emoji_table: dict[str, str], triaging: bool
) -> tuple[list, list, list, int]:
    """Where each unit goes this run: (answered already, to send, work records to sort
    first, bot-only count). Items are (row, cache path, rendered text). Shared by the
    run and the dry-run estimate, so the estimate counts what the run will do."""
    cached, todo, records, bots = [], [], [], 0
    for row in rows:
        rendered = render(row, emoji_table)
        path = store / f"{unit_key(rendered, model_name)}.json"
        if path.exists():
            cached.append((row, path, rendered))
        elif bots_only(row):
            bots += 1
        elif triaging and is_record(row):
            records.append((row, path, rendered))
        else:
            todo.append((row, path, rendered))
    return cached, todo, records, bots


def request_chars(batch_sizes: list[int], system: str, schema: dict) -> tuple[int, int]:
    """(characters of the instructions and schema every call carries, characters of one
    call's conversations) for a batch of conversations of these rendered sizes: what
    `run` sends, heading and separators included."""
    fixed = len(system) + len(json.dumps(schema))
    text = sum(len(f"### Conversation {k}\n") + n for k, n in enumerate(batch_sizes, 1)) + 2 * (len(batch_sizes) - 1)
    return fixed, text


def batches(
    todo: list, max_chars: int = BATCH_CHARS, max_units: int = BATCH_UNITS, size=lambda item: len(item[2])
) -> list[list]:
    """Pack conversations into calls, in order, without splitting one."""
    out, cur, total = [], [], 0
    for item in todo:
        n = size(item)
        if cur and (total + n > max_chars or len(cur) >= max_units):
            out.append(cur)
            cur, total = [], 0
        cur.append(item)
        total += n
    if cur:
        out.append(cur)
    return out


def extract(
    units_path: Path,
    cache: Path,
    model: Model,
    *,
    quiet: bool = False,
    emoji_table: dict[str, str] | None = None,
    triage_model: Model | None = None,
) -> ExtractResult:
    emoji_table = emoji_table if emoji_table is not None else emoji_mod.table()
    progress = None if quiet else sys.stderr
    store = cache / "extract"
    store.mkdir(exist_ok=True)
    os.chmod(store, 0o700)
    rows = [json.loads(line) for line in units_path.read_text(encoding="utf-8").splitlines() if line]
    result = ExtractResult()
    per_unit: dict[str, list[dict]] = {}
    cached, todo, records, result.bots = sort_units(rows, store, model.name, emoji_table, triage_model is not None)
    for row, path, _ in cached:
        per_unit[row["id"]] = json.loads(path.read_text(encoding="utf-8"))["candidates"]
    result.cached = len(cached)
    result.records = len(records)
    if records:
        keep = {id(x) for x in triage(records, cache / "triage", triage_model, result, progress)}
        todo += [x for x in records if id(x) in keep]
        # Back in the order they were read, so batches stay the same from run to run.
        order = {row["id"]: k for k, row in enumerate(rows)}
        todo.sort(key=lambda x: order[x[0]["id"]])

    def run(batch):
        text = "\n\n".join(f"### Conversation {k}\n{rendered}" for k, (_, _, rendered) in enumerate(batch, 1))
        answer = model.complete_json(SYSTEM, text, SCHEMA, max_tokens=16000)
        by_conv, dropped = route([row for row, _, _ in batch], answer.get("candidates"))
        out = []
        for k, (row, path, _) in enumerate(batch, 1):
            kept, d = clean(row, by_conv[k])
            dropped += d
            write_private(path, json.dumps({"unit": row["id"], "candidates": kept}, ensure_ascii=False))
            out.append((row["id"], kept))
        return out, dropped

    groups = batches(todo, *batch_limits(model.name))
    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(run, b): b for b in groups}
        try:
            for f in as_completed(futures):
                batch = futures[f]
                done += len(batch)
                try:
                    found, dropped = f.result()
                except ModelError as e:
                    if e.fatal:
                        raise
                    result.failed.extend(row["id"] for row, _, _ in batch)
                    continue
                except Exception:  # an answer we couldn't use: these units are retried next run
                    result.failed.extend(row["id"] for row, _, _ in batch)
                    continue
                for uid, kept in found:
                    per_unit[uid] = kept
                result.sent += len(batch)
                result.dropped += dropped
                if progress:
                    print(
                        f"\r  Finding decisions and commitments ... {done:,}/{len(todo):,}",
                        end="",
                        file=progress,
                        flush=True,
                    )
        except BaseException:
            for f in futures:
                f.cancel()
            raise
    result.calls = len(groups)
    if progress and todo:
        print(file=progress)
    seen = set()
    for row in rows:
        by_ts = {m["ts"]: m for m in row["messages"]}
        for c in per_unit.get(row["id"], []):
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            if describes_work(c, by_ts):  # by code, cached answers included
                result.work += 1
                continue
            if c["type"] == "commitment":  # read again by code, cached answers included
                said = " ".join(by_ts[s]["text"] for s in c["sources"] if s in by_ts)
                d = dates.due(said, c["sources"][0])
                if d or re.search(r"\d", c.get("due", "")):
                    c["due"] = d
            result.candidates.append(c)
    return result


@dataclass
class Plan:
    """What `extract` would send for these units, worked out without a model."""

    cached: int = 0
    bots: int = 0
    records: int = 0  # work records with no extraction answer yet
    unsorted: int = 0  # of those, not yet sorted by the small model
    kept_share: float = 1.0  # share of the unsorted records assumed to go on to the full read
    units: int = 0  # conversations sent for the full read
    calls: int = 0  # extraction calls
    chars: int = 0  # characters sent in them, instructions and schema included
    system_chars: int = 0  # instructions and schema of one extraction call
    triage_calls: int = 0
    triage_chars: int = 0
    triage_system_chars: int = 0


DEFAULT_KEPT_SHARE = 0.47  # share of work records the sorter passes on, until this cache has MIN_SORTED answers
MIN_SORTED = 50  # sorter answers needed before their kept share is trusted over the default


def plan(
    units_path: Path,
    cache: Path,
    model_name: str,
    triage_name: str | None,
    emoji_table: dict[str, str] | None = None,
) -> Plan:
    """Count the extraction and triage calls, and the characters in them, from the units,
    the cache and the batching `extract` uses. Exact except for work records the sorter
    hasn't seen yet: how many of those it passes on is assumed, from its cached answers
    when there are enough of them, else DEFAULT_KEPT_SHARE."""
    emoji_table = emoji_table if emoji_table is not None else emoji_mod.table()
    rows = [json.loads(line) for line in units_path.read_text(encoding="utf-8").splitlines() if line]
    order = {row["id"]: k for k, row in enumerate(rows)}
    cached, todo, records, bots = sort_units(rows, cache / "extract", model_name, emoji_table, triage_name is not None)
    p = Plan(cached=len(cached), bots=bots, records=len(records))
    sent = [(order[row["id"]], len(rendered)) for row, _, rendered in todo]
    unsorted, passed, held = [], 0, 0
    for row, _, rendered in records:
        answer = cache / "triage" / f"{triage_key(rendered, triage_name)}.json"
        if not answer.exists():
            unsorted.append((order[row["id"]], len(rendered)))
        elif json.loads(answer.read_text(encoding="utf-8"))["keep"]:
            passed += 1
            sent.append((order[row["id"]], len(rendered)))
        else:
            held += 1
    p.unsorted = len(unsorted)
    p.kept_share = passed / (passed + held) if passed + held >= MIN_SORTED else DEFAULT_KEPT_SHARE
    # The share that goes on is assumed to be the longest records: the sorter passes on
    # the ones with substance, which are longer than most. This overcounts calls a
    # little; spreading the share evenly would undercount them more.
    keep_n = round(len(unsorted) * p.kept_share)
    sent += sorted(unsorted, key=lambda item: (-item[1], item[0]))[:keep_n]
    sent.sort()
    p.units = len(sent)
    p.system_chars = len(SYSTEM) + len(json.dumps(SCHEMA))
    for group in batches([n for _, n in sent], *batch_limits(model_name), size=lambda n: n):
        fixed, text = request_chars(group, SYSTEM, SCHEMA)
        p.calls += 1
        p.chars += fixed + text
    if unsorted:
        p.triage_system_chars = len(TRIAGE_SYSTEM) + len(json.dumps(TRIAGE_SCHEMA))
        for group in batches([n for _, n in unsorted], TRIAGE_CHARS, TRIAGE_UNITS, size=lambda n: n):
            fixed, text = request_chars(group, TRIAGE_SYSTEM, TRIAGE_SCHEMA)
            p.triage_calls += 1
            p.triage_chars += fixed + text
    return p
