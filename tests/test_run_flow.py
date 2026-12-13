"""`sovittu run`, audit on a zip from fetch, the send confirmation, and the agent export refresh."""

import argparse
import json
import os
import sys
import threading
import urllib.request
import zipfile
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from conftest import ts
from test_pipeline import FakeModel, run_audit, workspace  # noqa: F401  (workspace is a fixture)

from sovittu import review
from sovittu.analysis import results
from sovittu.cli import app as cli
from sovittu.cli import fetch as fetch_cmd
from sovittu.cli import main
from sovittu.fetch.writer import ExportWriter
from sovittu.inputs.export import ExportError, SlackExport
from sovittu.outputs import agent as agent_export
from sovittu.pipeline import model as model_mod


def fetched_zip(src, dst, about=None, *, raw=None):
    """A copy of a Slack export zip with sovittu.json added, as fetch writes it."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for n in zin.namelist():
            zout.writestr(n, zin.read(n))
        if raw is not None:
            zout.writestr("sovittu.json", raw)
        elif about is not None:
            zout.writestr("sovittu.json", json.dumps({"written_by": "sovittu fetch", **about}))
    return dst


def tty(monkeypatch, answers=None):
    """stdin is a terminal; input() gives `answers` in turn (an exception in the list is raised)."""
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    asked = []
    it = iter(answers or [])

    def fake_input(prompt=""):
        asked.append(prompt)
        a = next(it)
        if isinstance(a, BaseException):
            raise a
        return a

    monkeypatch.setattr("builtins.input", fake_input)
    return asked


# --- ExportWriter / SlackExport.fetched -----------------------------------------------


def test_writer_about_roundtrips_to_fetched(tmp_path):
    p = tmp_path / "f.zip"
    with ExportWriter(p) as w:
        w.messages("eng", [{"type": "message", "user": "U1", "ts": ts("2026-02-02T10:00"), "text": "hi"}])
        w.finish([{"id": "C1", "name": "eng"}], [], [], about={"since": "2026-02-01", "until": "2026-03-01"})
    with zipfile.ZipFile(p) as z:
        assert json.loads(z.read("sovittu.json")) == {
            "written_by": "sovittu fetch",
            "since": "2026-02-01",
            "until": "2026-03-01",
        }
    with SlackExport(p) as e:
        assert e.fetched == {"written_by": "sovittu fetch", "since": "2026-02-01", "until": "2026-03-01"}
        assert "eng" in e.channels


def test_writer_without_about_has_no_sovittu_json(tmp_path):
    p = tmp_path / "f.zip"
    with ExportWriter(p) as w:
        w.finish([], [], [])
    with zipfile.ZipFile(p) as z:
        assert "sovittu.json" not in z.namelist()


def test_plain_export_is_not_fetched(workspace):
    with SlackExport(workspace) as e:
        assert e.fetched is None


@pytest.mark.parametrize(
    "raw",
    [
        json.dumps({"since": "2026-01-01", "until": "2026-02-01"}),
        json.dumps({"written_by": "someone else"}),
        json.dumps([1, 2]),
        "null",
    ],
)
def test_sovittu_json_without_written_by_is_not_fetched(workspace, tmp_path, raw):
    z = fetched_zip(workspace, tmp_path / "x.zip", raw=raw)
    with SlackExport(z) as e:
        assert e.fetched is None


def test_corrupt_sovittu_json_is_ignored(workspace, tmp_path):
    z = fetched_zip(workspace, tmp_path / "x.zip", raw="not json")
    with SlackExport(z) as e:
        assert e.fetched is None


def test_fetched_in_a_prefixed_export(workspace, tmp_path):
    """sovittu.json beside the other files when everything sits in one top folder."""
    with zipfile.ZipFile(workspace) as zin, zipfile.ZipFile(tmp_path / "p.zip", "w") as zout:
        for n in zin.namelist():
            zout.writestr("export/" + n, zin.read(n))
        zout.writestr(
            "export/sovittu.json",
            json.dumps({"written_by": "sovittu fetch", "since": "2026-01-01", "until": "2026-06-01"}),
        )
    with SlackExport(tmp_path / "p.zip") as e:
        assert e.fetched is not None


def test_fetch_cmd_writes_the_period(tmp_path, monkeypatch):
    """Slack-only fetch (slack_api.fetch) records the period it was asked for."""
    from sovittu.fetch import slack as slack_api

    captured = {}

    class Got:
        public, private_meta, users, result = [], [], [], "r"

    monkeypatch.setattr(slack_api, "fetch_into", lambda *a, **k: Got())
    orig = ExportWriter.finish

    def spy(self, public, private, users, about=None):
        captured["about"] = about
        return orig(self, public, private, users, about)

    monkeypatch.setattr(ExportWriter, "finish", spy)
    slack_api.fetch(None, tmp_path / "o.zip", ["all"], date(2026, 1, 5), date(2026, 2, 6), None)
    assert captured["about"] == {"since": "2026-01-05", "until": "2026-02-06"}
    with SlackExport(tmp_path / "o.zip") as e:
        assert e.fetched["since"] == "2026-01-05"


# --- audit on a zip from fetch -------------------------------------------------------


def audit_args(zip_path, *extra):
    return ["audit", str(zip_path), *extra]


@pytest.fixture
def modeled(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fake = FakeModel()
    monkeypatch.setattr(model_mod, "load", lambda spec: fake)
    return fake


def settings_of(tmp_path):
    return results.resolve(tmp_path / ".sovittu" / "cache")[0]


def test_fetched_zip_reads_everything_in_the_fetched_period(workspace, tmp_path, modeled, capsys):
    z = fetched_zip(workspace, tmp_path / "f.zip", {"since": "2026-02-01", "until": "2026-03-01"})
    assert main(audit_args(z)) == 0
    out = capsys.readouterr().out
    assert "Reading everything fetched" in out
    s = settings_of(tmp_path)
    assert (s["since"], s["until"]) == ("2026-02-01", "2026-03-01")
    # eng and random both read; the March/April eng days are outside the period
    subjects = {i.cluster.first["subject"] for i in results.resolve(tmp_path / ".sovittu" / "cache")[1]}
    assert "primary database" in subjects and "dark mode" not in subjects


def test_explicit_flags_beat_the_fetched_defaults(workspace, tmp_path, modeled, capsys):
    z = fetched_zip(workspace, tmp_path / "f.zip", {"since": "2026-02-01", "until": "2026-03-01"})
    assert main(audit_args(z, "--channels", "random", "--since", "2026-01-01", "--until", "2026-12-31")) == 0
    out = capsys.readouterr().out
    assert "Reading everything fetched" not in out
    s = settings_of(tmp_path)
    assert (s["since"], s["until"]) == ("2026-01-01", "2026-12-31")
    subjects = {i.cluster.first["subject"] for i in results.resolve(tmp_path / ".sovittu" / "cache")[1]}
    assert "release cadence" not in subjects  # eng wasn't read


def test_only_one_period_flag_given_other_comes_from_the_zip(workspace, tmp_path, modeled):
    z = fetched_zip(workspace, tmp_path / "f.zip", {"since": "2026-02-01", "until": "2026-03-01"})
    assert main(audit_args(z, "--until", "2026-12-31")) == 0
    s = settings_of(tmp_path)
    assert (s["since"], s["until"]) == ("2026-02-01", "2026-12-31")


@pytest.mark.parametrize(
    "about", [{}, {"since": "nope", "until": "2026-03-01"}, {"since": "2026-02-01"}, {"since": None, "until": None}]
)
def test_bad_period_in_sovittu_json_falls_back(workspace, tmp_path, modeled, about):
    z = fetched_zip(workspace, tmp_path / "f.zip", about)
    assert main(audit_args(z)) == 0
    s = settings_of(tmp_path)
    today = date.today()
    assert (s["since"], s["until"]) == (date(today.year, 1, 1).isoformat(), today.isoformat())


def test_fetched_period_helper():
    assert cli.fetched_period({"since": "2026-02-01", "until": "2026-03-01"}) == (date(2026, 2, 1), date(2026, 3, 1))
    assert cli.fetched_period(None) is None
    assert cli.fetched_period({"since": "x", "until": "2026-03-01"}) is None
    assert cli.fetched_period({}) is None


def test_plain_export_defaults_to_this_year(workspace, tmp_path, modeled):
    assert main(audit_args(workspace, "--channels", "eng")) == 0
    s = settings_of(tmp_path)
    today = date.today()
    assert (s["since"], s["until"]) == (date(today.year, 1, 1).isoformat(), today.isoformat())


def test_plain_export_without_channels_asks_and_fails_off_a_tty(workspace, tmp_path, modeled, monkeypatch, capsys):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    from sovittu.cli import picker

    monkeypatch.setattr(picker, "available", lambda: False)
    assert main(audit_args(workspace)) == 2
    assert "pass --channels" in capsys.readouterr().err
    assert not modeled.seen


def test_fetched_zip_with_exclude(workspace, tmp_path, modeled, capsys):
    z = fetched_zip(workspace, tmp_path / "f.zip", {"since": "2026-01-01", "until": "2026-12-31"})
    assert main(audit_args(z, "--exclude", "random")) == 0
    subjects = {i.cluster.first["subject"] for i in results.resolve(tmp_path / ".sovittu" / "cache")[1]}
    assert "release cadence" in subjects


# --- confirm ----------------------------------------------------------------------------


def ns(**kw):
    return argparse.Namespace(
        **{"yes": False, "model": "local:m", "extract_model": None, "triage_model": None, "no_triage": False, **kw}
    )


def test_confirm_yes_flag_skips_the_question(monkeypatch):
    asked = tty(monkeypatch)
    assert cli.confirm(ns(yes=True)) is True
    assert asked == []


@pytest.mark.parametrize("stdin,stdout", [(False, False), (True, False), (False, True)])
def test_confirm_off_a_tty_goes_on(monkeypatch, stdin, stdout):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: stdin)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: stdout)
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("asked without a terminal"))
    assert cli.confirm(ns()) is True


@pytest.mark.parametrize(
    "answer,expected",
    [
        ("y", True),
        ("Y", True),
        ("yes", True),
        (" YES ", True),
        ("", False),
        ("n", False),
        ("no", False),
        ("yep", False),
        ("ye", False),
        ("sure", False),
    ],
)
def test_confirm_answers(monkeypatch, answer, expected):
    tty(monkeypatch, [answer])
    assert cli.confirm(ns()) is expected


def test_confirm_eof_stops(monkeypatch):
    tty(monkeypatch, [EOFError()])
    assert cli.confirm(ns()) is False


def test_confirm_prompt_names_the_model(monkeypatch):
    asked = tty(monkeypatch, ["n"])
    cli.confirm(ns(model="anthropic:claude-x", no_triage=True))
    assert "Send this to anthropic:claude-x? [y/N]" in asked[0]


def test_confirm_prompt_names_two_models(monkeypatch):
    asked = tty(monkeypatch, ["n"])
    cli.confirm(ns(model="local:x", extract_model="anthropic:claude-sonnet-5-5", no_triage=True))
    assert "Send this to anthropic:claude-sonnet-5-5 and local:x? [y/N]" in asked[0]


def test_confirm_prompt_names_three_models_with_the_default_triage(monkeypatch):
    asked = tty(monkeypatch, ["n"])
    cli.confirm(ns(model="local:x", extract_model="anthropic:claude-sonnet-5-5"))
    p = asked[0]
    for n in ("local:x", "anthropic:claude-sonnet-5-5", "anthropic:claude-haiku-5-5"):
        assert n in p
    assert p.count(" and ") == 2 and p.rstrip().endswith("[y/N]")


def test_confirm_prompt_lists_each_model_once(monkeypatch):
    asked = tty(monkeypatch, ["n"])
    cli.confirm(ns(model="local:x", extract_model="local:x", triage_model="local:x"))
    assert asked[0].count("local:x") == 1 and " and " not in asked[0]


def test_confirm_no_triage_and_local_models_name_only_local(monkeypatch):
    asked = tty(monkeypatch, ["n"])
    cli.confirm(ns(model="local:x"))
    assert "Send this to local:x? [y/N]" in asked[0]


def test_confirm_explicit_triage_model_is_named(monkeypatch):
    asked = tty(monkeypatch, ["n"])
    cli.confirm(ns(model="local:x", triage_model="local:small"))
    assert "local:x and local:small" in asked[0]


@pytest.mark.parametrize(
    "kw",
    [{"model": "???"}, {"model": "local:x", "triage_model": "bogus:y"}, {"model": "local:x", "extract_model": "nope"}],
)
def test_confirm_bad_spec_raises_before_asking(monkeypatch, kw):
    asked = tty(monkeypatch, ["y"])
    with pytest.raises(model_mod.ModelError):
        cli.confirm(ns(**kw))
    assert asked == []


def test_confirm_missing_key_raises_before_asking(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    asked = tty(monkeypatch, ["y"])
    with pytest.raises(model_mod.ModelError, match="no model set"):
        cli.confirm(ns(model=None))
    assert asked == []


def test_audit_missing_key_in_a_tty_exits_2_without_asking(workspace, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    asked = tty(monkeypatch, ["y"])
    assert main(audit_args(workspace, "--channels", "eng")) == 2
    assert asked == [] and "no model set" in capsys.readouterr().err


def test_audit_declined_sends_nothing(workspace, tmp_path, modeled, monkeypatch, capsys):
    tty(monkeypatch, ["n"])
    called = []
    monkeypatch.setattr(cli, "run_model_steps", lambda *a, **k: called.append(1) or 0)
    code = cli.audit(
        cli.build_parser().parse_args(
            audit_args(
                workspace, "--channels", "eng", "--since", "2026-01-01", "--until", "2026-12-31", "--model", "local:m"
            )
        )
    )
    assert code == 5 and not called and not modeled.seen
    out = capsys.readouterr().out
    assert "Nothing was sent" in out


def test_audit_declined_does_not_set_sent(workspace, tmp_path, modeled, monkeypatch):
    tty(monkeypatch, [""])
    monkeypatch.setattr(cli, "run_model_steps", lambda *a, **k: pytest.fail("sent"))
    a = cli.build_parser().parse_args(audit_args(workspace, "--channels", "eng", "--model", "local:m"))
    assert cli.audit(a) == 5
    assert not getattr(a, "sent", False)


def test_audit_accepted_sets_sent(workspace, tmp_path, modeled, monkeypatch):
    tty(monkeypatch, ["y"])
    a = cli.build_parser().parse_args(audit_args(workspace, "--channels", "eng", "--model", "local:m"))
    assert cli.audit(a) == 0 and a.sent is True and modeled.seen


def test_audit_yes_flag_in_a_tty(workspace, tmp_path, modeled, monkeypatch):
    asked = tty(monkeypatch)
    assert main(audit_args(workspace, "--channels", "eng", "--yes")) == 0
    assert asked == [] and modeled.seen


def test_audit_dry_run_never_asks(workspace, tmp_path, modeled, monkeypatch):
    asked = tty(monkeypatch)
    assert main(audit_args(workspace, "--channels", "eng", "--dry-run")) == 0
    assert asked == [] and not modeled.seen


# --- run ---------------------------------------------------------------------------------


def write_zip(path):
    """Replace the zip the way ExportWriter does: a new file moved into place."""
    tmp = Path(str(path) + ".new")
    tmp.write_bytes(b"zip")
    os.replace(tmp, path)


@pytest.fixture
def steps(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    calls = []
    ret = {"fetch": 0, "audit": 0, "sent": True, "review": 0, "write": True}

    def fetch(a):
        calls.append(("fetch", a))
        if ret["write"]:
            write_zip(a.out)
        return ret["fetch"]

    def audit(a):
        calls.append(("audit", a))
        a.sent = ret["sent"]
        return ret["audit"]

    def review_(a):
        calls.append(("review", a))
        return ret["review"]

    monkeypatch.setattr(cli, "fetch", fetch)
    monkeypatch.setattr(cli, "audit", audit)
    monkeypatch.setattr(cli, "review", review_)
    return calls, ret


def names(calls):
    return [c[0] for c in calls]


def test_run_order_and_namespaces(steps):
    calls, _ = steps
    rc = main(
        [
            "run",
            "--channels",
            "eng",
            "--repos",
            "a/b",
            "--linear",
            "ENG",
            "--notion",
            "all",
            "--exclude",
            "x",
            "--since",
            "2026-02-01",
            "--until",
            "2026-03-01",
            "--images",
            "--zip",
            "z.zip",
            "--out",
            "rep",
            "--model",
            "local:m",
            "--extract-model",
            "local:e",
            "--triage-model",
            "local:t",
            "--no-triage",
            "--reopen-gap",
            "3",
            "--evidence-horizon",
            "9",
            "--name",
            "Acme",
            "--done-emoji",
            "tada",
            "--yes",
            "--no-ocr",
            "--port",
            "9999",
        ]
    )
    assert rc == 0 and names(calls) == ["fetch", "audit", "review"]
    f, a, r = (c[1] for c in calls)
    assert (f.channels, f.repos, f.linear, f.notion, f.exclude) == (["eng"], ["a/b"], ["ENG"], ["all"], ["x"])
    assert (f.since, f.until, f.images, f.out, f.list) == (date(2026, 2, 1), date(2026, 3, 1), True, "z.zip", False)
    assert a.export == "z.zip" and a.channels is None and a.exclude == []
    assert a.since is None and a.until is None and not a.dry_run and not a.preview
    assert (a.model, a.extract_model, a.triage_model, a.no_triage) == ("local:m", "local:e", "local:t", True)
    assert (a.reopen_gap, a.evidence_horizon, a.name, a.done_emoji) == (3, 9, "Acme", ["tada"])
    assert (a.yes, a.out, a.no_ocr) == (True, "rep", True)
    assert r.port == 9999 and r.out == "rep" and r.no_open is False


def test_run_defaults(steps):
    calls, _ = steps
    assert main(["run"]) == 0
    f, a, r = (c[1] for c in calls)
    assert f.out == "sovittu-export.zip" and a.export == "sovittu-export.zip" and a.out == "sovittu-report"
    assert r.port == 7337 and a.yes is False


def test_run_partial_fetch_still_continues(steps):
    calls, ret = steps
    ret["fetch"] = 1
    assert main(["run"]) == 0
    assert names(calls) == ["fetch", "audit", "review"]


@pytest.mark.parametrize("code", [2, 3, 130])
def test_run_stops_on_other_fetch_failures(steps, code):
    calls, ret = steps
    ret["fetch"] = code
    assert main(["run"]) == code
    assert names(calls) == ["fetch"]


def test_run_no_review(steps):
    calls, _ = steps
    assert main(["run", "--no-review"]) == 0
    assert names(calls) == ["fetch", "audit"]


def test_run_skips_review_when_nothing_was_sent(steps):
    calls, ret = steps
    ret["sent"] = False
    assert main(["run"]) == 0
    assert names(calls) == ["fetch", "audit"]


@pytest.mark.parametrize("code", [2, 4, 5])
def test_run_audit_failure_stops_and_returns_its_code(steps, code):
    calls, ret = steps
    ret["audit"] = code
    assert main(["run"]) == code
    assert names(calls) == ["fetch", "audit"]


def test_run_returns_review_code(steps):
    _, ret = steps
    ret["review"] = 5
    assert main(["run"]) == 5


@pytest.mark.parametrize("fetch_code", [0, 1])
@pytest.mark.parametrize("existing", [False, True])
def test_run_does_not_audit_when_fetch_wrote_nothing(steps, fetch_code, existing, capsys):
    """No terminal for the picker (returns 0) or the picker cancelled (returns 1): no new zip, so no audit,
    even when an older zip is sitting at the path."""
    calls, ret = steps
    ret["fetch"], ret["write"] = fetch_code, False
    if existing:
        Path("sovittu-export.zip").write_bytes(b"old")
    assert main(["run"]) == 1
    assert names(calls) == ["fetch"]
    assert "Nothing new was fetched, so nothing is audited." in capsys.readouterr().err


@pytest.mark.parametrize("fetch_code", [0, 1])
def test_run_audits_when_fetch_replaced_an_old_zip(steps, fetch_code):
    calls, ret = steps
    ret["fetch"] = fetch_code
    Path("sovittu-export.zip").write_bytes(b"old")
    assert main(["run"]) == 0
    assert names(calls) == ["fetch", "audit", "review"]


def test_run_stale_check_follows_the_zip_option(steps):
    calls, ret = steps
    ret["write"] = False
    Path("elsewhere.zip").write_bytes(b"x")
    assert main(["run", "--zip", "elsewhere.zip"]) == 1
    assert names(calls) == ["fetch"]


def test_run_real_fetch_cmd_with_no_picker_and_no_flags_audits_nothing(tmp_path, monkeypatch, capsys):
    """fetch_cmd.run returning 0 without writing (as it does with no terminal): run stops before audit."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(fetch_cmd, "run", lambda args, home: 0)
    monkeypatch.setattr(cli, "audit", lambda a: pytest.fail("audited"))
    assert main(["run"]) == 1
    assert "Nothing new was fetched" in capsys.readouterr().err


def test_run_picker_cancelled_audits_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sovittu-export.zip").write_bytes(b"old")
    monkeypatch.setattr(fetch_cmd, "run", lambda args, home: (print("  Nothing fetched."), 1)[1])
    monkeypatch.setattr(cli, "audit", lambda a: pytest.fail("audited"))
    assert main(["run"]) == 1
    assert "Nothing new was fetched" in capsys.readouterr().err


def test_run_fetch_error_is_reported(monkeypatch, capsys):
    def boom(a):
        raise ExportError("no token")

    monkeypatch.setattr(cli, "fetch", boom)
    monkeypatch.setattr(cli, "audit", lambda a: pytest.fail("audited"))
    assert main(["run"]) == 2
    assert "no token" in capsys.readouterr().err


def test_run_through_fetch_cmd_to_audit(workspace, tmp_path, modeled, monkeypatch, capsys):
    """fetch_cmd.run stubbed to write a zip with the period; audit then reads it all, review follows."""
    reviewed = []

    def fake_fetch(args, home):
        assert args.out == "got.zip"
        fetched_zip(workspace, tmp_path / args.out, {"since": args.since.isoformat(), "until": args.until.isoformat()})
        return 0

    monkeypatch.setattr(fetch_cmd, "run", fake_fetch)
    monkeypatch.setattr(cli, "review", lambda a: reviewed.append(a) or 0)
    tty(monkeypatch, ["yes"])
    assert (
        main(
            [
                "run",
                "--model",
                "local:m",
                "--channels",
                "eng",
                "--since",
                "2026-02-01",
                "--until",
                "2026-03-01",
                "--zip",
                "got.zip",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Reading everything fetched" in out and reviewed
    s = settings_of(tmp_path)
    assert (s["since"], s["until"]) == ("2026-02-01", "2026-03-01")


def test_run_declined_in_a_tty_never_reaches_review(workspace, tmp_path, modeled, monkeypatch, capsys):
    monkeypatch.setattr(
        fetch_cmd,
        "run",
        lambda args, home: (
            fetched_zip(workspace, tmp_path / args.out, {"since": "2026-01-01", "until": "2026-12-31"}) and 0
        ),
    )
    monkeypatch.setattr(cli, "review", lambda a: pytest.fail("reviewed"))
    tty(monkeypatch, ["n"])
    assert main(["run", "--model", "local:m"]) == 5
    assert not modeled.seen and "Nothing was sent" in capsys.readouterr().out


# --- agent export refresh ----------------------------------------------------------------


@pytest.fixture
def audited(workspace, tmp_path, monkeypatch, capsys):
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    capsys.readouterr()
    cache = tmp_path / ".sovittu" / "cache"
    return cache, tmp_path


def exported_ids(d):
    return {p.stem for p in (d / "items").glob("*.md")}


def test_export_remembers_its_settings(audited):
    cache, tmp_path = audited
    d = tmp_path / "agent"
    assert main(["export", "--out", str(d), "--names", "--confirmed-only"]) == 0
    assert json.loads((cache / "export.json").read_text()) == {
        "out": str(d.resolve()),
        "names": True,
        "confirmed_only": True,
    }


def test_refresh_without_settings_is_none(audited):
    cache, _ = audited
    assert agent_export.refresh(cache) is None


def test_refresh_returns_the_folder_and_rewrites_it(audited):
    cache, tmp_path = audited
    d = tmp_path / "agent"
    main(["export", "--out", str(d)])
    victim = d / "open.md"
    victim.write_text("stale")
    assert agent_export.refresh(cache) == d.resolve()
    assert victim.read_text() != "stale"


def test_refresh_after_marker_removed_leaves_folder_alone(audited):
    cache, tmp_path = audited
    d = tmp_path / "agent"
    main(["export", "--out", str(d)])
    (d / agent_export.MARKER).unlink()
    (d / "open.md").write_text("mine")
    assert agent_export.refresh(cache) is None
    assert (d / "open.md").read_text() == "mine"


def test_refresh_after_folder_deleted_does_not_recreate(audited):
    import shutil

    cache, tmp_path = audited
    d = tmp_path / "agent"
    main(["export", "--out", str(d)])
    shutil.rmtree(d)
    assert agent_export.refresh(cache) is None
    assert not d.exists()


@pytest.mark.parametrize("raw", ["not json", "[]", '{"out": 3}', '{"names": true}', "null"])
def test_refresh_with_broken_settings_is_none(audited, raw):
    cache, _ = audited
    (cache / "export.json").write_text(raw)
    assert agent_export.refresh(cache) is None


def test_refresh_raises_when_the_export_cannot_be_written(audited, monkeypatch):
    cache, tmp_path = audited
    d = tmp_path / "agent"
    main(["export", "--out", str(d)])

    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(agent_export, "export", boom)
    with pytest.raises(agent_export.RefreshError, match="disk full"):
        agent_export.refresh(cache)


def test_refresh_raises_on_an_export_dir_error(audited, monkeypatch):
    cache, tmp_path = audited
    main(["export", "--out", str(tmp_path / "agent")])

    def boom(*a, **k):
        raise agent_export.ExportDirError("not ours")

    monkeypatch.setattr(agent_export, "export", boom)
    with pytest.raises(agent_export.RefreshError):
        agent_export.refresh(cache)


def test_audit_warns_when_the_export_cannot_be_refreshed(workspace, tmp_path, monkeypatch, capsys):
    fake = FakeModel()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    main(["export", "--out", str(tmp_path / "agent")])
    monkeypatch.setattr(agent_export, "export", lambda *a, **k: (_ for _ in ()).throw(OSError("read-only")))
    capsys.readouterr()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    cap = capsys.readouterr()
    assert "Warning: the agent export couldn't be refreshed" in cap.err and "read-only" in cap.err
    assert "Agent export refreshed" not in cap.out
    assert "decisions" in cap.out  # the rest of the audit still finished


def test_audit_warns_on_any_exception_from_refresh(workspace, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(agent_export, "refresh", lambda cache: (_ for _ in ()).throw(RuntimeError("odd")))
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    assert "couldn't be refreshed (odd)" in capsys.readouterr().err


def test_review_helper_warns_instead_of_raising(audited, monkeypatch, capsys):
    cache, tmp_path = audited
    main(["export", "--out", str(tmp_path / "agent")])
    monkeypatch.setattr(agent_export, "export", lambda *a, **k: (_ for _ in ()).throw(OSError("full")))
    review._refresh_export(cache)
    assert "Warning: the agent export couldn't be refreshed" in capsys.readouterr().err


def test_serve_end_survives_a_failed_refresh(audited, monkeypatch, capsys):
    cache, tmp_path = audited
    main(["export", "--out", str(tmp_path / "agent")])
    monkeypatch.setattr(agent_export, "export", lambda *a, **k: (_ for _ in ()).throw(OSError("full")))
    monkeypatch.setattr(
        ThreadingHTTPServer, "serve_forever", lambda self, *a, **k: (_ for _ in ()).throw(KeyboardInterrupt)
    )
    review.serve(cache, tmp_path / "out", 0, False)
    cap = capsys.readouterr()
    assert "couldn't be refreshed" in cap.err and "Report:" in cap.out


def test_build_endpoint_survives_a_failed_refresh(audited, monkeypatch):
    cache, tmp_path = audited
    main(["export", "--out", str(tmp_path / "agent")])
    monkeypatch.setattr(agent_export, "export", lambda *a, **k: (_ for _ in ()).throw(OSError("full")))
    assert _post_build(cache, tmp_path, monkeypatch).get("report")


def test_refresh_keeps_names_and_confirmed_only(audited):
    cache, tmp_path = audited
    d = tmp_path / "agent"
    main(["export", "--out", str(d), "--confirmed-only"])
    assert exported_ids(d) == set()  # nothing confirmed yet
    review.apply(cache, {"action": "confirm_pending"})
    assert agent_export.refresh(cache) == d.resolve()
    assert len(exported_ids(d)) == 4


def test_failed_export_does_not_overwrite_remembered_settings(audited):
    cache, tmp_path = audited
    d = tmp_path / "agent"
    main(["export", "--out", str(d)])
    other = tmp_path / "occupied"
    other.mkdir()
    (other / "x.txt").write_text("not ours")
    assert main(["export", "--out", str(other)]) == 2
    assert json.loads((cache / "export.json").read_text())["out"] == str(d.resolve())


def test_audit_refreshes_the_export_and_says_so(workspace, tmp_path, monkeypatch, capsys):
    fake = FakeModel()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    d = tmp_path / "agent"
    assert main(["export", "--out", str(d)]) == 0
    (d / "items.jsonl").write_text("")
    capsys.readouterr()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    assert "Agent export refreshed" in capsys.readouterr().out
    assert (d / "items.jsonl").read_text() != ""


def test_audit_without_an_export_prints_no_refresh(workspace, tmp_path, monkeypatch, capsys):
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    assert "Agent export refreshed" not in capsys.readouterr().out


def test_second_audit_with_new_channels_updates_the_export(workspace, tmp_path, monkeypatch, capsys):
    """End to end: audit one channel, export, audit more; the export folder gains the items."""
    monkeypatch.chdir(tmp_path)
    fake = FakeModel()
    monkeypatch.setattr(model_mod, "load", lambda spec: fake)
    base = ["audit", str(workspace), "--since", "2026-01-01", "--until", "2026-12-31"]
    assert main([*base, "--channels", "random"]) == 0
    d = tmp_path / "agent"
    assert main(["export", "--out", str(d)]) == 0
    before = exported_ids(d)
    assert main([*base, "--channels", "eng,random"]) == 0
    after = exported_ids(d)
    assert len(before) == 1 and len(after) == 4  # ids follow the cluster, so compare the count


def _post_build(cache, tmp_path, monkeypatch):
    """Start review.serve on a free port and POST /api/build; returns the JSON answer."""
    import time

    servers = []
    real = ThreadingHTTPServer.__init__

    def capture(self, *a, **k):
        real(self, *a, **k)
        servers.append(self)

    monkeypatch.setattr(ThreadingHTTPServer, "__init__", capture)
    monkeypatch.setattr(review.secrets, "token_urlsafe", lambda n: "tok")
    th = threading.Thread(target=review.serve, args=(cache, tmp_path / "out", 0, False), daemon=True)
    th.start()
    for _ in range(500):
        if servers:
            break
        time.sleep(0.01)
    port = servers[0].server_address[1]
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/build", data=b"{}")
    req.add_header("X-Sovittu-Token", "tok")
    req.add_header("Content-Type", "application/json")
    try:
        return json.loads(urllib.request.urlopen(req).read())
    finally:
        servers[0].shutdown()
        th.join(5)


def test_rejecting_then_build_refreshes_the_export(audited, monkeypatch):
    """review's /api/build rebuilds the report and the agent files: a rejected item's file goes."""
    cache, tmp_path = audited
    d = tmp_path / "agent"
    assert main(["export", "--out", str(d)]) == 0
    ids = exported_ids(d)
    victim = sorted(ids)[0]
    review.apply(cache, {"action": "reject", "ids": [victim]})
    assert victim in exported_ids(d)  # apply alone doesn't rebuild

    assert _post_build(cache, tmp_path, monkeypatch).get("report")
    assert victim not in exported_ids(d)
    assert exported_ids(d) == ids - {victim}
    assert victim not in {json.loads(x)["id"] for x in (d / "items.jsonl").read_text().splitlines()}


def test_serve_end_rebuild_refreshes_the_export(audited, monkeypatch):
    """Ctrl+C path: when serve_forever ends, the report and the agent files are rebuilt."""
    cache, tmp_path = audited
    d = tmp_path / "agent"
    main(["export", "--out", str(d)])
    victim = sorted(exported_ids(d))[0]
    review.apply(cache, {"action": "reject", "ids": [victim]})

    def interrupted(self, *a, **k):
        raise KeyboardInterrupt

    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", interrupted)
    review.serve(cache, tmp_path / "out", 0, False)
    assert victim not in exported_ids(d)
