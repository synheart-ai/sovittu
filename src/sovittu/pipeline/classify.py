"""Fixed labels for every decision, commitment and question, so no state is left to guess.

"No evidence found" means something only when proof was expected and could have
been seen. Each item gets four labels from closed lists, chosen by the model and
checked by code:

- area: who it belongs to (engineering, product, ..., operations);
- kind: what carrying it out means (`change`, `plan`, `rule`, `choice`);
- proof: where proof that it happened would show (`github`, `linear`, `notion`,
  `slack`, `elsewhere` with the tool named, or `nowhere`);
- and whether it is really a decision or commitment at all.

`status` then sets one state per item by code, from those labels, the evidence
and the dates (see STATUS). Labels are cached per item text, so a re-run asks
only about new items.
"""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from pathlib import Path

from sovittu.pipeline import evidence as ev_mod
from sovittu.pipeline.group import Cluster
from sovittu.pipeline.model import Model, ModelError

PROMPT_VERSION = "5"
BATCH = 30
WORKERS = 8
TOO_EARLY_DAYS = 14
# Short forms the story and explorer show in small boxes, written by the model to fit
# rather than cut: a title for tickets, tabs and chips; a line for cards and boxes.
# One place for the limits: the web contract documents the same numbers (a test checks).
TITLE_WORDS, TITLE_CHARS = 4, 28
LINE_WORDS, LINE_CHARS = 10, 64

AREAS = (
    "engineering",
    "product",
    "design",
    "research",
    "marketing",
    "sales",
    "finance",
    "people",
    "legal-compliance",
    "operations",
)
KINDS = ("change", "plan", "rule", "choice")
PROOF = ("github", "linear", "notion", "slack", "elsewhere", "nowhere")
# Where each source's messages come from: a channel prefix (Slack has none).
SOURCE_PREFIX = {"github": "gh.", "linear": "linear.", "notion": "notion."}

# One state per decision or commitment, in the order they are decided.
DONE, REVERSED, NOT_FOUND, OUTSIDE, TOO_EARLY, NO_ACTION, NOT_DECISION, NOT_CHECKED = (
    "done",
    "reversed",
    "not_found",
    "outside",
    "too_early",
    "no_action",
    "not_decision",
    "not_checked",
)
STATUS = {
    NOT_CHECKED: "not labelled yet (a failed call, or changed in review): run audit to check it",
    DONE: "proof it was carried out",
    REVERSED: "proof it was undone, dropped or replaced",
    NOT_DECISION: "not a decision or commitment: reject it in review",
    NO_ACTION: "a choice or a standing rule: nothing to carry out",
    OUTSIDE: "proof would be in a tool that wasn't read",
    TOO_EARLY: "made or due too close to the end of the period to expect proof",
    NOT_FOUND: "proof was expected in what was read, and none was found",
}
# The ones whose proof could be checked: the base of every follow-through share.
CHECKABLE = (DONE, REVERSED, NOT_FOUND)

SYSTEM = """You label decisions, commitments and open questions found in a team's conversations, so a
report can say exactly what each one is. People appear as pseudonyms such as P-3fa1.

For each numbered item give:
- area, the part of the company it belongs to: engineering (code, infrastructure,
  security, releases), product (what to build, scope, features), design (UI, UX,
  copy, brand look), research (studies, data science, experiments), marketing,
  sales, finance (pricing, billing terms, payments, budgets), people (hiring, roles,
  ownership, HR, contractors), legal-compliance (privacy, terms, audits, policies
  required by law or certification), operations (company process, tools for the
  company, meetings, vendors).
- kind, what carrying it out would mean:
  change: build, alter, remove or configure something (code, infrastructure,
    settings, content, a vendor switch). Proof is the work being done.
  plan: a one-off or dated action, or a hold until something happens ("release on
    Friday", "hold the release until the test passes", "test tomorrow"). Proof is
    it happening.
  rule: a standing rule or convention from now on ("all PRs need a review",
    "decisions go in the Linear update"). Nothing is finished; it is followed or not.
  choice: a direction, priority, scope or ownership call with nothing to build,
    including "won't do", "keep as is", "not now" and who owns what. A design or
    technical choice that someone has to implement ("adopt event sourcing for
    orders", "move uploads to object storage", "use Postgres") is a change, not a
    choice.
  A commitment is always change or plan. An open question is always choice.
- proof, where proof that it was carried out would most likely show, from what
  this team's sources are: github (pull requests, merges, issues), linear (issues,
  projects), notion (pages), slack (someone saying it was done), elsewhere (a tool
  not among the sources read, e.g. a cloud console, an HR or payroll tool, a
  CRM, a design tool, a CMS, email, a meeting), nowhere (choices and rules). Use only sources listed as read,
  else elsewhere.
- tool: when proof is elsewhere, the tool or place, in one or two words; else "".
- title: the item in at most 4 words and 28 characters, a noun phrase a reader
  recognises at a glance ("Postgres for billing", "Weekly release train"). No
  ending punctuation.
- line: the item in at most 10 words and 64 characters, a plain sentence that
  keeps what was chosen ("Billing moves to Postgres before the March launch."). Never
  cut a sentence short; say less instead. Use only words from the subject and
  statement: never add a channel, repository or system name they don't contain.
- real: false when the item isn't really a decision, commitment or question: a status
  update, an intention for the next day or two ("we'll test tomorrow"), a
  one-line remark about a single pull request, an unanswered proposal, an
  observation. Else true.

Choose from the lists exactly. When unsure between change and plan, choose plan;
between rule and choice, choose choice."""

SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "integer"},
                    "area": {"type": "string", "enum": list(AREAS)},
                    "kind": {"type": "string", "enum": list(KINDS)},
                    "proof": {"type": "string", "enum": list(PROOF)},
                    "tool": {"type": "string"},
                    "title": {"type": "string"},
                    "line": {"type": "string"},
                    "real": {"type": "boolean"},
                },
                "required": ["item", "area", "kind", "proof", "tool", "title", "line", "real"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["labels"],
    "additionalProperties": False,
}


def fits(text: str, words: int, chars: int) -> bool:
    return bool(text) and len(text.split()) <= words and len(text) <= chars and "…" not in text


def _stored_ok(title: str, line: str) -> bool:
    """Short forms both present and fitting, or both left out after the last try."""
    return (not title and not line) or (fits(title, TITLE_WORDS, TITLE_CHARS) and fits(line, LINE_WORDS, LINE_CHARS))


@dataclass(frozen=True)
class Labels:
    area: str
    kind: str
    proof: str
    tool: str
    real: bool
    title: str = ""  # at most TITLE_WORDS words and TITLE_CHARS characters
    line: str = ""  # at most LINE_WORDS words and LINE_CHARS characters

    @staticmethod
    def read(d, strict: bool = False) -> Labels | None:
        """From a stored or answered dict, only when every value is one allowed.
        `strict` (a fresh answer before the last try): short forms that are missing or
        don't fit reject the answer, so it is asked again; otherwise they are dropped
        and the labels kept."""
        if not isinstance(d, dict):
            return None
        area, kind, proof, real = d.get("area"), d.get("kind"), d.get("proof"), d.get("real")
        if area not in AREAS or kind not in KINDS or proof not in PROOF or not isinstance(real, bool):
            return None
        if kind in ("change", "plan") and proof == "nowhere":
            return None  # a change with nowhere to show it contradicts itself: asked again
        tool = " ".join(str(d.get("tool") or "").split())[:40] if proof == "elsewhere" else ""
        title = " ".join(str(d.get("title") or "").split()).rstrip(".")
        line = " ".join(str(d.get("line") or "").split())
        if not _stored_ok(title, line) or (strict and not title):
            if strict:
                return None  # too long for its box: asked again rather than cut
            title = line = ""  # after the last try: keep the labels, show the statement instead
        return Labels(area, kind, proof, tool, real, title, line)


@dataclass
class Stats:
    asked: int = 0
    cached: int = 0
    failed: int = 0
    calls: int = 0


def sources_read(channels: list[str]) -> list[str]:
    """Which sources the run read, from its channel names."""
    out = []
    if any(not c.startswith(("gh.", "linear.", "notion.")) for c in channels):
        out.append("slack")
    out += [s for s, p in SOURCE_PREFIX.items() if any(c.startswith(p) for c in channels)]
    return out


def key(cl: Cluster, read: list[str]) -> str:
    f = cl.first
    blob = "\0".join([PROMPT_VERSION, cl.type, f["subject"], f["statement"], ",".join(sorted(read))])
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


def _describe(n: int, cl: Cluster) -> str:
    f = cl.first
    where = f["channel"]
    where = (
        ("GitHub " + where[3:])
        if where.startswith("gh.")
        else where.split(".")[0].capitalize()
        if where.startswith(("linear.", "notion."))
        else "#" + where
    )
    extra = f"; due {f['due']}" if f.get("due") else ""
    return (
        f"[{n}] {cl.type} in {where}{extra}\nsubject: {f['subject']}\nstatement: {f['statement']}\n"
        f"systems: {', '.join(sorted({s for c in cl.candidates for s in c['systems']})) or '-'}"
    )


def _too_long(d) -> str:
    """Why an answer's short forms don't fit, in words the model can act on; "" if they do."""
    if not isinstance(d, dict):
        return ""
    out = []
    for name, words, chars in (("title", TITLE_WORDS, TITLE_CHARS), ("line", LINE_WORDS, LINE_CHARS)):
        t = " ".join(str(d.get(name) or "").split()).rstrip("." if name == "title" else "")
        if not t:
            out.append(f"{name} was missing")
        elif not fits(t, words, chars):
            why = "it was cut off with …" if "…" in t else f"it was {len(t.split())} words, {len(t)} characters"
            out.append(f"{name}: {why} (at most {words} words, {chars} characters)")
    return "; ".join(out)


ROUNDS = 3  # an answer too long for its box is asked again, with the reason, up to twice


def label(clusters: list[Cluster], read: list[str], model: Model, store: dict, progress=None) -> Stats:
    """Ask for the labels of every item without cached ones; answers go into `store`
    (key → labels). Short forms that don't fit are asked again with the reason."""
    stats = Stats()
    todo = []
    for cl in clusters:
        if Labels.read(store.get(key(cl, read))):
            stats.cached += 1
        else:
            todo.append(cl)
    head = "Sources read: " + ", ".join(read) + "\n\n"
    total, done = len(todo), 0

    def run(batch, notes, last):
        text = head + "\n\n".join(
            _describe(n, cl)
            + (
                f"\nYour last answer was too long: {notes[key(cl, read)]}. Say less, in fewer words."
                if key(cl, read) in notes
                else ""
            )
            for n, cl in enumerate(batch, 1)
        )
        got = model.complete_json(SYSTEM, text, SCHEMA, max_tokens=8000).get("labels")
        out, long = {}, {}
        for d in got if isinstance(got, list) else []:
            n = d.get("item") if isinstance(d, dict) else None
            if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(batch)):
                continue
            lab = Labels.read(d, strict=not last)
            if lab is None:
                lab = Labels.read(d)  # the labels themselves may be fine: keep them, ask again for the short forms
                if lab is None:
                    continue
                if why := _too_long(d):
                    long[key(batch[n - 1], read)] = why
            if lab.proof in SOURCE_PREFIX or lab.proof == "slack":
                lab = lab if lab.proof in read else replace(lab, proof="elsewhere", tool=lab.proof.capitalize())
            if batch[n - 1].type == "commitment" and lab.kind not in ("change", "plan"):
                lab = replace(lab, kind="plan", proof=lab.proof if lab.proof != "nowhere" else "elsewhere")
            if batch[n - 1].type == "question":
                lab = replace(lab, kind="choice", proof="nowhere", tool="")
            out[key(batch[n - 1], read)] = lab.__dict__ | {"p": PROMPT_VERSION}
        return out, long

    notes: dict[str, str] = {}
    answered: set[str] = set()
    for round_ in range(ROUNDS):
        if not todo:
            break
        batches = [todo[i : i + BATCH] for i in range(0, len(todo), BATCH)]
        pool = ThreadPoolExecutor(max_workers=WORKERS)
        futures = {pool.submit(run, b, notes, round_ == ROUNDS - 1): b for b in batches}
        notes, retry = {}, []
        try:
            for f in as_completed(futures):
                batch = futures[f]
                try:
                    got, long = f.result()
                except ModelError as e:
                    if e.fatal:
                        raise
                    continue  # left unlabelled; asked again next run
                fresh = [k for k in got if k not in answered]
                answered.update(got)
                store.update(got)
                stats.asked += len(fresh)
                stats.calls += 1
                done += len(fresh)
                notes.update(long)
                retry += [cl for cl in batch if key(cl, read) in long]
                if progress:
                    print(
                        f"\r  Labelling decisions, commitments and questions ... {done:,}/{total:,}",
                        end="",
                        file=progress,
                        flush=True,
                    )
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        todo = retry
    stats.failed = total - stats.asked
    if progress and total:
        print(file=progress)
    return stats


def labels_of(cl: Cluster, read: list[str], store: dict) -> Labels | None:
    """Its labels; after a merge in review, those of any statement in it that led
    an item when it was labelled."""
    got = Labels.read(store.get(key(cl, read)))
    for c in cl.candidates[1:]:
        if got:
            break
        got = Labels.read(store.get(key(Cluster(id=cl.id, type=cl.type, candidates=[c]), read)))
    return got


def _day(ts: str) -> date:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date()


def status(cl: Cluster, ev: ev_mod.Evidence, lab: Labels | None, until: date, confirmed: bool = False) -> str:
    """The one state of a decision or commitment. Proof seen wins; then what the
    labels say about whether proof could be expected; `not_found` only when it
    could. `confirmed`: you confirmed it in review, so it is a decision whatever
    the labels say."""
    if ev.state == ev_mod.FOUND:
        return DONE
    if ev.state == ev_mod.CONTRARY:
        return REVERSED
    if lab is None:  # not labelled yet: claim nothing
        return NOT_CHECKED
    if not lab.real and not confirmed:
        return NOT_DECISION
    if cl.type == "decision" and lab.kind in ("rule", "choice"):
        return NO_ACTION
    if lab.proof != "nowhere" and lab.proof not in SOURCE_PREFIX and lab.proof != "slack":
        return OUTSIDE  # elsewhere: a tool that wasn't read
    if lab.proof == "nowhere":  # only a commitment mislabelled before checks: claim nothing
        return NOT_CHECKED
    due = ev_mod.due_date(cl.first.get("due", ""))
    made = _day(cl.first["ts"])
    if due is not None:  # a date to keep decides: past due is checkable, due later is too early
        return TOO_EARLY if due > until else NOT_FOUND
    if (until - made).days < TOO_EARLY_DAYS:
        return TOO_EARLY
    return NOT_FOUND


def load(cache: Path) -> dict:
    path = cache / "labels.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except json.JSONDecodeError:
        data = {}
    return data if isinstance(data, dict) else {}


# Short lines for other statements shown in small boxes (a reopening's own words), keyed
# by the text itself, so they survive review changes that regroup items.
LINES = "lines.json"
LINES_VERSION = "1"
LINES_SYSTEM = f"""Each numbered statement below is a decision or a change to one, from a team's
messages. Rewrite each as one plain sentence of at most {LINE_WORDS} words and {LINE_CHARS} characters
that keeps what was chosen. Never cut a sentence short; say less instead. Keep
placeholders like P-1a2b, [name] and [email] as they are. Answer with JSON only."""
LINES_SCHEMA = {
    "type": "object",
    "properties": {
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"n": {"type": "integer"}, "line": {"type": "string"}},
                "required": ["n", "line"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["lines"],
    "additionalProperties": False,
}


def line_key(text: str) -> str:
    return hashlib.sha256(f"{LINES_VERSION}\n{text}".encode()).hexdigest()[:24]


def line_for(text: str, store: dict) -> str:
    """The short line for `text`, or "" when there's none (the text is shown as is)."""
    got = store.get(line_key(text))
    return got if isinstance(got, str) else ""


def shorten(texts: list[str], model: Model, store: dict) -> Stats:
    """Write a short line for each text longer than a line, into `store`. One that
    doesn't fit is asked again with the reason, up to ROUNDS times, then left out."""
    stats = Stats()
    todo = []
    for t in dict.fromkeys(texts):
        if fits(t, LINE_WORDS, LINE_CHARS) or line_key(t) in store:
            stats.cached += 1
        else:
            todo.append(t)
    total, notes = len(todo), {}
    for round_ in range(ROUNDS):
        if not todo:
            break
        retry = []
        for i in range(0, len(todo), 40):
            batch = todo[i : i + 40]
            text = "\n".join(
                f"[{n}] {t}" + (f" (your last line was too long: {notes[t]})" if t in notes else "")
                for n, t in enumerate(batch, 1)
            )
            try:
                got = model.complete_json(LINES_SYSTEM, text, LINES_SCHEMA, max_tokens=4000).get("lines")
            except ModelError as e:
                if e.fatal:
                    raise
                continue
            stats.calls += 1
            for d in got if isinstance(got, list) else []:
                n = d.get("n") if isinstance(d, dict) else None
                if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(batch)):
                    continue
                t, ln = batch[n - 1], " ".join(str(d.get("line") or "").split())
                if fits(ln, LINE_WORDS, LINE_CHARS):
                    store[line_key(t)] = ln
                    stats.asked += 1
                elif round_ == ROUNDS - 1:
                    store[line_key(t)] = ""  # never fit: shown as written, and not asked again
                else:
                    notes[t] = f"{len(ln.split())} words, {len(ln)} characters" if ln else "it was missing"
                    retry.append(t)
        todo = retry
    stats.failed = total - stats.asked
    return stats
