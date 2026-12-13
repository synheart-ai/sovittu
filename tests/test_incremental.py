"""Incremental fetch: the last zip's older days are kept, only the tail is read again."""

import argparse
import json
import threading
import zipfile
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from sovittu.cli import fetch as fetch_cmd
from sovittu.cli import main
from sovittu.fetch import github as github_api
from sovittu.fetch import incremental
from sovittu.fetch import linear as linear_api
from sovittu.fetch import notion as notion_api
from sovittu.fetch import slack as slack_api
from sovittu.fetch.writer import ExportWriter

D = date.fromisoformat


def sel(**kw):
    base = {"channels": ["eng"], "repos": [], "linear": [], "notion": [], "exclude": [], "images": False}
    base.update(kw)
    return base


def make_args(since="2026-01-01", until="2026-03-20", full=False, **kw):
    return argparse.Namespace(**sel(**kw), since=D(since), until=D(until), full=full)


def write_zip(path, about="default", files=None, extra=None):
    """A zip as fetch writes it; `about` None leaves out sovittu.json."""
    if about == "default":
        about = {"written_by": "sovittu fetch", "since": "2026-01-01", "until": "2026-03-10", "selection": sel()}
    with zipfile.ZipFile(path, "w") as z:
        if about is not None:
            z.writestr("sovittu.json", json.dumps(about))
        for n, d in (files or {}).items():
            z.writestr(n, d)
        for n, d in (extra or {}).items():
            z.writestr(n, json.dumps(d))
    return path


# --- previous() -----------------------------------------------------------------------------


def test_previous_builds_on_a_matching_zip(tmp_path):
    p = write_zip(tmp_path / "z.zip")
    prev = incremental.previous(p, make_args())
    assert prev == incremental.Previous(p, D("2026-03-10"), D("2026-03-07"))


def test_previous_none_cases(tmp_path):
    a = make_args()
    assert incremental.previous(tmp_path / "missing.zip", a) is None
    (tmp_path / "junk.zip").write_bytes(b"not a zip at all")
    assert incremental.previous(tmp_path / "junk.zip", a) is None
    p = write_zip(tmp_path / "z.zip")
    assert incremental.previous(p, make_args(full=True)) is None
    assert incremental.previous(write_zip(tmp_path / "n.zip", about=None), a) is None
    other = {"written_by": "someone else", "since": "2026-01-01", "until": "2026-03-10", "selection": sel()}
    assert incremental.previous(write_zip(tmp_path / "w.zip", about=other), a) is None
    nosel = {"written_by": "sovittu fetch", "since": "2026-01-01", "until": "2026-03-10"}
    assert incremental.previous(write_zip(tmp_path / "s.zip", about=nosel), a) is None
    assert incremental.previous(write_zip(tmp_path / "x.zip", about=[1, 2]), a) is None
    bad = {"written_by": "sovittu fetch", "since": "2026-01-01", "until": "garbage", "selection": sel()}
    assert incremental.previous(write_zip(tmp_path / "b.zip", about=bad), a) is None
    nountil = {"written_by": "sovittu fetch", "since": "2026-01-01", "selection": sel()}
    assert incremental.previous(write_zip(tmp_path / "u.zip", about=nountil), a) is None


@pytest.mark.parametrize(
    "field,old,new",
    [
        ("channels", ["eng"], ["eng", "random"]),
        ("repos", [], ["a/b"]),
        ("linear", [], ["ENG"]),
        ("notion", [], ["all"]),
        ("exclude", [], ["x"]),
        ("images", False, True),
    ],
)
def test_previous_none_when_any_selection_field_differs(tmp_path, field, old, new):
    about = {
        "written_by": "sovittu fetch",
        "since": "2026-01-01",
        "until": "2026-03-10",
        "selection": sel(**{field: old}),
    }
    p = write_zip(tmp_path / "z.zip", about=about)
    assert incremental.previous(p, make_args(**{field: old})) is not None
    assert incremental.previous(p, make_args(**{field: new})) is None


def test_previous_selection_lists_ignore_order_and_none(tmp_path):
    about = {
        "written_by": "sovittu fetch",
        "since": "2026-01-01",
        "until": "2026-03-10",
        "selection": sel(channels=["a", "b"], repos=["c/d", "x/y"], exclude=["p", "q"]),
    }
    p = write_zip(tmp_path / "z.zip", about=about)
    assert incremental.previous(p, make_args(channels=["b", "a"], repos=["c/d", "x/y"], exclude=["p", "q"]))
    assert incremental.previous(
        p, make_args(channels=["a", "b"], repos=["c/d", "x/y"], exclude=["p", "q"], linear=None, notion=None)
    )
    assert incremental.selection(
        argparse.Namespace(channels=None, repos=None, linear=None, notion=None, exclude=None, images=None)
    ) == sel(channels=[])


def test_previous_none_when_since_differs(tmp_path):
    p = write_zip(tmp_path / "z.zip")
    assert incremental.previous(p, make_args(since="2026-01-02")) is None
    assert incremental.previous(p, make_args(since="2025-12-31")) is None


def test_previous_none_when_until_is_before_since(tmp_path):
    p = write_zip(tmp_path / "z.zip")
    assert incremental.previous(p, make_args(until="2025-12-01")) is None


def test_previous_cut_is_three_days_before_the_old_end_capped_at_until(tmp_path):
    p = write_zip(tmp_path / "z.zip")
    assert incremental.OVERLAP_DAYS == 3
    assert incremental.previous(p, make_args(until="2026-04-01")).cut == D("2026-03-07")
    # new --until earlier than the old end: the cut can't pass it
    assert incremental.previous(p, make_args(until="2026-03-05")).cut == D("2026-03-05")
    assert incremental.previous(p, make_args(until="2026-03-07")).cut == D("2026-03-07")
    # old zip's end close to since: cut is raised to since, which saves nothing
    near = {"written_by": "sovittu fetch", "since": "2026-01-01", "until": "2026-01-03", "selection": sel()}
    assert incremental.previous(write_zip(tmp_path / "n.zip", about=near), make_args()) is None


def test_previous_none_when_cut_not_after_since(tmp_path):
    about = {"written_by": "sovittu fetch", "since": "2026-01-01", "until": "2026-01-04", "selection": sel()}
    p = write_zip(tmp_path / "z.zip", about=about)  # until - 3 == since
    assert incremental.previous(p, make_args()) is None
    about["until"] = "2026-01-05"
    p = write_zip(tmp_path / "y.zip", about=about)
    assert incremental.previous(p, make_args()).cut == D("2026-01-02")
    # until capped to since
    assert incremental.previous(p, make_args(until="2026-01-01")) is None


# --- carry() --------------------------------------------------------------------------------


def test_carry_copies_old_day_files_and_images_only(tmp_path):
    src = write_zip(
        tmp_path / "old.zip",
        files={
            "eng/2026-03-06.json": "[1]",
            "eng/2026-03-07.json": "[2]",
            "eng/2026-03-08.json": "[3]",
            "eng/2026-01-01.json": "[0]",
            "notion.pages/2026-01-05.json": "[n]",
            "files/F1/shot.png": "png",
            "files/F2.png": "png2",
            "channels.json": "[]",
            "groups.json": "[]",
            "users.json": "[]",
            "sovittu-handles.json": "{}",
            "eng/notes.txt": "x",
            "eng/2026-3-1.json": "bad-day-name",
        },
    )
    prev = incremental.Previous(src, D("2026-03-10"), D("2026-03-07"))
    with ExportWriter(tmp_path / "new.zip") as w:
        w.messages("eng", [{"ts": ts("2026-03-09")}])  # eng was read again this time
        n = incremental.carry(prev, w, {notion_api.CHANNEL})
        assert n == 2
        w.finish([], [], [])
    with zipfile.ZipFile(tmp_path / "new.zip") as z:
        names = set(z.namelist())
        assert z.read("eng/2026-01-01.json") == b"[0]"
    assert names == {
        "eng/2026-03-06.json",
        "eng/2026-01-01.json",
        "eng/2026-03-09.json",
        "files/F1/shot.png",
        "files/F2.png",
        "channels.json",
        "groups.json",
        "users.json",
    }


def test_carry_keeps_every_day_of_a_folder_not_read_again(tmp_path):
    src = write_zip(tmp_path / "old.zip", files={"eng/2026-01-01.json": "[0]", "eng/2026-03-08.json": "[3]"})
    prev = incremental.Previous(src, D("2026-03-10"), D("2026-03-07"))
    with ExportWriter(tmp_path / "new.zip") as w:
        assert incremental.carry(prev, w, set()) == 2  # nothing new for eng (failed, or quiet): keep it all
        w.finish([], [], [])


def test_carry_never_duplicates_a_name_already_written(tmp_path):
    src = write_zip(
        tmp_path / "old.zip", files={"eng/2026-02-01.json": "old", "eng/2026-02-02.json": "old2", "files/a.png": "old"}
    )
    prev = incremental.Previous(src, D("2026-03-10"), D("2026-03-07"))
    with ExportWriter(tmp_path / "new.zip") as w:
        w.file("eng/2026-02-01.json", b"fresh")
        w.file("files/a.png", b"fresh-img")
        assert incremental.carry(prev, w, set()) == 1
        w.finish([], [], [])
    with zipfile.ZipFile(tmp_path / "new.zip") as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        assert z.read("eng/2026-02-01.json") == b"fresh" and z.read("eng/2026-02-02.json") == b"old2"
        assert z.read("files/a.png") == b"fresh-img"


def test_writer_names_track_messages_and_files(tmp_path):
    with ExportWriter(tmp_path / "z.zip") as w:
        w.messages("eng", [{"ts": "1767268800.000000", "text": "x"}])  # 2026-01-01 12:00 UTC
        w.file("files/a", b"x")
        assert w.names == {"eng/2026-01-01.json", "files/a"}
        w.finish([], [], [])


# --- merges ---------------------------------------------------------------------------------


def test_merge_by_id_new_wins_and_keeps_order():
    old = [{"id": "C1", "name": "old1"}, {"id": "C2", "name": "old2"}, {"id": "C3", "name": "old3"}]
    new = [{"id": "C2", "name": "new2"}, {"id": "C4", "name": "new4"}]
    assert incremental.merge_by_id(old, new) == [
        {"id": "C2", "name": "new2"},
        {"id": "C4", "name": "new4"},
        {"id": "C1", "name": "old1"},
        {"id": "C3", "name": "old3"},
    ]
    assert incremental.merge_by_id(old, []) == old and incremental.merge_by_id([], new) == new


def test_merge_by_id_ignores_malformed_old_entries():
    assert incremental.merge_by_id([5, "x", {"id": "A"}, {"name": "noid"}], [{"id": "B"}]) == [
        {"id": "B"},
        {"id": "A"},
        {"name": "noid"},
    ]


def test_merge_handles_new_wins_order_and_dedupes():
    old = {"U1": ["a", "b"], "U2": ["c"]}
    new = {"U1": ["b", "z"], "U3": ["q", "q"]}
    got = incremental.merge_handles(old, new)
    assert got == {"U1": ["a", "b", "z"], "U2": ["c"], "U3": ["q"]}
    assert list(got) == ["U1", "U2", "U3"]
    assert incremental.merge_handles({}, {}) == {}
    assert incremental.merge_handles("junk", {"U": ["x"]}) == {"U": ["x"]}
    assert incremental.merge_handles({"U": "notalist", "V": ["v"]}, {}) == {"V": ["v"]}
    assert old == {"U1": ["a", "b"], "U2": ["c"]}  # inputs untouched


def test_read_json_defaults(tmp_path):
    p = write_zip(tmp_path / "z.zip", extra={"channels.json": [{"id": "C1"}]}, files={"bad.json": "{nope"})
    prev = incremental.Previous(p, D("2026-03-10"), D("2026-03-07"))
    assert incremental.read_json(prev, "channels.json", []) == [{"id": "C1"}]
    assert incremental.read_json(prev, "missing.json", {"d": 1}) == {"d": 1}
    assert incremental.read_json(prev, "bad.json", "dflt") == "dflt"
    gone = incremental.Previous(tmp_path / "nope.zip", D("2026-03-10"), D("2026-03-07"))
    assert incremental.read_json(gone, "channels.json", []) == []


# --- fetch_cmd.run end to end with fake sources ---------------------------------------------


def ts(day, hour=10):
    t = datetime.fromisoformat(f"{day}T{hour:02d}:00:00").replace(tzinfo=timezone.utc).timestamp()
    return f"{t:.0f}.000000"


class World:
    """What each fake source holds, and what the fetches were asked for."""

    def __init__(self):
        # source -> folder -> {day: text}
        self.data = {
            "slack": {
                "eng": {
                    "2026-02-01": "s-eng-old",
                    "2026-03-05": "s-eng-5",
                    "2026-03-08": "s-eng-8",
                    "2026-03-10": "s-eng-10",
                },
                "random": {"2026-02-03": "s-rand-old", "2026-03-09": "s-rand-9"},
            },
            "github": {"gh.a.b": {"2026-02-02": "g-old", "2026-03-09": "g-9"}},
            "linear": {"linear.eng": {"2026-02-04": "l-old", "2026-03-10": "l-10"}},
            "notion": {"notion.pages": {"2026-02-05": "n-old", "2026-03-10": "n-10"}},
        }
        self.calls = {}  # source -> list of (since, until)
        self.broken = {"slack": set(), "github": set(), "linear": set()}  # folders that fail (skipped)
        self.handles = {"U1": ["gh-u1"]}
        self.users = [{"id": "U1", "name": "one"}]

    def fake(self, source):
        meta_id = {"slack": "C", "github": "R", "linear": "L", "notion": "N"}[source]

        def fetch_into(client, w, wanted, since, until, progress, **kw):
            self.calls.setdefault(source, []).append((since, until))
            public, skipped = [], {}
            for folder, days in self.data[source].items():
                if folder in self.broken.get(source, ()):
                    skipped[folder] = "boom"
                    continue
                msgs = [
                    {"ts": ts(d), "text": t, "user": "U1"} for d, t in sorted(days.items()) if since <= D(d) <= until
                ]
                if msgs:
                    w.messages(folder, msgs)
                public.append(
                    {"id": f"{meta_id}-{folder}", "name": folder, "tag": f"{source}-v{len(self.calls[source])}"}
                )
            return SimpleNamespace(
                public=public,
                private_meta=[],
                users=list(self.users) if source == "slack" else [],
                handles=dict(self.handles) if source == "github" else {},
                skipped=skipped,
                result=SimpleNamespace(),
                linked=0,
                bots_skipped=0,
                unknown_people=0,
            )

        return fetch_into


@pytest.fixture
def world(monkeypatch, tmp_path):
    wd = World()
    monkeypatch.setattr(slack_api, "fetch_into", wd.fake("slack"))
    monkeypatch.setattr(github_api, "fetch_into", wd.fake("github"))
    monkeypatch.setattr(linear_api, "fetch_into", wd.fake("linear"))
    monkeypatch.setattr(notion_api, "fetch_into", wd.fake("notion"))
    fake_client = lambda *a, **k: SimpleNamespace(kind="xoxp", stop=threading.Event())  # noqa: E731
    for mod in (slack_api, github_api, linear_api, notion_api):
        monkeypatch.setattr(mod, "Client", fake_client)
    monkeypatch.setattr(slack_api, "list_users", lambda c: [])
    monkeypatch.setattr(github_api, "find_token", lambda: ("tok", "GITHUB_TOKEN"))
    for name in ("_slack_summary", "_github_summary", "_linear_summary", "_notion_summary"):
        monkeypatch.setattr(fetch_cmd, name, lambda *a, **k: None)
    return wd


def fetch_args(out, since="2026-01-01", until="2026-03-10", full=False, **kw):
    base = {
        "channels": ["eng", "random"],
        "repos": ["a/b"],
        "linear": ["ENG"],
        "notion": ["all"],
        "exclude": [],
        "images": False,
    }
    base.update(kw)
    return argparse.Namespace(**base, since=D(since), until=D(until), full=full, out=str(out), list=False)


def do_fetch(tmp_path, capsys, **kw):
    out = tmp_path / "x.zip"
    rc = fetch_cmd.run(fetch_args(out, **kw), tmp_path / "home")
    return rc, capsys.readouterr().out, out


def read(out):
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        return names, {n: z.read(n) for n in set(names)}


def days_of(content, folder):
    return {
        n.split("/")[1][:-5]: json.loads(content[n])[0]["text"]
        for n in content
        if n.startswith(folder + "/") and n.endswith(".json")
    }


def test_first_run_records_the_selection(world, tmp_path, capsys):
    rc, out, zp = do_fetch(tmp_path, capsys)
    assert rc == 0 and "Reading only" not in out and "Kept" not in out
    _names, content = read(zp)
    about = json.loads(content["sovittu.json"])
    assert about == {
        "written_by": "sovittu fetch",
        "since": "2026-01-01",
        "until": "2026-03-10",
        "selection": {
            "channels": ["eng", "random"],
            "repos": ["a/b"],
            "linear": ["ENG"],
            "notion": ["all"],
            "exclude": [],
            "images": False,
        },
    }
    for src in world.calls.values():
        assert src == [(D("2026-01-01"), D("2026-03-10"))]


def test_second_run_reads_the_tail_and_keeps_old_days(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    # Content changed after the first fetch: new days arrive, a day from the overlap is rewritten.
    world.data["slack"]["eng"]["2026-03-08"] = "s-eng-8-v2"
    world.data["slack"]["eng"]["2026-03-15"] = "s-eng-15"
    world.data["github"]["gh.a.b"]["2026-03-18"] = "g-18"
    world.data["linear"]["linear.eng"]["2026-03-19"] = "l-19"
    world.data["notion"]["notion.pages"]["2026-02-05"] = "n-old-edited"
    world.data["notion"]["notion.pages"]["2026-03-18"] = "n-18"
    world.calls.clear()
    rc, out, zp = do_fetch(tmp_path, capsys, until="2026-03-20")
    assert rc == 0
    cut = D("2026-03-07")
    assert world.calls["slack"] == [(cut, D("2026-03-20"))]
    assert world.calls["github"] == [(cut, D("2026-03-20"))]
    assert world.calls["linear"] == [(cut, D("2026-03-20"))]
    assert world.calls["notion"] == [(D("2026-01-01"), D("2026-03-20"))]  # Notion is read in full
    assert "Reading only" in out and "earlier days come from x.zip" in out
    names, content = read(zp)
    assert len(names) == len(set(names)), [n for n in names if names.count(n) > 1]
    assert days_of(content, "eng") == {
        "2026-02-01": "s-eng-old",
        "2026-03-05": "s-eng-5",
        "2026-03-08": "s-eng-8-v2",
        "2026-03-10": "s-eng-10",
        "2026-03-15": "s-eng-15",
    }
    assert days_of(content, "random") == {"2026-02-03": "s-rand-old", "2026-03-09": "s-rand-9"}
    assert days_of(content, "gh.a.b") == {"2026-02-02": "g-old", "2026-03-09": "g-9", "2026-03-18": "g-18"}
    assert days_of(content, "linear.eng") == {"2026-02-04": "l-old", "2026-03-10": "l-10", "2026-03-19": "l-19"}
    # Notion's day files come only from the fresh full read (the edited page is not doubled).
    assert days_of(content, "notion.pages") == {
        "2026-02-05": "n-old-edited",
        "2026-03-10": "n-10",
        "2026-03-18": "n-18",
    }
    about = json.loads(content["sovittu.json"])
    assert about["until"] == "2026-03-20" and about["since"] == "2026-01-01"
    assert about["selection"]["channels"] == ["eng", "random"]
    kept = int(out.split("Kept ")[1].split(" earlier day")[0].replace(",", ""))
    old_names = {
        "eng/2026-02-01.json",
        "eng/2026-03-05.json",
        "random/2026-02-03.json",
        "gh.a.b/2026-02-02.json",
        "linear.eng/2026-02-04.json",
    }
    assert kept == len(old_names)
    assert " earlier days from x.zip" in out


def test_second_run_third_run_chain(world, tmp_path, capsys):
    """A run built on an incremental zip works again (its sovittu.json is complete)."""
    do_fetch(tmp_path, capsys)
    do_fetch(tmp_path, capsys, until="2026-03-20")
    world.calls.clear()
    world.data["slack"]["eng"]["2026-03-25"] = "s-eng-25"
    rc, out, zp = do_fetch(tmp_path, capsys, until="2026-03-28")
    assert rc == 0 and "Reading only" in out
    assert world.calls["slack"] == [(D("2026-03-17"), D("2026-03-28"))]
    names, content = read(zp)
    assert len(names) == len(set(names))
    assert days_of(content, "eng")["2026-03-25"] == "s-eng-25" and "2026-02-01" in days_of(content, "eng")


def test_metadata_is_merged_new_wins(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.users = [{"id": "U2", "name": "two"}]
    world.handles = {"U1": ["gh-u1", "gh-u1b"], "U9": ["nine"]}
    # a channel the second run no longer lists (it failed): its metadata stays too
    world.broken["slack"] = {"random"}
    rc, _out, zp = do_fetch(tmp_path, capsys, until="2026-03-20")
    assert rc == 0
    _names, content = read(zp)
    channels = {c["id"]: c for c in json.loads(content["channels.json"])}
    assert set(channels) == {"C-eng", "C-random", "R-gh.a.b", "L-linear.eng", "N-notion.pages"}
    assert channels["C-eng"]["tag"] == "slack-v2"  # new wins
    assert channels["C-random"]["tag"] == "slack-v1"  # failed this time: old metadata kept
    assert {u["id"] for u in json.loads(content["users.json"])} == {"U1", "U2"}
    assert json.loads(content["sovittu-handles.json"]) == {"U1": ["gh-u1", "gh-u1b"], "U9": ["nine"]}


def test_a_channel_that_fails_in_the_second_run_keeps_its_old_days(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.broken["slack"] = {"random"}
    world.data["slack"]["random"]["2026-03-19"] = "s-rand-19"
    _rc, _out, zp = do_fetch(tmp_path, capsys, until="2026-03-20")
    names, content = read(zp)
    # Every old day is kept, the tail too; what couldn't be read this time is simply not there yet.
    assert days_of(content, "random") == {"2026-02-03": "s-rand-old", "2026-03-09": "s-rand-9"}
    assert "2026-03-19" not in days_of(content, "random")
    assert len(names) == len(set(names))


def test_failed_channel_days_after_the_cut_are_not_silently_lost(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.broken["slack"] = {"random"}
    _rc, out, zp = do_fetch(tmp_path, capsys, until="2026-03-20")
    _names, content = read(zp)
    assert "2026-03-09" in days_of(content, "random")
    assert json.loads(content["sovittu.json"]).get("partial") is True
    # the next fetch reads everything again, so the skipped channel's gap is filled
    world.broken["slack"] = set()
    world.calls.clear()
    _rc, out, zp = do_fetch(tmp_path, capsys, until="2026-03-21")
    assert "Reading only" not in out and world.calls["slack"] == [(D("2026-01-01"), D("2026-03-21"))]
    assert "partial" not in json.loads(read(zp)[1]["sovittu.json"])


def test_full_refetches_everything_with_the_original_since(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.calls.clear()
    rc, out, zp = do_fetch(tmp_path, capsys, until="2026-03-20", full=True)
    assert rc == 0 and "Reading only" not in out and "Kept" not in out
    for src in ("slack", "github", "linear", "notion"):
        assert world.calls[src] == [(D("2026-01-01"), D("2026-03-20"))]
    names, content = read(zp)
    assert len(names) == len(set(names))
    assert json.loads(content["sovittu.json"])["until"] == "2026-03-20"


@pytest.mark.parametrize(
    "change",
    [
        {"channels": ["eng"]},
        {"repos": ["a/b", "c/d"]},
        {"linear": ["SEC"]},
        {"notion": ["Queue"]},
        {"exclude": ["x"]},
        {"images": True},
    ],
)
def test_changed_selection_refetches_everything(world, tmp_path, capsys, change):
    do_fetch(tmp_path, capsys)
    world.calls.clear()
    _rc, out, zp = do_fetch(tmp_path, capsys, until="2026-03-20", **change)
    assert "Reading only" not in out and "Kept" not in out
    for src, calls in world.calls.items():
        assert calls == [(D("2026-01-01"), D("2026-03-20"))], src
    assert json.loads(read(zp)[1]["sovittu.json"])["selection"]["exclude"] == change.get("exclude", [])


def test_changed_since_refetches_everything(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.calls.clear()
    do_fetch(tmp_path, capsys, since="2026-02-01", until="2026-03-20")
    assert world.calls["slack"] == [(D("2026-02-01"), D("2026-03-20"))]


def test_same_selection_in_another_order_still_builds_on_the_zip(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.calls.clear()
    _rc, out, _zp = do_fetch(tmp_path, capsys, until="2026-03-20", channels=["random", "eng"])
    assert "Reading only" in out and world.calls["slack"][0][0] == D("2026-03-07")


def test_output_mentions_what_was_kept_singular_and_plural(world, tmp_path, capsys):
    world.data = {"slack": {"eng": {"2026-02-01": "one"}}, "github": {}, "linear": {}, "notion": {}}
    do_fetch(tmp_path, capsys, repos=[], linear=[], notion=[], channels=["eng"])
    _rc, out, _zp = do_fetch(tmp_path, capsys, until="2026-03-20", repos=[], linear=[], notion=[], channels=["eng"])
    assert "Kept 1 earlier day from x.zip" in out and "earlier days" not in out.replace("earlier days come", "")
    assert "--full reads everything again" in out


def test_up_to_date_zip_with_a_later_run_of_the_same_end(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.calls.clear()
    _rc, _out, zp = do_fetch(tmp_path, capsys)  # same until: re-reads the last 3 days only
    assert world.calls["slack"] == [(D("2026-03-07"), D("2026-03-10"))]
    names, content = read(zp)
    assert len(names) == len(set(names))
    assert days_of(content, "eng") == {
        "2026-02-01": "s-eng-old",
        "2026-03-05": "s-eng-5",
        "2026-03-08": "s-eng-8",
        "2026-03-10": "s-eng-10",
    }


def test_earlier_until_than_the_old_zip_end(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    world.calls.clear()
    _rc, _out, zp = do_fetch(tmp_path, capsys, until="2026-03-05")
    assert world.calls["slack"] == [(D("2026-03-05"), D("2026-03-05"))]
    names, content = read(zp)
    assert len(names) == len(set(names))
    assert json.loads(content["sovittu.json"])["until"] == "2026-03-05"


def test_earlier_until_drops_days_after_it(world, tmp_path, capsys):
    do_fetch(tmp_path, capsys)
    _rc, _out, zp = do_fetch(tmp_path, capsys, until="2026-03-05")
    _names, content = read(zp)
    assert all(d <= "2026-03-05" for d in days_of(content, "eng"))


def test_interrupted_fetch_leaves_the_old_zip(world, tmp_path, capsys, monkeypatch):
    _rc, _, zp = do_fetch(tmp_path, capsys)
    before = zp.read_bytes()

    def boom(*a, **k):
        raise github_api.RateLimited("slow down")

    monkeypatch.setattr(github_api, "fetch_into", boom)
    with pytest.raises(github_api.RateLimited):
        do_fetch(tmp_path, capsys, until="2026-03-20")
    assert zp.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir() if p.suffix == ".tmp" or ".tmp" in p.name] == []


def test_carried_zip_is_readable_by_the_audit_importer(world, tmp_path, capsys):
    from sovittu.inputs.export import SlackExport

    do_fetch(tmp_path, capsys)
    _rc, _out, zp = do_fetch(tmp_path, capsys, until="2026-03-20")
    with SlackExport(zp) as e:
        assert e.fetched["until"] == "2026-03-20"


# --- the --full flag and run() --------------------------------------------------------------


def test_cli_full_flag_parses():
    from sovittu.cli.app import build_parser

    p = build_parser()
    assert p.parse_args(["fetch", "--channels", "a"]).full is False
    assert p.parse_args(["fetch", "--channels", "a", "--full"]).full is True
    assert p.parse_args(["run", "--channels", "a", "--full"]).full is True
    assert p.parse_args(["run", "--channels", "a"]).full is False


@pytest.mark.parametrize("flag", [[], ["--full"]])
def test_run_passes_full_through_to_fetch(tmp_path, monkeypatch, flag):
    from sovittu.cli import app as cli

    seen = []

    def fetch(a):
        seen.append(a)
        return 2  # stops before audit

    monkeypatch.setattr(cli, "fetch", fetch)
    monkeypatch.setattr(cli, "audit", lambda a: pytest.fail("audited"))
    monkeypatch.chdir(tmp_path)
    assert main(["run", "--channels", "eng", *flag]) == 2
    assert seen[0].full is bool(flag)
