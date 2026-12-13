"""`sovittu share`: write share.json, with the shipped features you approve."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sovittu.analysis.results import unchecked_evidence
from sovittu.cli.options import home_dir
from sovittu.cli.text import plural
from sovittu.inputs.export import ExportError


def share_cmd(args) -> int:
    from sovittu.cli import picker
    from sovittu.files import write_private
    from sovittu.outputs import share as story
    from sovittu.pipeline import shipped as shipped_mod

    home = home_dir()
    cache = home / "cache"
    if not (cache / "results.json").exists():
        raise ExportError("nothing found yet: run `sovittu audit` first")
    if unchecked := unchecked_evidence(cache):
        print(
            f"  Note: {plural(unchecked, 'possible sign')} of follow-through not checked yet, counted as none in "
            "the evidence numbers. Run `sovittu audit` again before sharing them.",
            file=sys.stderr,
        )
    s = shipped_mod.load(cache)
    r = story.redactor(cache, home)
    approvals_path = cache / "share-approvals.json"
    approvals = json.loads(approvals_path.read_text()) if approvals_path.exists() else {}
    past: dict = approvals.get("features", {})
    feats = list(reversed(s.features))
    text = {f.id: story.approval_text(f, r) for f in feats}

    def was_approved(f) -> bool | None:
        """Your earlier answer, if it was about this exact wording."""
        a = past.get(f.id)
        return bool(a.get("ok")) if isinstance(a, dict) and a.get("text") == text[f.id] else None

    def line(f) -> str:
        summary = r.clean(f.summary)
        return f"{r.clean(f.title)}" + (f" — {summary}" if summary else "")

    shareable = [f for f in feats if r.clean(f.title)]
    TOPIC = story.TOPIC
    topic_list = [(t, n) for t, n in story.topic_choices(cache) if r.clean(t)]
    known = {f.id for f in feats} | {TOPIC + t for t, _ in topic_list}

    def topic_ok(t: str) -> bool | None:
        a = past.get(TOPIC + t)
        return bool(a.get("ok")) if isinstance(a, dict) and a.get("text") == r.clean(t) else None

    if args.features is not None:
        want = set(args.features)
        chosen = set()
        if "approved" in want:
            chosen |= {f.id for f in shareable if was_approved(f)}
            chosen |= {TOPIC + t for t, _ in topic_list if topic_ok(t)}
        ids = want - {"approved", "none"}
        if "none" in want and (ids or "approved" in want):
            raise ExportError("--features none can't be combined with anything else")
        unknown = ids - known
        if unknown:
            raise ExportError(f"no shipped feature or topic with ID {', '.join(sorted(unknown))}")
        empty = {x for x in ids if not x.startswith(TOPIC)} - {f.id for f in shareable}
        if empty:
            raise ExportError(
                f"nothing of {', '.join(sorted(empty))} is left to share once names and links are taken out"
            )
        chosen |= ids
        for f in feats:
            if f.id in ids:
                print(f"  Sharing: {line(f)}")
                past[f.id] = {"ok": True, "text": text[f.id]}
        for t, _ in topic_list:
            if TOPIC + t in ids:
                print(f"  Sharing the topic name: {r.clean(t)}")
                past[TOPIC + t] = {"ok": True, "text": r.clean(t)}
    elif not shareable and not topic_list:
        chosen = set()
    elif picker.available():
        kinds = {
            "feature": "Features",
            "improvement": "Improvements",
            "fix": "Fixes",
            "infrastructure": "Infrastructure",
        }
        choices = []
        for f in shareable:
            before = was_approved(f)
            note = f"{story._month(f.shipped_ts)} · {r.clean(f.summary)}"
            if before is None and not f.public:
                note += " · model says keep internal"
            choices.append(
                picker.Choice(
                    f.id, r.clean(f.title), kinds[f.kind], note, selected=before if before is not None else f.public
                )
            )
        for t, n in topic_list:
            before = topic_ok(t)
            choices.append(
                picker.Choice(TOPIC + t, r.clean(t), "Topic names", f"{n:,} decisions", selected=bool(before))
            )
        groups = [g for g in [*kinds.values(), "Topic names"] if any(c.group == g for c in choices)]
        got = picker.run(
            picker.Picker(
                choices,
                "What can be posted publicly?",
                "Features: title, summary and month. Topics: the name only. Never names, repositories or links",
                groups=groups,
            )
        )
        if got is None:
            print("  Nothing written.")
            return 1
        chosen = {c.key for c in got}
        for f in shareable:
            past[f.id] = {"ok": f.id in chosen, "text": text[f.id]}
        for t, _ in topic_list:
            past[TOPIC + t] = {"ok": TOPIC + t in chosen, "text": r.clean(t)}
    else:
        print(
            "  Shipped features, as they would be shared. Choose with --features ID,ID; "
            "`approved` repeats your earlier choices, `none` shares none:"
        )
        marks = {True: "approved", False: "declined", None: "not asked"}
        for f in shareable:
            print(
                f"    {f.id}  {story._month(f.shipped_ts)}  [{marks[was_approved(f)]}]  {line(f)}"
                + ("  (model says keep internal)" if not f.public else "")
            )
        for t, n in topic_list:
            print(f"    {TOPIC + t}  [{marks[topic_ok(t)]}]  topic name, {n:,} decisions")
        return 0
    approvals["features"] = past
    write_private(approvals_path, json.dumps(approvals))
    try:
        data = story.share(cache, sorted(chosen), home)
    except ValueError as e:
        raise ExportError(
            f"{e}; nothing written. Leave that feature out, or add the name to {home / 'names.txt'}"
        ) from e
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "share.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    d, sh = data["decisions"], data["shipped"]
    print("  " + picker.done("share.json", str(path)))
    if d:
        a = d["acted_on"]
        print(
            f"  Decisions: {d['total']:,} confirmed, "
            + (
                f"{round(100 * a['share'])}% of the {a['checkable']:,} that could be checked carried out"
                if a.get("share") is not None
                else "none whose proof could be checked"
            )
        )
    elif data["not_reviewed"]:
        print(f"  Decisions: none confirmed yet ({data['not_reviewed']:,} to review with `sovittu review`)")
    if data["questions"]:
        print(f"  Open questions: {data['questions']['open']:,} (as numbers only)")
    if sh:
        print(
            f"  Shipped: {sh['prs_merged']:,} pull requests merged, {len(sh['highlights']):,} "
            f"of {sh['features']:,} features shared"
        )
    if s.failed:
        print(
            f"  Note: {plural(s.failed, 'model call')} failed when grouping what shipped, so some features "
            "are missing. Run audit again to retry."
        )
    print("  It holds numbers and the features you chose: no names, quotes, channels, repositories or links.")
    return 0
