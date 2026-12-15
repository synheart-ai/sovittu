"""Write the sample Sovittu ships (src/sovittu/sample/): Larkspur's export, and
what a real audit of it found.

    ANTHROPIC_API_KEY=… uv run python -m bench.sample

The export is the benchmark's scenario, unzipped, with the follow-ups below. The audit runs Sovittu's own
`audit` on it, in a fresh temporary home, with the model given (Claude Opus by
default), so `sovittu sample` shows what Sovittu really finds, not a mock-up.
Run it again after changing the scenario or the cache's format; the tests say
when it's needed. It costs about half a dollar with Claude Opus.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from bench import scenario
from bench.scenario import T
from sovittu import sample
from sovittu.cli.app import main as sovittu

# What happened next. The benchmark's conversations test finding decisions, so none
# says whether one was carried out; the sample adds the follow-ups a real workspace
# has, so its report shows what Sovittu does with them. Some decisions are carried
# out, one late, and some never: the API key rotation, the partitioning migration
# and the case study get no follow-up.
FOLLOW_UPS = [
    ("eng-migrations-done", "eng", "2026-01-16 16:30", False, [
        T("tomas", "Schema migrations for the scheduling service are merged and running on staging. Postgres is ready for it."),
    ], []),
    ("eng-pipeline-done", "eng", "2026-02-26 11:00", True, [
        T("lin", "The release pipeline is done: a Tuesday release is now one click from the deploy page.", tada=3),
        T("priya", "Amazing. I'll tell support the first weekly release goes out March 3."),
    ], []),
    ("eng-first-weekly", "eng", "2026-03-03 15:00", False, [
        T("lin", "First weekly release shipped: 2026.03.03 is live."),
    ], []),
    ("eng-export-shipped", "eng", "2026-06-17 10:00", False, [
        T("tomas", "Export pagination fix for Brightwater is deployed, a week later than I said. Exports over 10k rows work now."),
    ], []),
    ("eng-first-biweekly", "eng", "2026-11-17 15:00", False, [
        T("lin", "Release 2026.11.17 is out, the first on the two-week schedule."),
    ], []),
    ("product-pricing-live", "product", "2026-01-30 17:00", False, [
        T("priya", "Per-seat Team pricing is live: the pricing page and the in-app plan picker are updated."),
    ], []),
    ("product-pricing-10-live", "product", "2026-05-28 16:00", False, [
        T("priya", "The pricing page now shows $10 per seat, and $8 with annual billing. Done."),
    ], []),
    ("product-ical-off", "product", "2026-09-30 17:00", False, [
        T("dara", "The legacy iCal export is turned off. Brightwater moved to calendar sync last week."),
    ], []),
    ("ops-pagerduty-done", "ops", "2026-03-30 12:00", False, [
        T("lin", "PagerDuty rotations are set up for the scheduling service, and its email alerts are turned off."),
    ], []),
    ("general-jd-done", "general", "2026-09-18 15:00", False, [
        T("sam", "The draft job description for the second support engineer is in the hiring folder."),
    ], []),
]  # fmt: skip

# Done reactions on commitments that were kept, on the commitment's own message.
DONE = {("eng-db", 4), ("ops-pagerduty", 1), ("general-hiring", 1)}


def conversations() -> list:
    out = []
    for conv_id, channel, start, thread, msgs, labels in scenario.CONVERSATIONS:
        msgs = [
            {**m, "reactions": {**m["reactions"], "white_check_mark": 1}} if (conv_id, k) in DONE else m
            for k, m in enumerate(msgs)
        ]
        out.append((conv_id, channel, start, thread, msgs, labels))
    return out + FOLLOW_UPS


def write_export() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        zp = Path(tmp) / "larkspur.zip"
        scenario.build(zp, conversations())
        if sample.EXPORT.exists():
            shutil.rmtree(sample.EXPORT)
        with zipfile.ZipFile(zp) as z:
            z.extractall(sample.EXPORT)


def write_results(model: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        zp = sample.write_export(Path(tmp) / "larkspur.zip")
        os.environ["SOVITTU_HOME"] = str(home)
        argv = [
            "audit", str(zp), "--channels", "all", "--since", sample.SINCE, "--until", sample.UNTIL,
            "--name", sample.NAME, "--model", model, "--yes", "--out", str(Path(tmp) / "report"),
        ]  # fmt: skip
        if sovittu(argv) != 0:
            sys.exit("the audit failed: nothing was written")
        cache = home / "cache"
        results = json.loads((cache / "results.json").read_text(encoding="utf-8"))
        results["settings"]["sample"] = True
        (cache / "results.json").write_text(json.dumps(results), encoding="utf-8")
        if sample.RESULTS.exists():
            shutil.rmtree(sample.RESULTS)
        sample.RESULTS.mkdir()
        for name in sample.RESULT_FILES:
            shutil.copyfile(cache / name, sample.RESULTS / name)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--model", default="anthropic:claude-opus-5-5")
    args = p.parse_args()
    write_export()
    write_results(args.model)
    print(f"  Wrote {sample.EXPORT} and {sample.RESULTS}")


if __name__ == "__main__":
    main()
