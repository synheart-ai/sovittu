"""`sovittu fetch --linear --notion` end to end: fetch, then audit reads the zip."""

import json
import socket
import zipfile

import pytest
from test_linear import KEY, linear  # noqa: F401  (the fake Linear)
from test_notion import TOKEN, notion  # noqa: F401  (the fake Notion)
from test_slack_api import slack  # noqa: F401  (the fake Slack)

from sovittu.cli import fetch as fetch_cmd
from sovittu.cli import main, picker
from sovittu.fetch import linear as linear_api
from sovittu.fetch import notion as notion_api


def test_linear_and_notion_fetch_then_audit(slack, linear, notion, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert (
        main(
            [
                "fetch",
                "--channels",
                "eng",
                "--linear",
                "ENG,sec",
                "--notion",
                "all",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
            ]
        )
        == 0
    )
    got = capsys.readouterr()
    out = got.out
    assert "Fetching #eng and ENG, sec (Linear) and all (Notion)" in out
    assert (
        "Linear: 5 issues (1 completed, 1 canceled in the period), 3 projects (1 completed) and 5 comments from 2 teams (1 private)"
        in out
    )
    assert "3 integration posts skipped" in out and "matched to a Slack member by email or name" in out
    assert "Notion: 5 pages and 2 comments (private)" in out
    assert "Next:  sovittu audit sovittu-export.zip --dry-run" in out
    assert all(a == KEY for a in linear.headers_seen)  # the key went to the fake Linear, as given
    with zipfile.ZipFile(tmp_path / "sovittu-export.zip") as z:
        names = z.namelist()
        groups = {g["name"] for g in json.loads(z.read("groups.json"))}
        channels = {c["name"] for c in json.loads(z.read("channels.json"))}
        users = json.loads(z.read("users.json"))
        linear_msgs = [m for n in names if n.startswith("linear.eng/") for m in json.loads(z.read(n))]
    assert groups == {"linear.sec", "linear.projects", "notion.pages"} and channels == {"eng", "linear.eng"}
    # Sarah Lee on Linear and Notion is Sarah Lee in Slack: one person, one pseudonym.
    assert next(m for m in linear_msgs if m["text"].startswith("Issue ENG-1"))["user"] == "U1"
    assert not any(u["id"].startswith(("LN", "NT")) and u["real_name"] == "Sarah Lee" for u in users)

    assert (
        main(
            [
                "audit",
                "sovittu-export.zip",
                "--channels",
                "all",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
                "--dry-run",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Leak check: clean" in out
    assert (
        "Reading 1 channel and 3 Linear channels and Notion pages" in out
        and "Linear projects" in out
        and "Notion pages" in out
        and "Linear ENG" in out
    )
    units = (tmp_path / ".sovittu" / "cache" / "units.jsonl").read_text()
    for name in ("Sarah", "Olga", "olgap", "Volkov", "dmitri", "Will", "sarah@acme"):
        assert name not in units, name
    assert "Completed issue ENG-1: Move the job queue to SQS" in units
    assert "Canceled issue ENG-2: Rate limiting design" in units
    assert "Completed project: Queue migration" in units
    assert "Page: Queue design" in units and "We pick SQS" in units
    rows = [json.loads(line) for line in units.splitlines()]
    assert {r["channel"] for r in rows} >= {"linear.eng", "linear.projects", "notion.pages"}


def test_linear_only_and_notion_only_fetches(linear, notion, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--linear", "all", "--out", "l.zip", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    assert "Fetching all (Linear)" in capsys.readouterr().out
    assert (
        main(["fetch", "--notion", "Queue design", "--out", "n.zip", "--since", "2026-01-01", "--until", "2026-12-31"])
        == 0
    )
    assert "Notion: 2 pages and 2 comments" in capsys.readouterr().out
    assert (
        main(
            [
                "audit",
                "n.zip",
                "--channels",
                "notion.pages",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
                "--dry-run",
            ]
        )
        == 0
    )
    assert "Reading Notion pages" in capsys.readouterr().out


def test_one_source_failing_keeps_the_others(linear, notion, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", "--linear", "zzz", "--notion", "all", "--since", "2026-01-01", "--until", "2026-12-31"]) == 1
    got = capsys.readouterr()
    assert "Linear: not visible to this Linear key: zzz" in got.err and "Notion: 5 pages" in got.out
    with zipfile.ZipFile(tmp_path / "sovittu-export.zip") as z:
        assert any(n.startswith("notion.pages/") for n in z.namelist())
    (tmp_path / "sovittu-export.zip").unlink()
    # Every source failing is an error, and no zip is left.
    assert main(["fetch", "--linear", "zzz", "--notion", "Nope", "--since", "2026-01-01", "--until", "2026-12-31"]) == 2
    assert "Nope" in capsys.readouterr().err and not (tmp_path / "sovittu-export.zip").exists()


def test_list_shows_linear_teams_and_notion_pages(linear, notion, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SLACK_TOKEN", raising=False)
    assert main(["fetch", "--list"]) == 0
    out = capsys.readouterr().out
    assert "✔ Linear key for sarah" in out and "✔ Notion integration Sovittu" in out
    assert "ENG Engineering" in out and "SEC Security (private)" in out and "OLD Legacy (archived)" in out
    assert "all pages shared with the integration (7 pages)" in out
    assert "Queue design (top level)" in out and "Roadmap" not in out


def test_picker_groups_for_linear_and_notion(linear, notion):
    teams = linear_api.list_teams(linear_api.Client(KEY))
    pages = notion_api.list_pages(notion_api.Client(TOKEN))
    choices = [fetch_cmd._team_choice(t) for t in teams] + fetch_cmd._page_choices(pages)
    assert {c.group for c in choices} == {"Linear teams", "Notion"}
    assert [c.key for c in choices if c.group == "Linear teams"] == ["ENG", "OLD", "SEC"]
    assert choices[3].key == "all"
    p = picker.Picker(choices, "What should Sovittu fetch?")
    p.key("tab")
    assert "ENG Engineering" in p.summary(100, color=False)
    assert picker._noun("Notion") == "page" and picker._noun("Linear teams") == "team"


def test_nothing_reaches_real_hosts(monkeypatch):
    """The suite's guard: only this machine is reachable, and the API addresses
    point at a closed local port unless a test runs a fake server."""
    assert linear_api.Client(KEY)._base == "http://127.0.0.1:9"
    assert notion_api.Client(TOKEN)._base == "http://127.0.0.1:9"
    for host in ("api.linear.app", "api.notion.com", "slack.com", "api.github.com", "api.anthropic.com"):
        with pytest.raises(AssertionError, match="only local fake servers"):
            socket.socket().connect((host, 443))
    with pytest.raises(linear_api.LinearError, match=r"didn't answer|after several"):
        linear_api.Client(KEY, sleep=lambda s: None).graphql("query { x }")  # a closed port: no real call
    with pytest.raises(notion_api.NotionError, match="after several tries"):
        notion_api.Client(TOKEN, sleep=lambda s: None).get("/users/me")
    # Neither client can be pointed at another host.
    monkeypatch.setenv("SOVITTU_LINEAR_API", "https://api.linear.app.evil.test")
    with pytest.raises(linear_api.LinearError, match="local test server"):
        linear_api.Client(KEY)
    monkeypatch.setenv("SOVITTU_NOTION_API", "http://evil.test:80")
    with pytest.raises(notion_api.NotionError, match="local test server"):
        notion_api.Client(TOKEN)


def test_redirect_to_another_host_is_refused(linear, monkeypatch):
    redirect = linear_api._SameHostRedirect()
    import urllib.request

    req = urllib.request.Request("http://127.0.0.1:1/graphql")
    with pytest.raises(linear_api.LinearError, match="another host"):
        redirect.redirect_request(req, None, 307, "x", {}, "https://evil.test/steal")
    with pytest.raises(notion_api.NotionError, match="another host"):
        notion_api._SameHostRedirect().redirect_request(req, None, 307, "x", {}, "https://evil.test/steal")


# --- privacy: a real `sovittu audit --dry-run` on the fetched zip, then the prepared units -------------


def _fetch_and_audit(tmp_path, monkeypatch, capsys, *fetch_args, channels="all"):
    monkeypatch.chdir(tmp_path)
    assert main(["fetch", *fetch_args, "--since", "2026-01-01", "--until", "2026-12-31"]) in (0, 1)
    capsys.readouterr()
    assert (
        main(
            [
                "audit",
                "sovittu-export.zip",
                "--channels",
                channels,
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
                "--dry-run",
            ]
        )
        == 0
    )
    capsys.readouterr()
    return (tmp_path / ".sovittu" / "cache" / "units.jsonl").read_text()


def _with(monkeypatch, module, name, extra):
    monkeypatch.setattr(module, name, [*getattr(module, name), *extra])


def test_linear_names_only_in_text_and_code_never_reach_the_units(slack, linear, tmp_path, monkeypatch, capsys):
    import test_linear as tl

    petra = tl.user("u-petra", "Petra Novak", "petran", "petra@acme.test")
    jon = tl.user("u-jon", "Jon Smythe", "jonny", "jon@acme.test")
    issue = {
        "team": "t1",
        "updatedAt": "2026-06-01T10:00:00Z",
        "id": "i9",
        "identifier": "ENG-9",
        "title": "Hand over",
        "description": "Ask Petra Novak, or run `notify @petran` and tell Jon Smythe",
        "url": "u",
        "createdAt": "2026-06-01T09:00:00Z",
        "completedAt": None,
        "canceledAt": None,
        "creator": tl.SARAH,
        "botActor": None,
        "comments": [],
    }
    _with(monkeypatch, tl, "USERS", [petra, jon])
    _with(monkeypatch, tl, "ISSUES", [issue])
    import test_slack_api as ts

    # Slack calls him Jonathan Smith: the email links the two people.
    _with(
        monkeypatch,
        ts,
        "USERS",
        [{"id": "U3", "name": "jonathan", "profile": {"real_name": "Jonathan Smith", "email": "jon@acme.test"}}],
    )
    units = _fetch_and_audit(tmp_path, monkeypatch, capsys, "--channels", "eng", "--linear", "ENG")
    for name in ("Petra", "Novak", "petran", "Jon Smythe", "jonny", "Smythe"):
        assert name not in units, name
    zipped = json.loads(zipfile.ZipFile(tmp_path / "sovittu-export.zip").read("sovittu-handles.json"))
    assert {"jonny", "Jon Smythe"} <= set(zipped["U3"])


def test_notion_title_mentions_and_unnamed_users_never_reach_the_units(slack, notion, tmp_path, monkeypatch, capsys):
    import test_notion as tn

    pg = tn.page("pg8", "x", "2026-03-20T09:00:00.000Z", "2026-03-20T09:00:00.000Z", "u-will")
    pg["properties"]["title"]["title"] = [tn.rt("1:1 with "), tn.mention("u-zofia", "Zofia Marek")]
    monkeypatch.setattr(tn, "PAGES", [*tn.PAGES, pg])
    monkeypatch.setitem(tn.BLOCKS, "pg8", [tn.block("z1", "paragraph", "agenda")])
    monkeypatch.setitem(tn.PEOPLE, "u-zofia", {"id": "u-zofia", "type": "person", "name": "Zofia Marek", "person": {}})
    units = _fetch_and_audit(tmp_path, monkeypatch, capsys, "--notion", "all", channels="notion.pages")
    assert "Zofia" not in units and "Marek" not in units and "1:1 with" in units
    # The same when Notion won't look users up: the mention's own text still names her.
    notion.users_forbidden = True
    (tmp_path / "sovittu-export.zip").unlink()
    units = _fetch_and_audit(tmp_path, monkeypatch, capsys, "--notion", "all", channels="notion.pages")
    assert "Zofia" not in units and "Marek" not in units


def test_notion_nameless_people_are_said_in_the_summary(notion, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    notion.users_forbidden = True
    assert main(["fetch", "--notion", "all", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    err = capsys.readouterr().err
    assert "came without a name" in err and ".sovittu/names.txt" in err


def test_a_team_key_that_is_a_first_name_still_counts_as_shipped(slack, linear, tmp_path, monkeypatch, capsys):
    import test_linear as tl
    import test_slack_api as ts

    from sovittu.pipeline import shipped

    _with(monkeypatch, ts, "USERS", [{"id": "U4", "name": "sam", "profile": {"real_name": "Sam Rivers"}}])
    _with(
        monkeypatch, tl, "TEAMS", [{"id": "t9", "key": "SAM", "name": "Sam team", "private": False, "archivedAt": None}]
    )
    done = {
        "team": "t9",
        "updatedAt": "2026-06-01T10:00:00Z",
        "id": "i12",
        "identifier": "SAM-12",
        "title": "Ship it",
        "description": "d",
        "url": "https://linear.app/acme/issue/SAM-12",
        "createdAt": "2026-05-01T09:00:00Z",
        "completedAt": "2026-06-01T09:00:00Z",
        "canceledAt": None,
        "creator": tl.SARAH,
        "botActor": None,
        "comments": [],
    }
    _with(monkeypatch, tl, "ISSUES", [done])
    units = _fetch_and_audit(tmp_path, monkeypatch, capsys, "--channels", "eng", "--linear", "SAM")
    assert "SAM-12" not in units  # the pseudonymizer rewrote the key, as a first name
    _projects, issues = shipped.linear_done(tmp_path / ".sovittu" / "cache" / "units.jsonl")
    assert len(issues) == 1


def test_partial_and_empty_fetch_exit_codes(slack, linear, notion, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    # A team that can't be read is skipped: the rest is written, and the exit code says it was partial.
    linear.partial = True
    assert main(["fetch", "--linear", "all", "--notion", "all", "--since", "2026-01-01", "--until", "2026-12-31"]) == 1
    linear.partial = False
    (tmp_path / "sovittu-export.zip").unlink(missing_ok=True)
    # Every source failing prints every error.
    assert main(["fetch", "--linear", "zzz", "--notion", "Nope", "--since", "2026-01-01", "--until", "2026-12-31"]) == 2
    err = capsys.readouterr().err
    assert "Linear: not visible" in err and "Notion: not visible" in err
    # An empty Notion period is written with a note, and is not a failure.
    assert main(["fetch", "--notion", "all", "--since", "2030-01-01", "--until", "2030-01-02"]) == 0
    assert "no page was created, edited or commented" in capsys.readouterr().err


def test_exclude_applies_to_every_source(slack, linear, notion, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert (
        main(
            [
                "fetch",
                "--channels",
                "all",
                "--linear",
                "all",
                "--notion",
                "all",
                "--exclude",
                "#lead*,sec,Queue design,typo",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
            ]
        )
        == 0
    )
    got = capsys.readouterr()
    assert "--exclude matched nothing: typo" in got.err
    assert "Notion: 3 pages" in got.out  # Queue design and the page under it are left out
    with zipfile.ZipFile(tmp_path / "sovittu-export.zip") as z:
        dirs = {n.split("/")[0] for n in z.namelist() if "/" in n}
    assert "eng" in dirs and "linear.eng" in dirs
    assert "leads" not in dirs and "linear.sec" not in dirs
    assert "--exclude '#lead*,sec,Queue design,typo'" not in got.out  # the picker line only shows when picking
    # Excluding everything a source asked for is that source's error, as in audit.
    assert main(["fetch", "--linear", "ENG", "--exclude", "eng", "--since", "2026-01-01", "--until", "2026-12-31"]) == 2
    assert "nothing left to read after --exclude" in capsys.readouterr().err


def test_sources_are_fetched_at_the_same_time(slack, linear, notion, tmp_path, monkeypatch, capsys):
    import threading

    both = threading.Barrier(2, timeout=10)  # passes only if Slack and Linear are inside their fetch together
    real_slack, real_linear = fetch_cmd.slack_api.fetch_into, fetch_cmd.linear_api.fetch_into

    def slack_fetch(*a, **k):
        both.wait()
        return real_slack(*a, **k)

    def linear_fetch(*a, **k):
        both.wait()
        return real_linear(*a, **k)

    monkeypatch.setattr(fetch_cmd.slack_api, "fetch_into", slack_fetch)
    monkeypatch.setattr(fetch_cmd.linear_api, "fetch_into", linear_fetch)
    monkeypatch.chdir(tmp_path)
    assert (
        main(["fetch", "--channels", "eng", "--linear", "ENG", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    )
    out = capsys.readouterr().out
    assert "Linear: " in out and "#eng" in out
    # Slack's members were read once, before both, and Linear still linked Sarah Lee to U1.
    assert sum(1 for m, *_ in slack.calls if m == "users.list") == 1
    with zipfile.ZipFile(tmp_path / "sovittu-export.zip") as z:
        msgs = [m for n in z.namelist() if n.startswith("linear.eng/") for m in json.loads(z.read(n))]
    assert next(m for m in msgs if m["text"].startswith("Issue ENG-1"))["user"] == "U1"


def test_an_error_that_stops_everything_stops_the_other_sources(tmp_path):
    import threading
    import time

    cancel, steps = threading.Event(), []

    def progress():
        if cancel.is_set():
            raise fetch_cmd._Cancelled
        steps.append(1)

    def slow():
        for _ in range(500):
            progress()
            time.sleep(0.01)
        return "finished"  # never reached: it stops at the next step

    def limited():
        time.sleep(0.05)
        raise linear_api.RateLimited("rate limited for an hour")

    def skipped():
        raise notion_api.NotionError("not shared")

    jobs = [
        ("Slack", slow, (), ()),
        ("Linear", limited, (linear_api.RateLimited,), (linear_api.LinearError,)),
        ("Notion", skipped, (notion_api.RateLimited,), (notion_api.NotionError,)),
    ]
    start = time.monotonic()
    with pytest.raises(linear_api.RateLimited):
        fetch_cmd._run_all(jobs, cancel)
    assert time.monotonic() - start < 2 and cancel.is_set()
    n = len(steps)
    time.sleep(0.1)
    assert len(steps) <= n + 1  # the slow source stopped
    # An error that skips one source is that source's result; the others go on.
    got = fetch_cmd._run_all(
        [("Notion", skipped, (), (notion_api.NotionError,)), ("Slack", lambda: "ok", (), ())], threading.Event()
    )
    assert got["Slack"] == "ok" and isinstance(got["Notion"], notion_api.NotionError)
