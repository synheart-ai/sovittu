"""The sample: Larkspur, a made-up company, to try Sovittu without your own Slack.

`export/` is its Slack export, unzipped: the conversations written by hand for the
benchmark (bench/scenario.py), and what happened next (bench/sample.py).
`results/` is what an audit of it with Claude Opus found, as the cache holds it,
so the report and review open without a model. `python -m bench.sample` writes
both again; tests check they still match the scenario and still build a report.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
EXPORT = HERE / "export"
RESULTS = HERE / "results"
NAME = "Larkspur"
SINCE, UNTIL = "2026-01-01", "2026-11-30"

# What the report and review read from the cache. The model's raw answers aren't
# needed and aren't shipped: a --live run asks again in a home of its own.
RESULT_FILES = (
    "results.json",
    "private.json",
    "units.jsonl",
    "labels.json",
    "evidence.json",
    "lines.json",
    "shipped.json",
    "topics.json",
    "leaks.json",
)


def write_export(path: Path) -> Path:
    """Zip the sample export to `path`, as Slack would."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(EXPORT.rglob("*.json")):
            z.write(f, f.relative_to(EXPORT).as_posix())
    return path


def install(cache: Path) -> None:
    """Put the shipped results in `cache`, replacing whatever an earlier sample left."""
    from sovittu.pipeline.prepare import private_dir

    if cache.exists():
        shutil.rmtree(cache)
    private_dir(cache)
    for name in RESULT_FILES:
        shutil.copyfile(RESULTS / name, cache / name)
        (cache / name).chmod(0o600)
