"""`sovittu fetch`: Slack channels, GitHub repositories, Linear teams and Notion pages into one zip.

With --channels, --repos, --linear and/or --notion it fetches those. With none,
on a terminal, it lists what each token can see and lets you pick with the arrow
keys (your last choice is remembered); elsewhere it prints the lists. Only the
sources you have a token for are offered: SLACK_TOKEN for Slack, GITHUB_TOKEN or
a signed-in GitHub CLI for GitHub, LINEAR_API_KEY for Linear, NOTION_TOKEN for Notion.
"""

from __future__ import annotations

import contextlib
import json
import os
import queue
import shlex
import sys
import threading
from datetime import date, datetime, timezone
from pathlib import Path

from sovittu.cli import picker
from sovittu.fetch import github as github_api
from sovittu.fetch import incremental
from sovittu.fetch import linear as linear_api
from sovittu.fetch import notion as notion_api
from sovittu.fetch import slack as slack_api
from sovittu.fetch.writer import ExportWriter
from sovittu.inputs.channels import GITHUB_GROUP, LINEAR_GROUP, NOTION_GROUP, SLACK_GROUP, Exclude
from sovittu.inputs.export import ExportError

SLACK, GITHUB, LINEAR, NOTION = SLACK_GROUP, GITHUB_GROUP, LINEAR_GROUP, NOTION_GROUP


def run(args, home: Path) -> int:
    if args.until < args.since:
        raise ExportError(f"--until {args.until} is before --since {args.since}")
    choosing = not (args.channels or args.repos or args.linear or args.notion)
    slack = gh = ln = nt = None
    gh_where = ""
    if args.channels or choosing:
        token = os.environ.get("SLACK_TOKEN", "")
        if token.strip() or args.channels:
            slack = slack_api.Client(token)
    if args.repos or choosing:
        token, gh_where = github_api.find_token()
        if token or args.repos:
            gh = github_api.Client(token)
    if args.linear or choosing:
        token = os.environ.get("LINEAR_API_KEY", "")
        if token.strip() or args.linear:
            ln = linear_api.Client(token)
    if args.notion or choosing:
        token = os.environ.get("NOTION_TOKEN", "")
        if token.strip() or args.notion:
            nt = notion_api.Client(token)
    if slack is None and gh is None and ln is None and nt is None:
        raise ExportError(
            "no token found: set SLACK_TOKEN for Slack, GITHUB_TOKEN (or sign in with `gh auth login`) "
            "for GitHub, LINEAR_API_KEY for Linear and NOTION_TOKEN for Notion; see the README's usage guide"
        )

    chans = repos = teams = pages = None
    if choosing or args.list:
        if slack is not None:
            chans = slack_api.list_channels(slack)
            print(picker.done("Slack", _slack_who(slack)))
        if gh is not None:
            repos = github_api.list_repos(gh)
            print(picker.done("GitHub", f"token from {gh_where or 'GITHUB_TOKEN'} for @{github_api.whoami(gh)}"))
        if ln is not None:
            teams = linear_api.list_teams(ln)
            print(picker.done("Linear", f"key for {linear_api.whoami(ln)}"))
        if nt is not None:
            pages = notion_api.list_pages(nt)
            print(picker.done("Notion", f"integration {notion_api.whoami(nt)}"))
        if args.list or not picker.available():
            _print_lists(chans, repos, teams, pages)
            if not args.list:
                print(
                    "  Pass --channels, --repos, --linear and/or --notion, or run fetch in a terminal to pick with "
                    "the arrow keys."
                )
            return 0
        got = _pick(chans or [], repos or [], teams or [], pages or [], args, home)
        if got is None:
            print("  Nothing fetched.")
            return 1
        args.channels, args.repos, args.linear, args.notion = got
        if args.channels and not args.images and sys.stdin.isatty():
            images = picker.confirm("Also download screenshots, so their text can be read on this machine?")
            if images is None:
                print("  Nothing fetched.")
                return 1
            args.images = images

    out = Path(args.out)
    prev = incremental.previous(out, args)
    since = prev.cut if prev else args.since  # Slack, GitHub and Linear; Notion is read in full
    what = [
        x
        for x in (
            _named(args.channels, "#", "channel"),
            _named(args.repos, "", "repository", "GitHub"),
            _named(args.linear, "", "team", "Linear"),
            _named(args.notion, "", "page", "Notion"),
        )
        if x
    ]
    print(f"\n  Fetching {' and '.join(what)}, {_day(args.since)} – {_day(args.until)}")
    if prev:
        print(
            f"  Reading only {_day(prev.cut)} on again; earlier days come from {out.name} "
            f"(fetched to {_day(prev.until)}). --full reads everything again."
        )
    if slack is not None and slack.kind == "xoxb" and args.channels:
        print(
            "  Note: this is a bot token; it reads only channels the bot was invited to. "
            "For the channels you're in, use the User OAuth Token (xoxp-…).",
            file=sys.stderr,
        )
    cancel = threading.Event()
    printing = threading.Lock()

    def progress(line: str) -> None:
        if cancel.is_set():  # another source failed for good: stop at the next step
            raise _Cancelled
        with printing:
            print("    " + line, flush=True)

    failed: list[str] = []
    errors: list[Exception] = []
    asked = sum(1 for a in (args.channels, args.repos, args.linear, args.notion) if a)
    exclude = Exclude(args.exclude)
    # The other sources link people to Slack's members, so that list comes first; then
    # every source is fetched at the same time, each within its own service's rate limits.
    users = None
    if args.channels and asked > 1:
        with contextlib.suppress(slack_api.SlackError):  # Slack's own fetch fails the same way and says so
            users = slack_api.list_users(slack)
    with ExportWriter(out) as w:
        jobs = []  # (name, fetch, errors that stop everything, errors that skip only this source)
        if args.channels:
            jobs.append(
                (
                    "Slack",
                    lambda: slack_api.fetch_into(
                        slack,
                        w,
                        args.channels,
                        since,
                        args.until,
                        progress,
                        images=args.images,
                        exclude=exclude,
                        users=users,
                    ),
                    (),
                    (slack_api.SlackError,),
                )
            )
        if args.repos:
            jobs.append(
                (
                    "GitHub",
                    lambda: github_api.fetch_into(
                        gh, w, args.repos, since, args.until, progress, slack_users=users, repos=repos, exclude=exclude
                    ),
                    (github_api.RateLimited,),
                    (github_api.GitHubError,),
                )
            )
        if args.linear:
            jobs.append(
                (
                    "Linear",
                    lambda: linear_api.fetch_into(
                        ln, w, args.linear, since, args.until, progress, slack_users=users, teams=teams, exclude=exclude
                    ),
                    (linear_api.RateLimited,),
                    (linear_api.LinearError,),
                )
            )
        if args.notion:
            jobs.append(
                (
                    "Notion",
                    lambda: notion_api.fetch_into(
                        nt,
                        w,
                        args.notion,
                        args.since,
                        args.until,
                        progress,
                        slack_users=users,
                        pages=pages,
                        exclude=exclude,
                    ),
                    (notion_api.RateLimited,),
                    (notion_api.NotionError,),
                )
            )
        try:
            got = _run_all(jobs, cancel)
        except BaseException:
            for c in (slack, gh, ln):  # sources still being read stop at their next request or wait
                if c is not None:
                    c.stop.set()
            raise
        for name, *_ in jobs:  # in a fixed order, whichever finished first
            r = got[name]
            if isinstance(r, Exception):
                errors.append(r)
                if asked == 1:
                    raise r
                failed.append(f"{name}: {r}")
        res = {name: r for name, r in got.items() if not isinstance(r, Exception)}
        sg, gr, lr, nr = (res.get(n) for n in ("Slack", "GitHub", "Linear", "Notion"))
        got_any = [r for r in (sg, gr, lr, nr) if r]
        if not got_any and errors:
            for f in failed:  # every source's error, not only the last
                print(f"  {f}", file=sys.stderr)
            raise errors[-1]
        handles: dict[str, list[str]] = {}
        for r in (gr, lr, nr):
            for uid, names in (r.handles if r else {}).items():
                handles.setdefault(uid, []).extend(names)
        public = [c for r in got_any for c in r.public]
        private = [c for r in got_any for c in r.private_meta]
        users_ = [u for r in got_any for u in r.users]
        if prev:  # what the last zip already had: older days, images, and the people and places in them
            handles = incremental.merge_handles(incremental.read_json(prev, "sovittu-handles.json", {}), handles)
            public = incremental.merge_by_id(incremental.read_json(prev, "channels.json", []), public)
            private = incremental.merge_by_id(incremental.read_json(prev, "groups.json", []), private)
            users_ = incremental.merge_by_id(incremental.read_json(prev, "users.json", []), users_)
        if handles:
            w.file("sovittu-handles.json", json.dumps(handles, ensure_ascii=False, sort_keys=True).encode())
        if prev:
            carried = incremental.carry(prev, w, {notion_api.CHANNEL})
            print(f"  Kept {carried:,} earlier day{'s' if carried != 1 else ''} from {out.name}")
        w.finish(
            public=public,
            private=private,
            users=users_,
            about={
                "since": args.since.isoformat(),
                "until": args.until.isoformat(),
                "selection": incremental.selection(args),
                # Something was skipped: the next fetch reads everything, so no gap stays.
                **({"partial": True} if failed or any(_skipped(r) for r in got_any) else {}),
            },
        )
    for f in failed:
        print(f"  {f}", file=sys.stderr)
    if exclude.unused():
        print(f"  --exclude matched nothing: {', '.join(exclude.unused())}", file=sys.stderr)
    if sg:
        _slack_summary(sg.result, args.images)
    if gr:
        _github_summary(gr)
    if lr:
        _linear_summary(lr)
    if nr:
        _notion_summary(nr)
    _remember(home, args.channels or [], args.repos or [], args.linear or [], args.notion or [])
    print(f"  Wrote {out} (raw text with names: delete it when you're done)")
    print(f"  Next:  sovittu audit {shlex.quote(str(out))} --dry-run   (reads everything fetched)")
    if choosing:
        flags = "".join(
            f" --{opt} {shlex.quote(','.join(v))}"
            for opt, v in (
                ("channels", args.channels),
                ("repos", args.repos),
                ("linear", args.linear),
                ("notion", args.notion),
                ("exclude", args.exclude),
            )
            if v
        )
        print(f"  Same choice without the picker: sovittu fetch{flags}" + (" --images" if args.images else ""))
    # Part of a source left out (a team, the projects, some pages) is a partial fetch too.
    partial = bool(failed or (lr and lr.skipped) or (nr and nr.skipped))
    return 1 if partial else 0


class _Cancelled(BaseException):
    """Raised in a source's thread once another source has failed for good. A BaseException,
    so no source's own error handling can mistake it for a failure of its own."""


def _skipped(r) -> bool:
    """Whether a source's result left out something that was asked for."""
    return bool(getattr(r, "skipped", None) or getattr(getattr(r, "result", None), "skipped", None))


def _run_all(jobs: list[tuple], cancel: threading.Event) -> dict:
    """Run every source's fetch at the same time: name → its result, or the error that
    skips only that source. An error that stops everything (a rate limit that would leave a
    partial fetch, a bug, Ctrl-C) is raised at once; the other sources stop at their next
    step, and their threads don't keep the process alive."""
    done: queue.Queue = queue.Queue()

    def one(name, fetch, stop, kinds):
        try:
            done.put((name, "ok", fetch()))
        except stop as e:
            done.put((name, "stop", e))
        except kinds as e:
            done.put((name, "ok", e))
        except BaseException as e:  # handed to the main thread, which re-raises it
            done.put((name, "stop", e))

    for name, fetch, stop, kinds in jobs:
        threading.Thread(target=one, args=(name, fetch, stop, kinds), name=f"fetch-{name}", daemon=True).start()
    got: dict = {}
    try:
        while len(got) < len(jobs):
            try:
                name, kind, value = done.get(timeout=0.5)  # a timeout keeps Ctrl-C working on Windows
            except queue.Empty:
                continue
            if kind == "stop":
                raise value
            got[name] = value
    finally:
        cancel.set()
    return got


def _slack_who(client) -> str:
    who = client.call("auth.test")
    kind = "user token" if client.kind == "xoxp" else "bot token" if client.kind == "xoxb" else client.kind + " token"
    return f"{kind} for @{who.get('user', '?')} in {who.get('team', '?')}" + (
        " (bot tokens read only channels the bot was invited to)" if client.kind == "xoxb" else ""
    )


def _channel_choice(c: dict) -> picker.Choice:
    bits = [
        b
        for b, on in (
            ("private", c.get("is_private")),
            ("archived", c.get("is_archived")),
            ("shared", c.get("is_ext_shared") or c.get("is_shared")),
        )
        if on
    ]
    if isinstance(c.get("num_members"), int):
        bits.append(f"{c['num_members']} members")
    blocked = "join it in Slack first" if c.get("is_member") is False else ""
    return picker.Choice(c["name"], "#" + c["name"], SLACK, " · ".join(bits), blocked)


def _repo_choice(r: dict) -> picker.Choice:
    bits = [
        b for b, on in (("private", r.get("private")), ("archived", r.get("archived")), ("fork", r.get("fork"))) if on
    ]
    pushed = r.get("pushed_at")
    if isinstance(pushed, str) and pushed[:10]:
        with contextlib.suppress(ValueError):
            bits.append("pushed " + _day(date.fromisoformat(pushed[:10]), year=False))
    if r.get("has_issues") is False:
        bits.append("issues off")
    return picker.Choice(r["full_name"], r["full_name"], GITHUB, " · ".join(bits))


def _team_choice(t: dict) -> picker.Choice:
    bits = [b for b, on in (("private", t.get("private")), ("archived", t.get("archivedAt"))) if on]
    return picker.Choice(t["key"], f"{t['key']} {t.get('name') or ''}".strip(), LINEAR, " · ".join(bits))


def _page_choices(pages: list[dict]) -> list[picker.Choice]:
    """`all`, then each top-level page (and each page something sits under) by title:
    a parent's name picks everything below it. A title with a comma can't be given
    to --notion, so it is left out (`all` still reaches it)."""
    parents = {
        p["parent"][p["parent"]["type"]]
        for p in pages
        if isinstance(p.get("parent"), dict) and p["parent"].get("type") in ("page_id",)
    }
    tops = [
        p
        for p in pages
        if (isinstance(p.get("parent"), dict) and p["parent"].get("type") == "workspace") or p.get("id") in parents
    ]
    seen, out = set(), [picker.Choice("all", "all pages shared with the integration", NOTION, f"{len(pages):,} pages")]
    for p in tops:
        title = notion_api.title_of(p)
        if title and "," not in title and title not in seen and title.casefold() != "all":
            seen.add(title)
            out.append(
                picker.Choice(
                    title,
                    title,
                    NOTION,
                    "top level" if (p.get("parent") or {}).get("type") == "workspace" else "has sub-pages",
                )
            )
    return out


def _print_lists(chans, repos, teams=None, pages=None) -> None:
    if chans is not None:
        print("  Slack channels this token can see:")
        for c in sorted(chans, key=lambda c: c["name"]):
            ch = _channel_choice(c)
            tags = ", ".join(
                x for x in (ch.note, "not a member: join it in Slack to fetch it" if ch.blocked else "") if x
            )
            print(f"    #{c['name']}" + (f" ({tags})" if tags else ""))
    if repos is not None:
        print("  GitHub repositories this token can read (most recently pushed first):")
        for r in repos:
            ch = _repo_choice(r)
            print(f"    {ch.label}" + (f" ({ch.note})" if ch.note else ""))
    if teams is not None:
        print("  Linear teams this key can see:")
        for t in teams:
            ch = _team_choice(t)
            print(f"    {ch.label}" + (f" ({ch.note})" if ch.note else ""))
    if pages is not None:
        print("  Notion pages shared with this integration (use --notion all, or a title below):")
        for ch in _page_choices(pages):
            print(f"    {ch.label}" + (f" ({ch.note})" if ch.note else ""))


_REMEMBERED = {SLACK: "channels", GITHUB: "repos", LINEAR: "linear", NOTION: "notion"}


def _pick(chans: list[dict], repos: list[dict], teams: list[dict], pages: list[dict], args, home: Path):
    last = _recall(home)
    choices = [_channel_choice(c) for c in sorted(chans, key=lambda c: (c.get("is_member") is False, c["name"]))]
    choices += [_repo_choice(r) for r in repos]
    choices += [_team_choice(t) for t in teams]
    choices += _page_choices(pages) if pages else []
    for c in choices:
        c.selected = not c.blocked and c.key in last.get(_REMEMBERED[c.group], [])
    p = picker.Picker(
        choices,
        "What should Sovittu fetch?",
        f"{_day(args.since)} – {_day(args.until)}",
        groups=[g for g in (SLACK, GITHUB, LINEAR, NOTION) if any(c.group == g for c in choices)],
    )
    if any(c.selected for c in choices):
        p.message = "Your last choice is selected. Enter fetches it again."
    got = picker.run(p)
    if got is None:
        return None
    return tuple([c.key for c in got if c.group == g] or None for g in (SLACK, GITHUB, LINEAR, NOTION))


def _slack_summary(res, images: bool) -> None:
    for name, why in res.skipped.items():
        print(f"    #{name}: skipped ({why})", file=sys.stderr)
    print(f"  Slack: {res.messages:,} messages from {_count(res.channels, 'channel')} ({res.private} private)")
    if images:
        print(
            f"  {res.images:,} image{'' if res.images == 1 else 's'} downloaded"
            + (f", {res.images_failed:,} couldn't be (the Slack app needs files:read)" if res.images_failed else "")
        )
    if res.failed_threads:
        print(
            f"  {res.failed_threads:,} thread(s) couldn't be read (replies missing); fetch again to retry",
            file=sys.stderr,
        )
    if res.external_people:
        print(f"  Looked up {_people(res.external_people)} from outside the workspace (Slack Connect)")
    if res.unknown_people:
        print(
            f"  {_people(res.unknown_people)} couldn't be looked up: their names won't be replaced automatically. "
            "Check `sovittu leaks --words` after the dry run and add them to .sovittu/names.txt.",
            file=sys.stderr,
        )


def _github_summary(res) -> None:
    for name, why in res.skipped.items():
        print(f"    {name}: skipped ({why})", file=sys.stderr)
    print(
        f"  GitHub: {_n(res.pulls, 'pull request')} ({res.merged:,} merged in the period), {_n(res.issues, 'issue')} "
        f"and {_n(res.comments, 'comment')} and reviews from {_count(res.repos, 'repository')} ({res.private} private)"
    )
    note = [f"{res.people:,} people looked up"]
    if res.linked:
        note.append(f"{res.linked:,} matched to a Slack member by name")
    if res.bots_skipped:
        note.append(f"{res.bots_skipped:,} bot posts skipped")
    print("  " + ", ".join(note))
    if res.unknown_people:
        print(
            f"  {res.unknown_people:,} GitHub accounts couldn't be looked up: check `sovittu leaks --words` "
            "after the dry run.",
            file=sys.stderr,
        )


def _linear_summary(res) -> None:
    for name, why in res.skipped.items():
        print(f"    {name}: skipped ({why})", file=sys.stderr)
    print(
        f"  Linear: {_n(res.issues, 'issue')} ({res.completed:,} completed, {res.canceled:,} canceled in the period), "
        f"{_n(res.projects, 'project')} ({res.projects_completed:,} completed) and {_n(res.comments, 'comment')} "
        f"from {_count(res.teams, 'team')} ({res.private} private)"
    )
    note = [f"{res.people:,} people"]
    if res.linked:
        note.append(f"{res.linked:,} matched to a Slack member by email or name")
    if res.bots_skipped:
        note.append(f"{res.bots_skipped:,} integration posts skipped")
    print("  " + ", ".join(note))
    for n in res.notes:
        print(f"  Linear: {n}", file=sys.stderr)


def _notion_summary(res) -> None:
    for name, why in res.skipped.items():
        print(f"    {name}: skipped ({why})", file=sys.stderr)
    print(f"  Notion: {_n(res.pages, 'page')} and {_n(res.comments, 'comment')} (private)")
    note = [f"{res.people:,} people"]
    if res.linked:
        note.append(f"{res.linked:,} matched to a Slack member by email or name")
    if res.bots_skipped:
        note.append(f"{res.bots_skipped:,} integration posts skipped")
    print("  " + ", ".join(note))
    if res.unknown_people:
        print(
            f"  {_people(res.unknown_people)} came without a name (Notion wouldn't say; the integration needs the "
            "read user information capability): their names won't be replaced automatically. List them in "
            ".sovittu/names.txt, one per line, and check `sovittu leaks --words` after the dry run.",
            file=sys.stderr,
        )
    for n in res.notes:
        print(f"  Notion: {n}", file=sys.stderr)


def _n(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _people(n: int) -> str:
    return f"{n:,} {'person' if n == 1 else 'people'}"


def _recall(home: Path) -> dict:
    try:
        got = json.loads((home / "cache" / "picked.json").read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _remember(home: Path, channels: list[str], repos: list[str], linear: list[str], notion: list[str]) -> None:
    from sovittu.files import write_private
    from sovittu.pipeline.prepare import private_dir

    write_private(
        private_dir(home / "cache") / "picked.json",
        json.dumps(
            {
                "channels": channels,
                "repos": repos,
                "linear": linear,
                "notion": notion,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        ),
    )


def _count(items, word: str) -> str:
    if not items:
        return ""
    n = len(items)
    if word == "repository":
        return f"{n:,} {'repository' if n == 1 else 'repositories'}"
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _named(items, prefix: str, word: str, tag: str = "") -> str:
    """As given when short or a pattern (`all`, `eng-*`), else a count."""
    if not items:
        return ""
    if len(items) <= 4:
        return ", ".join(i if i == "all" or any(ch in i for ch in "*?[") else prefix + i for i in items) + (
            f" ({tag})" if tag else ""
        )
    return _count(items, word)


def _day(d: date, year: bool = True) -> str:
    return f"{d:%b} {d.day}" + (f", {d.year}" if year else "")
