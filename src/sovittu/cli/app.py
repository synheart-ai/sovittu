"""The `sovittu` command."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shlex
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from sovittu import __version__
from sovittu.analysis.results import not_labelled, unchecked_evidence
from sovittu.cli.leaks import leak_summary, show_leaks
from sovittu.cli.options import add_fetch_options, add_model_options, csv, home_dir, parse_day
from sovittu.cli.share import share_cmd
from sovittu.cli.text import Stages, day_words, duration, plural
from sovittu.fetch import github as github_api
from sovittu.fetch import linear as linear_api
from sovittu.fetch import notion as notion_api
from sovittu.fetch import slack as slack_api
from sovittu.files import load_json, write_private
from sovittu.inputs import emoji as emoji_mod
from sovittu.inputs.export import ExportError, SlackExport
from sovittu.pipeline import model as model_mod
from sovittu.pipeline.prepare import prepare, select_channels
from sovittu.privacy import leaks
from sovittu.privacy.pseudonyms import KeyFileError, NamesFileError, load_key


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sovittu", description="Trace your team's decisions, commitments, and what happened next."
    )
    p.add_argument("--version", action="version", version=f"sovittu {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("audit", help="read a Slack export (or a zip from fetch) and build the draft report")
    a.add_argument("export", help="the Slack export .zip, or the zip `sovittu fetch` wrote")
    a.add_argument(
        "--channels",
        type=csv,
        help="channels to read: names, `all`, or globs like 'eng-*' (default for a "
        "zip from fetch: everything it fetched; otherwise asks)",
    )
    a.add_argument("--exclude", type=csv, default=[], help="channels to skip even if listed")
    a.add_argument("--since", type=parse_day, help="start date (default: the fetched period, else Jan 1)")
    a.add_argument("--until", type=parse_day, help="end date (default: the fetched period, else today)")
    add_model_options(a)
    a.add_argument("--out", default="sovittu-report", help="where to write the report")
    a.add_argument("--dry-run", action="store_true", help="prepare what would be sent, show its size, and stop")
    a.add_argument("--preview", action="store_true", help="also print the first conversation as a model would see it")
    a.add_argument("--no-ocr", action="store_true", help="don't read the text in screenshots")

    f = sub.add_parser(
        "fetch",
        help="read Slack channels (private ones too), GitHub pull requests and issues, and "
        "Linear and Notion into one zip; with no source flag, pick with the arrow keys",
    )
    add_fetch_options(f)
    f.add_argument(
        "--list",
        action="store_true",
        help="list the channels, repositories, Linear teams and Notion pages the tokens can see, and stop",
    )
    f.add_argument("--out", default="sovittu-export.zip", help="the zip to write (default sovittu-export.zip)")

    rn = sub.add_parser(
        "run",
        help="fetch, audit and open review in one go: the same choices as fetch, then the "
        "estimate and a yes before anything is sent",
    )
    add_fetch_options(rn)
    add_model_options(rn)
    rn.add_argument("--zip", default="sovittu-export.zip", help="the zip fetch writes (default sovittu-export.zip)")
    rn.add_argument("--out", default="sovittu-report", help="where to write the report")
    rn.add_argument("--no-ocr", action="store_true", help="don't read the text in screenshots")
    rn.add_argument("--no-review", action="store_true", help="stop after audit; don't open review")
    rn.add_argument("--port", type=int, default=7337, help="review's local port")

    sp = sub.add_parser(
        "sample",
        help="try Sovittu on Larkspur, a made-up company: opens its report and review "
        "with results that ship with Sovittu, so no model or key is needed",
    )
    sp.add_argument(
        "--live",
        action="store_true",
        help="audit the sample with your own model instead (the estimate and a yes come first, as in audit)",
    )
    add_model_options(sp)
    sp.add_argument("--out", default="sovittu-sample", help="where to write the report (default sovittu-sample)")
    sp.add_argument("--no-review", action="store_true", help="write the report; don't open review")
    sp.add_argument("--port", type=int, default=7337, help="review's local port")

    lk = sub.add_parser("leaks", help="show what the leak check found (prints message text)")
    lk.add_argument("--words", action="store_true", help="also list capitalized words to look over for names")
    lk.add_argument("--accept", action="store_true", help="approve every current hit so extraction can run")

    r = sub.add_parser("review", help="confirm, merge or reject what audit found, on a local page")
    r.add_argument("--port", type=int, default=7337)
    r.add_argument("--no-open", action="store_true", help="don't open the browser")
    r.add_argument("--out", default="sovittu-report", help="where to write the report")

    sh = sub.add_parser("share", help="write share.json: numbers safe to post, and the shipped features you approve")
    sh.add_argument("--out", default="sovittu-share", help="where to write share.json")
    sh.add_argument(
        "--features",
        type=csv,
        metavar="IDS",
        help="features to include without asking: IDs, `approved` (your earlier choices, "
        "if the wording hasn't changed) or `none`",
    )

    ex = sub.add_parser(
        "export",
        help="write the decisions as files a coding agent reads cheaply "
        "(AGENTS.md, open.md, areas/, items/, items.jsonl)",
    )
    ex.add_argument("--out", default="sovittu-agent", help="where to write them (default sovittu-agent)")
    ex.add_argument("--names", action="store_true", help='keep people\'s names (default: "a teammate")')
    ex.add_argument("--confirmed-only", action="store_true", help="only what you confirmed in review")
    sub.add_parser("models", help="list supported model providers")

    c = sub.add_parser("clean", help="delete the working cache and the report, and the sample's")
    c.add_argument("--all", action="store_true", help="also delete the pseudonym key")
    c.add_argument("--out", default="sovittu-report", help=argparse.SUPPRESS)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "audit":
            return audit(args)
        if args.command == "sample":
            return sample_cmd(args)
        if args.command == "leaks":
            return show_leaks(args)
        if args.command == "fetch":
            return fetch(args)
        if args.command == "run":
            return run(args)
        if args.command == "review":
            return review(args)
        if args.command == "share":
            return share_cmd(args)
        if args.command == "export":
            return export_cmd(args)
        if args.command == "models":
            print(model_mod.MODELS_HELP)
            return 0
        if args.command == "clean":
            return clean(args)
    except (
        ExportError,
        NamesFileError,
        model_mod.ModelError,
        slack_api.SlackError,
        emoji_mod.EmojiFileError,
        KeyFileError,
        github_api.GitHubError,
        linear_api.LinearError,
        notion_api.NotionError,
    ) as e:
        print(f"sovittu: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 1


def audit(args) -> int:
    if args.preview and not args.dry_run:
        raise ExportError("--preview works with --dry-run only")
    with SlackExport(args.export) as export:
        fetched = export.fetched
        period = fetched_period(fetched)
        today = date.today()
        args.since = args.since or (period[0] if period else date(today.year, 1, 1))
        args.until = args.until or (period[1] if period else today)
        if args.channels:
            wanted = args.channels
        elif fetched is not None:  # chosen at fetch: read everything in it, archived channels too
            wanted = sorted(export.channels)
            print(
                f"  Reading everything fetched ({plural(len(export.channels), 'channel')}); "
                "choose fewer with --channels"
            )
        else:
            wanted = ask_channels(export, args.export)
        channels = select_channels(export, wanted, args.exclude)
        prepared = prepare(
            export,
            channels,
            args.since,
            args.until,
            home_dir(),
            read_images=not args.no_ocr,
            emoji_table=emoji_mod.table(home_dir(), args.done_emoji),
            name=getattr(args, "name", ""),
        )

    span = f"{day_words(args.since)} – {day_words(args.until)}"
    from sovittu.inputs.channels import display, is_external

    repos = sum(1 for c in channels if c.name.startswith("gh."))
    linear = sum(1 for c in channels if c.name.startswith("linear."))
    notion = sum(1 for c in channels if c.name.startswith("notion."))
    slack = len(channels) - sum(1 for c in channels if is_external(c.name))
    parts = [
        plural(slack, "channel") if slack else "",
        f"{repos:,} {'repository' if repos == 1 else 'repositories'}" if repos else "",
        f"{linear:,} Linear {'channel' if linear == 1 else 'channels'}" if linear else "",
        "Notion pages" if notion else "",
    ]
    print(f"\n  Reading {' and '.join(p for p in parts if p)}, {span}")
    for c in prepared.channels:
        tag = " (private)" if c.private else ""
        print(f"    {display(c.name)}{tag}: {plural(c.messages, 'message')} in {plural(c.units, 'conversation')}")
    print(
        f"  {prepared.people_here:,} people in these messages, pseudonymized "
        f"(names of all {prepared.people:,} people known are replaced wherever they appear)"
    )
    if prepared.org_accounts:
        shown = ", ".join(prepared.org_accounts[:5]) + (" …" if len(prepared.org_accounts) > 5 else "")
        print(
            f"    Named after the organization, so its name stays readable: {shown}. "
            "If one is a person, list their name in .sovittu/names.txt"
        )
    print(
        f"  {prepared.messages:,} messages · {prepared.units:,} conversations · "
        f"{prepared.chars / 1e6:,.1f}M characters of message text"
    )
    if prepared.images:
        if prepared.images_read or args.no_ocr:
            print(f"  Read the text in {prepared.images_read:,} of {plural(prepared.images, 'image')} on this machine")
        else:
            print(
                f"  {plural(prepared.images, 'image')} found, but no text reader here: install the Xcode command "
                "line tools (xcode-select --install) or Tesseract to read screenshots"
            )
    print(f"  Prepared: {prepared.units_path}")
    home = home_dir()
    stopped = leak_summary(prepared.leaks, leaks.blocking(prepared.leaks, load_key(home), home / "cache"))

    # Estimate, every step that asks the model (answers already in the cache aren't
    # asked again). Extraction and sorting are counted by the run's own planning code,
    # so their calls and the characters in them are exact; the rest is scaled (see
    # pipeline/estimate.py). Tokens come from characters at a measured ratio, shown as
    # the range other text could have.
    from sovittu.pipeline import estimate as est_mod

    parts, plan = est_mod.build(
        prepared.units_path,
        home / "cache",
        units=prepared.units,
        model_spec=args.model,
        extract_spec=args.extract_model,
        triage_spec=triage_spec(args),
        emoji_table=emoji_mod.table(home, args.done_emoji),
    )
    lo, hi = est_mod.estimate_range(parts)
    by = {}
    for p in parts:
        by[p.step] = by.get(p.step, 0) + p.calls
    ex_calls, tri_calls, ship_calls = by.get("extraction", 0), by.get("sorting", 0), by.get("what shipped", 0)
    asks = by.get("grouping", 0)
    lab_calls, ev_calls = by.get("labelling", 0), by.get("evidence", 0)
    rest = by.get("grouping, labelling and evidence", 0)
    print(
        f"  Model use: about {plural(lo.calls, 'call')} ("
        + (
            f"{rest:,} to group, label and check evidence"
            if rest
            else f"{asks:,} to group them, about {lab_calls:,} to label and {ev_calls:,} to check evidence"
        )
        + f", {ex_calls:,} to find decisions, {ship_calls:,} for what shipped"
        + (f", {tri_calls:,} to sort pull request descriptions" if tri_calls else "")
        + (f"; {plan.cached:,} conversations already answered" if plan.cached else "")
        + "), "
        + f"{_span(lo.input_tokens, hi.input_tokens)} tokens in"
        + (" (some read from the prompt cache, a tenth of the price)" if hi.cache_read_tokens else "")
        + f", ~{hi.output_tokens:,} out"
        + _usd(lo, hi, est_mod.models_in(parts))
    )
    if plan.unsorted:
        print(
            f"    Counted from the conversations themselves; the {plan.unsorted:,} pull request descriptions not yet "
            f"sorted are assumed to pass {plan.kept_share:.0%} on to the full read"
        )

    if args.dry_run:
        if args.preview:
            preview(prepared.units_path)
        print("\n  Dry run: nothing was sent to a model.")
        return 0
    if stopped:
        print("\n  Nothing was sent: the leak check found something. Run `sovittu leaks`.", file=sys.stderr)
        return 4
    if not confirm(args):
        print("\n  Nothing was sent. Run again with --yes to skip this question.")
        return 5
    args.sent = True
    return run_model_steps(args, prepared, [c.name for c in prepared.channels], home)


def confirm(args) -> bool:
    """Ask before sending, in a terminal; --yes, or no terminal (a script, a log), goes on.
    The question names every model that will read the text, each checked first: a
    missing key fails here, before the question, not after a yes."""
    if getattr(args, "yes", False) or not (sys.stdin.isatty() and sys.stdout.isatty()):
        return True
    names = []
    for spec in (args.extract_model or args.model, args.model, triage_spec(args)):
        if spec is None and names:
            continue
        provider, name = model_mod.parse_spec(spec)  # raises ModelError with how to set a key
        names.append(f"{provider}:{name}")
    names = list(dict.fromkeys(names))
    try:
        return input(f"\n  Send this to {' and '.join(names)}? [y/N] ").strip().casefold() in ("y", "yes")
    except EOFError:
        return False


def fetched_period(fetched: dict | None) -> tuple[date, date] | None:
    try:
        return date.fromisoformat(fetched["since"]), date.fromisoformat(fetched["until"])
    except (TypeError, KeyError, ValueError):
        return None


def _span(lo: int, hi: int) -> str:
    """ "~9.7–14.5M" for a range worth showing, "~1.2M" when the ends round alike."""

    def short(n: int) -> str:
        return f"{n / 1e6:,.1f}M" if n >= 995_000 else f"{round(n, -3) / 1e3:,.0f}k" if n >= 10_000 else f"{n:,}"

    a, b = short(lo), short(hi)
    return f"~{a}" if a == b else f"~{a}–{b}"


def _usd(lo, hi, names: list[str]) -> str:
    if lo.usd is None or hi.usd is None:
        return ""
    if not names:
        return ""
    if all(n.endswith("(local, free)") for n in names):
        return ", free (local model)"
    a, b = f"${lo.usd:,.2f}", f"${hi.usd:,.2f}"
    return f", about {a if a == b else f'{a}–{b}'} with {' and '.join(names)}"


def triage_spec(args) -> str | None:
    """The small model that sorts work records, or None: off with --no-triage, and by
    default only for Anthropic models (a local model costs nothing to read with)."""
    if args.no_triage:
        return None
    if args.triage_model:
        return args.triage_model
    try:
        provider, _ = model_mod.parse_spec(args.extract_model or args.model)
    except model_mod.ModelError:
        return None
    return "anthropic:claude-haiku-5-5" if provider == "anthropic" else None


def run_model_steps(args, prepared, channel_names: list[str], home: Path) -> int:
    from sovittu.analysis import results as results_mod
    from sovittu.outputs import report as report_mod
    from sovittu.pipeline import extract as extract_mod
    from sovittu.pipeline import group as group_mod

    cache = home / "cache"
    model = model_mod.load(args.model)
    ex_model = model_mod.load(args.extract_model) if args.extract_model else model
    tri_spec = triage_spec(args)
    tri_model = model_mod.load(tri_spec) if tri_spec else None
    print(
        f"\n  Model: {model.name}"
        + (f" (finding decisions: {ex_model.name})" if ex_model is not model else "")
        + (f"; sorting pull request descriptions: {tri_model.name}" if tri_model else "")
    )
    table = emoji_mod.table(home, args.done_emoji)
    clock = Stages([model, ex_model, tri_model])
    ex = extract_mod.extract(prepared.units_path, cache, ex_model, emoji_table=table, triage_model=tri_model)
    if ex.records:
        print(
            f"  Sorting pull request descriptions: {ex.passed_over:,} of {ex.records:,} hold nothing to read in "
            f"full ({plural(ex.triage_calls, 'call')}, {ex.records - ex.triaged:,} from cache)"
        )
    print(
        f"  Finding decisions and commitments: {plural(len(ex.candidates), 'candidate')} "
        f"({ex.sent:,} conversations sent in {plural(ex.calls, 'call')}, {ex.cached:,} from cache"
        + (f", {len(ex.failed):,} failed: run audit again to retry" if ex.failed else "")
        + ")"
        + clock.lap("finding decisions (with sorting)")
    )
    if ex.work:
        print(
            f"    {plural(ex.work, 'pull request or issue description')} left out: they say what the work does, "
            "not a decision"
        )
    if ex.bots:
        print(f"    {plural(ex.bots, 'conversation')} of Slack notices only (reminders, integrations, joins) not sent")
    from sovittu.pipeline import topics as topics_mod

    themes = topics_mod.themes(ex.candidates, model, cache)
    asked_path = cache / "asked.json"
    asked = load_json(asked_path, {})
    clusters, gs = group_mod.group(ex.candidates, model, gap_days=args.reopen_gap, asked=asked)
    write_private(asked_path, json.dumps(asked))
    decisions = [c for c in clusters if c.type == "decision"]
    commitments = [c for c in clusters if c.type == "commitment"]
    questions = [c for c in clusters if c.type == "question"]
    print(
        f"  Grouping restatements: {plural(len(decisions), 'decision')}, {plural(len(commitments), 'commitment')}, "
        f"{plural(len(questions), 'open question')}, in {plural(len(set(themes.values())), 'topic')}"
        + (f" ({gs.asks:,} borderline pairs checked by the model)" if gs.asks else "")
    )
    if gs.linked:
        print(
            f"    {plural(gs.linked, 'revisit')} joined to the earlier decision they're about"
            + (f" ({gs.link_asks:,} asked this run)" if gs.link_asks else "")
        )
    if gs.unchecked or gs.links_unchecked:
        print(
            f"    Not checked this run, so kept apart: {plural(gs.unchecked, 'borderline pair')} (at most "
            f"{group_mod.MAX_ASKS:,} a run) and {plural(gs.links_unchecked, 'revisit')} (at most "
            f"{group_mod.MAX_LINKS:,}); run audit again to check them"
        )
    set_aside = results_mod.save_results(
        cache,
        candidates=ex.candidates,
        clusters=clusters,
        settings={
            "since": args.since.isoformat(),
            "until": args.until.isoformat(),
            "channels": channel_names,
            "reopen_gap": args.reopen_gap,
            "evidence_horizon": args.evidence_horizon,
            "model": model.name,
            "emoji": table,
            "name": args.name,
            **({"sample": True} if getattr(args, "sample", False) else {}),
        },
    )
    if set_aside:
        print(
            f"    {plural(set_aside, 'earlier review choice')} set aside, not counted: what they were about "
            "isn't found this time, or is now part of another item (they come back if a later run finds it again)"
        )
    clock.lap("topics and grouping")
    from sovittu.pipeline import shipped as shipped_mod

    try:
        sh = shipped_mod.find(prepared.units_path, cache, model)
    except model_mod.ModelError as e:  # decisions are saved: the report still gets built
        (cache / "shipped.json").unlink(missing_ok=True)
        print(f"  What shipped: skipped ({e}); run audit again to retry{clock.lap('what shipped')}", file=sys.stderr)
    else:
        took = clock.lap("what shipped")
        if sh.prs or sh.projects:
            print(
                f"  What shipped: {plural(len(sh.prs), 'merged pull request')}"
                + (f" and {plural(len(sh.projects), 'completed Linear project')}" if sh.projects else "")
                + " grouped into "
                f"{plural(len(sh.features), 'feature')} ({sh.calls:,} calls, {sh.cached:,} from cache"
                + (f", {sh.failed:,} failed: run audit again to retry" if sh.failed else "")
                + ")"
                + took
            )
    try:
        ls = results_mod.check_labels(cache, model, progress=sys.stderr)
    except model_mod.ModelError as e:
        print(
            f"  Labelling decisions: stopped ({e}); run audit again to finish{clock.lap('labelling')}", file=sys.stderr
        )
    else:
        took = clock.lap("labelling")
        print(
            f"  Labelling decisions and commitments (area, kind, where proof would show): "
            f"{plural(ls.asked + ls.cached, 'item')} ({ls.calls:,} calls, {ls.cached:,} from cache"
            + (f", {ls.failed:,} not answered: run audit again to label them" if ls.failed else "")
            + ")"
            + took
        )
    try:
        vs = results_mod.check_evidence(cache, model, progress=sys.stderr)
    except model_mod.ModelError as e:  # what was judged is saved: the report counts only that
        print(
            f"  Checking execution evidence: stopped ({e}); run audit again to finish{clock.lap('checking evidence')}",
            file=sys.stderr,
        )
    else:
        took = clock.lap("checking evidence")
        print(
            f"  Checking execution evidence: {plural(vs.asked + vs.cached, 'candidate')} judged "
            f"({vs.calls:,} calls, {vs.cached:,} from cache"
            + (f", {vs.failed:,} not answered: run audit again to check them" if vs.failed else "")
            + ")"
            + took
        )
    unchecked = unchecked_evidence(cache)
    if unchecked:
        print(
            f"  Warning: {plural(unchecked, 'possible sign')} of follow-through not checked yet; the evidence "
            "numbers count them as none. Run audit again to check them.",
            file=sys.stderr,
        )
    if unlabelled := not_labelled(cache):
        print(
            f"  Warning: {plural(unlabelled, 'item')} not labelled yet, left out of every share. "
            "Run audit again to label them.",
            file=sys.stderr,
        )
    reopened = sum(1 for c in decisions if c.reopenings)
    out = report_mod.build(cache, Path(args.out))
    from sovittu.outputs import agent as agent_export

    try:
        refreshed = agent_export.refresh(cache)
    except Exception as e:  # the report is built; say so, don't fail the run
        print(f"  Warning: the agent export couldn't be refreshed ({e}); run `sovittu export` again", file=sys.stderr)
    else:
        if refreshed:
            print(f"  Agent export refreshed: {refreshed}")
    clock.lap("report and agent export")
    used = {id(m): m for m in (model, ex_model, tri_model) if m is not None}.values()
    u = model_mod.Usage(
        **{f: sum(getattr(m.usage, f) for m in used) for f in ("calls", "input_tokens", "output_tokens")}
    )
    print(
        f"\n  {len(decisions):,} decisions · {reopened:,} reopened · {len(commitments):,} commitments · "
        f"{len(questions):,} questions (not reviewed yet)"
    )
    cached = sum(m.usage.cache_read_tokens for m in used)
    usd = [c for c in (model_mod.cost(m.name, m.usage) for m in used) if c is not None]
    print(
        f"  Model use this run: {u.calls:,} calls, {u.input_tokens:,} tokens in"
        + (f" ({cached:,} read from the prompt cache)" if cached else "")
        + f", {u.output_tokens:,} out"
        + (f", about ${sum(usd):,.2f} at list price" if usd and len(usd) == len(list(used)) else "")
    )
    print(f"  Time: {duration(clock.total())} ({', '.join(f'{n} {duration(s)}' for n, s in clock.laps)})")
    record_run(cache, clock, used)
    print(f"  Report: {out}  (the explorer; the story is story.html beside it)")
    print("  Next:   sovittu review   (confirm what the model found)")
    print("          sovittu share    (choose what can be posted publicly)")
    return 0


def fetch(args) -> int:
    from sovittu.cli import fetch as fetch_cmd

    return fetch_cmd.run(args, home_dir())


def run(args) -> int:
    """fetch → audit (estimate, then a yes) → review, with the choices made once."""
    f = argparse.Namespace(
        **{
            k: getattr(args, k)
            for k in ("channels", "repos", "linear", "notion", "exclude", "since", "until", "images", "full")
        },
        out=args.zip,
        list=False,
    )
    zp = Path(args.zip)
    before = (zp.stat().st_mtime_ns, zp.stat().st_ino) if zp.exists() else None
    got = fetch(f)
    if got not in (0, 1):  # 1: some of it couldn't be read; the rest is still worth auditing
        return got
    # Fetch also returns 0 or 1 when it wrote nothing (no terminal for its picker, or the
    # picker cancelled): never audit an older zip as if it were this run's.
    if not zp.exists() or (zp.stat().st_mtime_ns, zp.stat().st_ino) == before:
        print("  Nothing new was fetched, so nothing is audited.", file=sys.stderr)
        return 1
    a = argparse.Namespace(
        **{
            k: getattr(args, k)
            for k in (
                "model",
                "extract_model",
                "triage_model",
                "no_triage",
                "reopen_gap",
                "evidence_horizon",
                "name",
                "done_emoji",
                "yes",
                "out",
                "no_ocr",
            )
        },
        export=args.zip,
        channels=None,
        exclude=[],
        since=None,
        until=None,
        dry_run=False,
        preview=False,
    )
    done = audit(a)
    if done != 0 or args.no_review or not getattr(a, "sent", False):
        return done
    return review(argparse.Namespace(port=args.port, no_open=False, out=args.out))


def sample_cmd(args) -> int:
    """Larkspur, in a home of its own (.sovittu/sample), so it never mixes with your
    own audit: the shipped results, or with --live a real audit of its export."""
    from sovittu import sample as sample_mod
    from sovittu.pipeline.prepare import private_dir

    home = private_dir(home_dir() / "sample")
    out = Path(args.out)
    print(f"  {sample_mod.NAME} is a made-up company: a year of five Slack channels, January to November 2026.")
    if args.live:
        if (home / "cache").exists():  # a live run asks the model for everything, shipped answers or not
            shutil.rmtree(home / "cache")
        a = argparse.Namespace(
            **{
                k: getattr(args, k)
                for k in (
                    "model",
                    "extract_model",
                    "triage_model",
                    "no_triage",
                    "reopen_gap",
                    "evidence_horizon",
                    "done_emoji",
                    "yes",
                    "out",
                )
            },
            export=str(sample_mod.write_export(home / "larkspur.zip")),
            channels=["all"],
            exclude=[],
            since=date.fromisoformat(sample_mod.SINCE),
            until=date.fromisoformat(sample_mod.UNTIL),
            name=sample_mod.NAME,
            sample=True,
            dry_run=False,
            preview=False,
            no_ocr=True,
        )
        with _home(home):
            done = audit(a)
        if done != 0 or args.no_review or not getattr(a, "sent", False):
            return done
    else:
        from sovittu.outputs import report as report_mod

        sample_mod.install(home / "cache")
        path = report_mod.build(home / "cache", out)
        print("  Opening what an audit with Claude Opus found in it: no model is asked, nothing is sent.")
        print(f"  Report: {path}  (the explorer; the story is story.html beside it)")
        if args.no_review:
            return 0
    print("  Your own workspace next: sovittu run, or sovittu audit with a Slack export")
    with _home(home):
        return review(argparse.Namespace(port=args.port, no_open=False, out=args.out))


@contextlib.contextmanager
def _home(home: Path):
    """Run a command with `home` as Sovittu's home (every step finds it through SOVITTU_HOME)."""
    before = os.environ.get("SOVITTU_HOME")
    os.environ["SOVITTU_HOME"] = str(home)
    try:
        yield
    finally:
        if before is None:
            del os.environ["SOVITTU_HOME"]
        else:
            os.environ["SOVITTU_HOME"] = before


def review(args) -> int:
    from sovittu import review as review_mod

    try:
        review_mod.serve(home_dir() / "cache", Path(args.out), port=args.port, open_browser=not args.no_open)
    except (FileNotFoundError, review_mod.ReviewError) as e:
        raise ExportError(str(e)) from e
    return 0


def export_cmd(args) -> int:
    from sovittu.outputs import agent as agent_export

    cache = home_dir() / "cache"
    if not (cache / "results.json").exists():
        raise ExportError("nothing found yet: run `sovittu audit` first")
    out = Path(args.out)
    try:
        got = agent_export.export(cache, out, names=args.names, confirmed_only=args.confirmed_only)
    except agent_export.ExportDirError as e:
        raise ExportError(str(e)) from e
    agent_export.remember(cache, out, names=args.names, confirmed_only=args.confirmed_only)
    print(
        f"  Wrote {plural(got['items'], 'item')} to {out}/ (AGENTS.md, open.md, areas/, items/, items.jsonl)"
        + (f"; {got['unreviewed']:,} not reviewed yet, marked so" if got["unreviewed"] else "")
    )
    print("  Point your agent at AGENTS.md" + ("" if args.names else '; people are "a teammate" (--names keeps names)'))
    return 0


def ask_channels(export: SlackExport, source: str = "") -> list[str]:
    names = sorted(n for n, c in export.channels.items() if not c.archived)
    from sovittu.cli import picker

    if picker.available():
        from sovittu.inputs.channels import display, source_group

        choices = [
            picker.Choice(n, display(n), source_group(n), "private" if export.channels[n].private else "")
            for n in names
        ]
        got = picker.run(picker.Picker(choices, "What should Sovittu read?", Path(source).name if source else ""))
        if got is None:
            raise ExportError("nothing chosen")
        print(f"  Same as: --channels {shlex.quote(','.join(c.key for c in got))}")
        return [c.key for c in got]
    if not sys.stdin.isatty():
        raise ExportError("pass --channels (channels found: " + ", ".join(names) + ")")
    print("Channels in this export:")
    for n in names:
        tag = " (private)" if export.channels[n].private else ""
        print(f"  #{n}{tag}")
    return csv(input("Channels to read (comma-separated): "))


def preview(path: Path, n: int = 1) -> None:
    with path.open(encoding="utf-8") as f:
        for _, line in zip(range(n), f, strict=False):
            row = json.loads(line)
            print(f"\n  First conversation, as a model would see it (#{row['channel']}, {row['start'][:10]}):")
            for m in row["messages"][:8]:
                text = m["text"].replace("\n", " ")
                print(f"    {m['who']}: {text[:140]}{'…' if len(text) > 140 else ''}")


def clean(args) -> int:
    home = home_dir()
    targets = [home / "cache", Path(args.out), home / "sample", Path("sovittu-sample")]
    for t in targets:
        if t.exists():
            shutil.rmtree(t)
            print(f"  deleted {t}")
    key = home / "key"
    if args.all and key.exists():
        key.unlink()
        print(f"  deleted {key}")
    return 0


def record_run(cache: Path, clock: Stages, models) -> None:
    """What this audit took, step by step and model by model, in cache/run.json: each
    step's calls and tokens (cached reads apart), and the conversations it read, so the
    next dry run can scale from it. Two models with one name are added together."""
    per_model: dict[str, model_mod.Usage] = {}
    for m in models:
        u = per_model.setdefault(m.name, model_mod.Usage())
        for f in ("calls", "input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"):
            setattr(u, f, getattr(u, f) + getattr(m.usage, f, 0))
    out = {}
    try:  # what the later runs' estimates scale by
        with open(cache / "units.jsonl", "rb") as f:
            units = sum(1 for _ in f)
    except OSError:
        units = 0
    for name, u in per_model.items():
        usd = model_mod.cost(name, u)
        out[name] = {**u.__dict__, **({"usd_estimate": round(usd, 4)} if usd is not None else {})}
    write_private(
        cache / "run.json",
        json.dumps(
            {
                "finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "seconds": clock.total(),
                "units": units,
                "steps": [
                    {"step": n, "seconds": s, **(clock.usage[k] if k < len(clock.usage) else {})}
                    for k, (n, s) in enumerate(clock.laps)
                ],
                "models": out,
            },
            indent=1,
        ),
    )


if __name__ == "__main__":
    sys.exit(main())
