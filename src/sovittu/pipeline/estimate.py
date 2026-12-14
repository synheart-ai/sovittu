"""The dry run's estimate of what an audit sends to a model.

Extraction and sorting are counted by the code the run itself uses (extract.plan:
which conversations are sent, the same batches, the characters in each call), so
their call counts are exact and their size is only a tokenizer away. What shipped
is counted from the merged pull requests the same way. Grouping, labelling and
evidence checks depend on what extraction finds, so they are scaled from a
previous run in the cache when there is one, else from the default rates below.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from sovittu.pipeline import classify as cls_mod
from sovittu.pipeline import evidence as ev_mod
from sovittu.pipeline import extract as extract_mod
from sovittu.pipeline import group as group_mod
from sovittu.pipeline import model as model_mod
from sovittu.pipeline import shipped as shipped_mod
from sovittu.pipeline import topics as topics_mod
from sovittu.pipeline.prepare import CHARS_PER_TOKEN_RANGE

# Default rates, per conversation sent for the full read, until the cache holds a
# previous run: items labelled, evidence candidates, borderline pairs asked, and
# decisions and questions offered to the earlier decision they may revisit; then
# calls to join shipped features per call reading pull requests.
# Measured on a large, GitHub-heavy workspace; they only set a starting point.
LABELLED_PER_UNIT = 0.034
EVIDENCE_PER_UNIT = 0.21
PAIRS_PER_UNIT = 0.006
# Revisits extraction marked (0.003), plus about one in six other decisions and
# questions, which share a subject word or system with an earlier decision.
LINKS_PER_UNIT = 0.003 + LABELLED_PER_UNIT / 6
JOIN_CALLS_PER_SHIPPED_CALL = 0.44
# Characters each item adds to a call, beyond its instructions and schema.
LABEL_CHARS, EVIDENCE_CHARS, PAIR_CHARS, LINK_CHARS = 240, 325, 560, 2450
JOIN_CALL_CHARS = 9_000  # one join call, which lists every feature found so far
LABEL_ITEMS_PER_CALL = cls_mod.BATCH
EVIDENCE_ITEMS_PER_CALL = 35  # batches stop at BATCH_ITEMS, but whole decisions travel together
MIN_CACHED_TOKENS = 1024  # shorter instructions aren't cached by the provider
WORKERS = extract_mod.WORKERS  # calls in flight at once: each writes the cache before one can read it

LATER = ("topics and grouping", "what shipped", "labelling", "checking evidence")


@dataclass
class Part:
    step: str
    spec: str | None  # the model asked
    calls: int
    chars: int = 0  # everything sent in these calls, instructions and schema included
    system_chars: int = 0  # of those, what every call repeats (cached after the first)
    out_tokens: int = 0
    tokens: int | None = None  # input tokens, when measured on an earlier run: no range
    cache_read: int = 0  # of `tokens`


@dataclass
class Totals:
    calls: int
    input_tokens: int
    cache_read_tokens: int
    output_tokens: int
    usd: float | None  # None: a model with no known price


def _name(spec: str | None) -> tuple[str, str]:
    try:
        return model_mod.parse_spec(spec)
    except model_mod.ModelError:
        return "anthropic", model_mod.DEFAULT_ANTHROPIC


def usage_of(part: Part, chars_per_token: float) -> model_mod.Usage:
    """What the part would add to a model's Usage, the instructions cached after the
    first calls (one per worker, in flight together, each writes the cache)."""
    if part.tokens is not None:
        return model_mod.Usage(
            input_tokens=part.tokens,
            output_tokens=part.out_tokens,
            calls=part.calls,
            cache_read_tokens=part.cache_read,
        )
    u = model_mod.Usage(
        input_tokens=math.ceil(part.chars / chars_per_token),
        output_tokens=part.out_tokens,
        calls=part.calls,
    )
    system = math.ceil(part.system_chars / chars_per_token)
    if system >= MIN_CACHED_TOKENS and part.calls > WORKERS:
        u.cache_write_tokens = WORKERS * system
        u.cache_read_tokens = (part.calls - WORKERS) * system
    return u


def totals(parts: list[Part], chars_per_token: float) -> Totals:
    calls = inp = read = out = 0
    usd: float | None = 0.0
    for p in parts:
        u = usage_of(p, chars_per_token)
        calls, inp, read, out = calls + u.calls, inp + u.input_tokens, read + u.cache_read_tokens, out + u.output_tokens
        provider, name = _name(p.spec)
        if provider == "local":
            continue
        c = model_mod.cost(name, u)
        usd = None if c is None or usd is None else usd + c
    return Totals(calls, inp, read, out, usd)


def estimate_range(parts: list[Part]) -> tuple[Totals, Totals]:
    """(fewest, most) for the same text: the range the characters-per-token ratio allows."""
    lo, hi = CHARS_PER_TOKEN_RANGE
    return totals(parts, lo), totals(parts, hi)


def models_in(parts: list[Part]) -> list[str]:
    names = []
    for p in parts:
        provider, name = _name(p.spec)
        names.append(name + (" (local, free)" if provider == "local" else ""))
    return list(dict.fromkeys(names))


def build(
    units_path: Path,
    cache: Path,
    *,
    units: int,
    model_spec: str | None,
    extract_spec: str | None,
    triage_spec: str | None,
    emoji_table: dict[str, str],
) -> tuple[list[Part], extract_mod.Plan]:
    """The parts of the run, step by step. `units` is every conversation prepared."""
    ex_spec = extract_spec or model_spec
    ex_name = ":".join(_name(ex_spec))
    tri_name = ":".join(_name(triage_spec)) if triage_spec else None
    plan = extract_mod.plan(units_path, cache, ex_name, tri_name, emoji_table)
    parts: list[Part] = []
    if plan.triage_calls:
        parts.append(
            Part(
                "sorting",
                triage_spec,
                plan.triage_calls,
                plan.triage_chars,
                plan.triage_system_chars,
                out_tokens=plan.unsorted * 3,
            )
        )
    parts.append(Part("extraction", ex_spec, plan.calls, plan.chars, plan.system_chars, out_tokens=plan.units * 100))
    # Later steps work on what extraction finds: only new conversations add to them,
    # once the stores they fill exist.
    sendable = plan.units + plan.cached
    fresh = plan.units / sendable if sendable else 1.0
    parts += _shipped(units_path, cache, model_spec)
    parts += _later(cache, units, fresh, model_spec)
    return [p for p in parts if p.calls], plan


def _shipped(units_path: Path, cache: Path, spec: str | None) -> list[Part]:
    """Reading merged pull requests: counted batch by batch, those already answered free."""
    prs = shipped_mod.merged_prs(units_path)
    if not prs:
        return []
    from sovittu.files import load_json

    store = load_json(cache / "shipped-calls.json", {})
    name = ":".join(_name(spec))
    stub = type("Name", (), {"name": name})()
    groups = shipped_mod.batches(prs)
    calls = chars = 0
    for b in groups:
        text = f"Repository: {b[0].repo}\n\n" + "\n".join(shipped_mod._line(p) for p in b)
        if shipped_mod._key(stub, shipped_mod.SYSTEM, text) not in store:
            calls += 1
            chars += len(shipped_mod.SYSTEM) + len(json.dumps(shipped_mod.SCHEMA)) + len(text)
    system = len(shipped_mod.SYSTEM) + len(json.dumps(shipped_mod.SCHEMA))
    out = [Part("what shipped", spec, calls, chars, system, out_tokens=len(prs) * 25)]
    if calls:  # features are joined where the pull requests were just read
        joins = math.ceil(calls * JOIN_CALLS_PER_SHIPPED_CALL)
        jsys = len(shipped_mod.JOIN_SYSTEM) + len(json.dumps(shipped_mod.JOIN_SCHEMA))
        out.append(Part("what shipped", spec, joins, joins * JOIN_CALL_CHARS, jsys, out_tokens=joins * 300))
    return out


def _later(cache: Path, units: int, fresh: float, spec: str | None) -> list[Part]:
    """Grouping, topics, labels and evidence checks, scaled from the last run's numbers
    when they look like a full run, else from the rates above."""
    learned = _learned(cache, units)

    def share(store: str) -> float:
        return fresh if (cache / store).exists() else 1.0

    labels = round(units * LABELLED_PER_UNIT * share("labels.json"))
    evidence = round(units * EVIDENCE_PER_UNIT * share("evidence.json"))
    pairs = round(units * PAIRS_PER_UNIT * share("asked.json"))
    pairs = min(pairs, group_mod.MAX_ASKS)
    links = min(round(units * LINKS_PER_UNIT * share("asked.json")), group_mod.MAX_LINKS)
    topics = 1 if share("topics.json") else 0
    size = lambda s, c: len(s) + len(json.dumps(c))  # noqa: E731
    lab_calls = -(-labels // LABEL_ITEMS_PER_CALL) if labels else 0
    ev_calls = -(-evidence // EVIDENCE_ITEMS_PER_CALL) if evidence else 0
    lab_sys, ev_sys = size(cls_mod.SYSTEM, cls_mod.SCHEMA), size(ev_mod.VERIFY_SYSTEM, ev_mod.VERIFY_SCHEMA)
    ask_sys, link_sys = (
        size(group_mod.ASK_SYSTEM, group_mod.ASK_SCHEMA),
        size(group_mod.LINK_SYSTEM, group_mod.LINK_SCHEMA),
    )
    parts = [
        Part("grouping", spec, pairs, pairs * (ask_sys + PAIR_CHARS), ask_sys, out_tokens=pairs * 20),
        Part("grouping", spec, links, links * (link_sys + LINK_CHARS), link_sys, out_tokens=links * 15),
        Part(
            "topics",
            spec,
            topics,
            topics * (size(topics_mod.SYSTEM, topics_mod.SCHEMA) + 1400),
            size(topics_mod.SYSTEM, topics_mod.SCHEMA),
            out_tokens=topics * 1000,
        ),
        Part("labelling", spec, lab_calls, labels * LABEL_CHARS + lab_calls * lab_sys, lab_sys, out_tokens=labels * 40),
        Part(
            "evidence", spec, ev_calls, evidence * EVIDENCE_CHARS + ev_calls * ev_sys, ev_sys, out_tokens=evidence * 15
        ),
    ]
    if learned:  # measured on an earlier run: replaces the rates (what shipped is counted apart)
        scale = fresh * units / learned["units"]
        parts = [
            Part(
                "grouping, labelling and evidence",
                spec,
                round(learned["calls"] * scale),
                out_tokens=round(learned["output_tokens"] * scale),
                tokens=round(learned["input_tokens"] * scale),
                cache_read=round(learned["cache_read_tokens"] * scale),
            )
        ]
    return [p for p in parts if p.calls]


def _learned(cache: Path, units: int) -> dict | None:
    """What the grouping, labelling and evidence steps took in the last run recorded in the
    cache, when it read a comparable workspace and sent enough to be a full run (a run
    that mostly found its answers cached says little about a first one)."""
    try:
        run = json.loads((cache / "run.json").read_text(encoding="utf-8"))
        before = run["units"]
        steps = [s for s in run["steps"] if s["step"] in LATER and s.get("calls") is not None]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not steps or not isinstance(before, int) or before <= 0:
        return None
    got = {
        f: sum(int(s.get(f, 0)) for s in steps) for f in ("calls", "input_tokens", "output_tokens", "cache_read_tokens")
    }
    # Shipped is counted exactly: leave its calls out of the comparison and the scaling.
    shipped = next((s for s in steps if s["step"] == "what shipped"), None)
    if shipped:
        for f in got:
            got[f] -= int(shipped.get(f, 0))
    full = before * (LABELLED_PER_UNIT / LABEL_ITEMS_PER_CALL + EVIDENCE_PER_UNIT / EVIDENCE_ITEMS_PER_CALL)
    if got["calls"] < full / 2:
        return None
    return {**got, "units": before}
