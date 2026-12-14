"""Measure how well a model finds decisions, commitments and open questions.

    uv run python -m bench.run --model anthropic:claude-opus-5-5 --model local:qwen3:8b --runs 3

Each run builds the made-up Larkspur workspace (bench/scenario.py), prepares it
with Sovittu's own code (pseudonyms included) in a fresh temporary home, runs
the extraction step with the model, then the grouping step (which asks the same
model about borderline pairs and revisits, as an audit does), and scores what
they found against the answer key (bench/score.py). Nothing is cached between runs, so every run asks
the model again. Results are printed and written as JSON to --out.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from bench import scenario
from bench.score import Score, mean, score
from sovittu.inputs.export import SlackExport
from sovittu.pipeline import extract as extract_mod
from sovittu.pipeline import group as group_mod
from sovittu.pipeline import model as model_mod
from sovittu.pipeline.prepare import prepare, select_channels

REOPEN_GAP = 14  # days: audit's default --reopen-gap


def run_once(spec: str, work: Path) -> tuple[Score, dict]:
    export_path = work / "larkspur-export.zip"
    key = scenario.build(export_path)
    home = work / "home"
    with SlackExport(export_path) as export:
        channels = select_channels(export, ["all"], [])
        prepared = prepare(
            export,
            channels,
            date.fromisoformat(scenario.SINCE),
            date.fromisoformat(scenario.UNTIL),
            home,
            read_images=False,
        )
    model = model_mod.load(spec)
    started = time.monotonic()
    ex = extract_mod.extract(prepared.units_path, home / "cache", model, quiet=True)
    took = time.monotonic() - started
    started = time.monotonic()
    clusters, _ = group_mod.group(copy.deepcopy(ex.candidates), model, gap_days=REOPEN_GAP)
    grouping = time.monotonic() - started
    s = score(key, ex.candidates, clusters)
    u = getattr(model, "usage", None)
    info = {
        "seconds": round(took, 1),
        "grouping_seconds": round(grouping, 1),
        "calls": ex.calls,
        "failed_units": len(ex.failed),
        "input_tokens": getattr(u, "input_tokens", 0),
        "output_tokens": getattr(u, "output_tokens", 0),
        "cost_usd": model_mod.cost(model.name, u) if u is not None else None,
        "units": prepared.units,
        "messages": prepared.messages,
        "candidates": ex.candidates,  # what the model reported, to rescore without asking again
    }
    return s, info


def _pct(x: float) -> str:
    return f"{100 * x:5.1f}%"


def report(spec: str, runs: list[tuple[Score, dict]]) -> str:
    scores = [s for s, _ in runs]
    m = mean(scores)
    last, info = runs[-1]
    lines = [f"\n{spec}  ({len(runs)} run{'s' if len(runs) != 1 else ''})"]
    for name in ("precision", "recall", "f1"):
        v, w = m[name], m[f"lenient_{name}"]
        spread = f"  (range {_pct(v['min']).strip()}–{_pct(v['max']).strip()})" if len(runs) > 1 else ""
        lines.append(f"  {name:<10}{_pct(v['mean'])}{spread}   lenient {_pct(w['mean']).strip()}")
    secs = sum(i["seconds"] for _, i in runs) / len(runs)
    lines.append(f"  time      {secs:6.1f}s a run, {info['calls']} calls, {info['failed_units']} units failed")
    lines.append("  Last run:")
    for t, (found, of) in last.by_type.items():
        lines.append(f"    {t:<11} found {found}/{of}   reported as: {dict(last.confusion[t])}")
    lines.append(
        f"    stance right {last.stance[0]}/{last.stance[1]}; "
        f"reopenings shown in the report {last.reopenings[0]}/{last.reopenings[1]}, "
        f"{len(last.false_reopenings)} false"
    )
    r, f = m["reopenings_found"], m["false_reopenings"]
    lines.insert(
        4,
        f"  reopenings {r['mean']:.1f}/{m['reopenings_of']} (range {r['min']}–{r['max']}), "
        f"false reopenings {f['mean']:.1f} (range {f['min']}–{f['max']})",
    )
    lines.append(f"    due dates right {last.due[0]}/{last.due[1]}")
    lines.append(
        f"    hard negatives reported {last.negatives_hit}/{last.negatives}; "
        f"{last.fp} false positives, {last.duplicates} duplicates, {last.gray} gray-zone"
    )
    if last.misses:
        lines.append(f"    missed: {', '.join(last.misses)}")
    for statement, why in last.false_positives[:10]:
        lines.append(f"    false positive ({why}): {statement}")
    for statement in last.false_reopenings[:10]:
        lines.append(f"    false reopening: {statement}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m bench.run", description=__doc__.split("\n\n")[0])
    p.add_argument(
        "--model", action="append", required=True, help="anthropic:<model> or local:<model>; repeat to compare"
    )
    p.add_argument("--runs", type=int, default=1, help="runs per model (models aren't deterministic; default 1)")
    p.add_argument("--out", type=Path, default=Path("bench/results"), help="where to write the JSON results")
    args = p.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for spec in args.model:
        runs = []
        for k in range(args.runs):
            print(f"  {spec}: run {k + 1}/{args.runs} ...", file=sys.stderr, flush=True)
            with tempfile.TemporaryDirectory(prefix="sovittu-bench-") as tmp:
                try:
                    runs.append(run_once(spec, Path(tmp)))
                except model_mod.ModelError as e:
                    print(f"  {spec}: {e}", file=sys.stderr)
                    break
        if not runs:
            continue
        print(report(spec, runs))
        out = args.out / f"{stamp}-{spec.replace(':', '_').replace('/', '_')}.json"
        out.write_text(
            json.dumps(
                {
                    "model": spec,
                    "summary": mean([s for s, _ in runs]),
                    "runs": [{"score": s.as_dict(), **info} for s, info in runs],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        print(f"  Results: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
