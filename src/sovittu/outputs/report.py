"""The private report: two pages from one offline bundle, with the report inside.

`index.html` is the explorer: every decision, commitment, question and shipped
feature, searchable and filtered by area, proof status and month, each opening
with its messages. `story.html` is the story of the year. Both show real names
and the original messages, so they stay on your machine. All numbers come from
`results.metrics`.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path

from sovittu.analysis.results import resolve
from sovittu.files import load_json, write_private

PSEUDONYM = re.compile(r"P-[0-9a-f]{4,12}|P-\?")
# One short label per proof status (classify.STATUS), shown on every decision and commitment.
STATUS_LABEL = {
    "done": "Carried out",
    "reversed": "Reversed or dropped",
    "not_found": "No proof found",
    "outside": "Proof is outside what was read",
    "too_early": "Too early to tell",
    "no_action": "Nothing to carry out",
    "not_decision": "Not a decision",
    "not_checked": "Not checked yet",
}


def status_label(i) -> str:
    """The item's status in words; for proof outside, the tool it would be in."""
    label = STATUS_LABEL.get(i.proof_status, "")
    if i.proof_status == "outside" and i.labels and i.labels.tool:
        label = f"Proof would be in {i.labels.tool}"
    return label


class Names:
    def __init__(self, private: dict):
        self.people = private.get("people", {})
        self.channels = private.get("channels", {})
        self.text = private.get("text", {})

    def name(self, s: str) -> str:
        return PSEUDONYM.sub(lambda m: self.people.get(m[0], "someone" if m[0] == "P-?" else m[0]), s or "")

    def channel(self, unit: str, fallback: str) -> str:
        return self.channels.get(unit, fallback)

    def message(self, unit: str, ts: str) -> str | None:
        return self.text.get(unit, {}).get(ts)


def day(ts: str) -> str:
    d = datetime.fromtimestamp(float(ts), tz=timezone.utc)
    return f"{d:%b} {d.day}, {d.year}"


def build(cache: Path, out_dir: Path) -> Path:
    """Write the explorer (index.html) and the story (story.html); returns the explorer's path."""
    from sovittu.analysis import insights as insights_mod
    from sovittu.analysis import results as results_mod
    from sovittu.inputs import emoji as emoji_mod
    from sovittu.outputs import web_report
    from sovittu.pipeline import shipped as shipped_mod
    from sovittu.pipeline import topics as topics_mod

    settings, items = resolve(cache, unreviewed=True)
    names = Names(load_json(cache / "private.json", {}))
    ins = insights_mod.build(items, topics_mod.load(cache), settings)
    try:
        html = web_report.page()
    except FileNotFoundError:
        raise FileNotFoundError("this install has no report page (web/story.html): reinstall Sovittu") from None
    rows = results_mod._units(cache, settings.get("emoji") or emoji_mod.table())["rows"]
    report = web_report.build(
        settings,
        items,
        names,
        topics_mod.load(cache),
        name=settings.get("name") or "Your team",
        messages=sum(len(r["messages"]) for r in rows),
        pseudonymized=len(names.people),
        lines=load_json(cache / "lines.json", {}),
        open_questions={q.id for q in ins.open_questions},
        shipped=shipped_mod.load(cache),
    )
    if not out_dir.exists():  # a folder we make holds names and messages: owner-only
        out_dir.mkdir(parents=True)
        os.chmod(out_dir, 0o700)
    path = out_dir / "index.html"
    write_private(path, web_report.embed(html, report, view="explorer"))
    # The story is made to be played and shared: it gets neither the questions nor everything shipped.
    story_report = {k: v for k, v in report.items() if k not in ("questions", "shipped")}
    write_private(out_dir / "story.html", web_report.embed(html, story_report))
    return path
