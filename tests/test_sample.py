"""`sovittu sample`: Larkspur, shipped with Sovittu, opened without a model."""

import json
import os
import zipfile
from pathlib import Path

import pytest
from conftest import page_data

from bench import sample as bench_sample
from bench import scenario
from sovittu import sample
from sovittu.cli import app as cli
from sovittu.cli.app import main


def test_shipped_export_is_the_scenario_with_its_follow_ups(tmp_path):
    """Changing the scenario or the follow-ups means running `python -m bench.sample` again."""
    zp = tmp_path / "x.zip"
    scenario.build(zp, bench_sample.conversations())
    with zipfile.ZipFile(zp) as z:
        built = {n: json.loads(z.read(n)) for n in z.namelist()}
    shipped = {
        f.relative_to(sample.EXPORT).as_posix(): json.loads(f.read_text()) for f in sample.EXPORT.rglob("*.json")
    }
    assert built == shipped


def test_shipped_results_are_of_the_shipped_export():
    rows = (sample.RESULTS / "units.jsonl").read_text().splitlines()
    assert len(rows) == len(bench_sample.conversations())
    settings = json.loads((sample.RESULTS / "results.json").read_text())["settings"]
    assert settings["sample"] is True and settings["name"] == sample.NAME
    assert (settings["since"], settings["until"]) == (sample.SINCE, sample.UNTIL)
    assert sorted(settings["channels"]) == sorted(name for _, name in scenario.CHANNELS)


def test_sample_opens_without_a_model(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SOVITTU_HOME", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    reviewed = []
    monkeypatch.setattr(cli, "review", lambda a: reviewed.append((a, os.environ["SOVITTU_HOME"])) or 0)
    assert main(["sample"]) == 0
    report = page_data(tmp_path / "sovittu-sample" / "index.html")[0]
    assert report["workspace"] == {"name": "Larkspur", "sample": True}
    assert report["decisions"] and report["commitments"]
    # Its own home: a real audit's cache and key are never touched.
    assert (tmp_path / ".sovittu" / "sample" / "cache" / "results.json").exists()
    assert not (tmp_path / ".sovittu" / "cache").exists() and not (tmp_path / ".sovittu" / "key").exists()
    assert (tmp_path / ".sovittu" / ".gitignore").exists()
    [(a, home)] = reviewed
    assert home == str(Path(".sovittu") / "sample") and a.out == "sovittu-sample"
    assert "SOVITTU_HOME" not in os.environ


def test_sample_starts_fresh_each_time(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SOVITTU_HOME", raising=False)
    assert main(["sample", "--no-review"]) == 0
    stale = tmp_path / ".sovittu" / "sample" / "cache" / "review.json"
    stale.write_text("{}")
    assert main(["sample", "--no-review", "--out", "elsewhere"]) == 0
    assert not stale.exists() and (tmp_path / "elsewhere" / "index.html").exists()


@pytest.mark.parametrize("sent", [True, False])
def test_live_audits_the_sample_in_its_own_home(monkeypatch, tmp_path, sent):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOVITTU_HOME", "mine")
    calls = []

    def audit(a):
        calls.append(("audit", a, os.environ["SOVITTU_HOME"]))
        a.sent = sent
        return 0

    monkeypatch.setattr(cli, "audit", audit)
    monkeypatch.setattr(cli, "review", lambda a: calls.append(("review", a, os.environ["SOVITTU_HOME"])) or 0)
    (tmp_path / "mine" / "sample" / "cache").mkdir(parents=True)
    (tmp_path / "mine" / "sample" / "cache" / "labels.json").write_text("{}")  # a live run asks again
    assert main(["sample", "--live", "--model", "local:m", "--yes"]) == 0
    assert [c[0] for c in calls] == (["audit", "review"] if sent else ["audit"])
    _, a, home = calls[0]
    assert home == str(Path("mine") / "sample") and all(c[2] == home for c in calls)
    assert (a.channels, a.name, a.sample, a.model, a.yes) == (["all"], "Larkspur", True, "local:m", True)
    assert (a.since.isoformat(), a.until.isoformat()) == (sample.SINCE, sample.UNTIL)
    assert zipfile.is_zipfile(a.export) and not (tmp_path / "mine" / "sample" / "cache").exists()
    assert os.environ["SOVITTU_HOME"] == "mine"


def test_sample_export_passes_the_leak_check(monkeypatch, tmp_path, capsys):
    """A --live run must not stop at the leak check: every name in it is pseudonymized."""
    monkeypatch.setenv("SOVITTU_HOME", str(tmp_path / "home"))
    zp = sample.write_export(tmp_path / "larkspur.zip")
    argv = ["audit", str(zp), "--channels", "all", "--since", sample.SINCE, "--until", sample.UNTIL, "--dry-run"]
    assert main([*argv, "--model", "local:m"]) == 0
    assert "Leak check: clean" in capsys.readouterr().out
