"""`sovittu export`: the decisions as files for a coding agent."""

import json
import re
import stat

import pytest
from test_pipeline import FakeModel, run_audit, workspace  # noqa: F401  (workspace is a fixture)

from sovittu import review
from sovittu.analysis import results
from sovittu.cli import main
from sovittu.outputs import agent as agent_export

NAMES = ("Sarah", "Will", "Kim", "Lee", "Bloom")


@pytest.fixture
def audited(workspace, tmp_path, monkeypatch, capsys):
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    capsys.readouterr()
    cache = tmp_path / ".sovittu" / "cache"
    _, items = results.resolve(cache, unreviewed=True)
    by = {i.cluster.first["subject"]: i for i in items}
    return cache, by, tmp_path


def do_export(tmp_path, *extra, out="agent"):
    d = tmp_path / out
    assert main(["export", "--out", str(d), *extra]) == 0
    return d


def records(d):
    return [json.loads(line) for line in (d / "items.jsonl").read_text().splitlines()]


def line_for(path, id_):
    return next(ln for ln in path.read_text().splitlines() if ln.startswith(f"- {id_} "))


def all_text(d):
    return "\n".join(p.read_text() for p in sorted(d.rglob("*")) if p.is_file())


def test_layout_and_permissions(audited):
    _cache, by, tmp_path = audited
    d = do_export(tmp_path)
    assert (d / "AGENTS.md").is_file() and (d / "open.md").is_file()
    assert list((d / "areas").glob("*.md"))
    recs = records(d)
    assert len(recs) == len(by) == 4
    assert {p.stem for p in (d / "items").glob("*.md")} == {i.id for i in by.values()} == {r["id"] for r in recs}
    assert stat.S_IMODE(d.stat().st_mode) == 0o700


def test_now_is_latest_stating_candidate(audited):
    _, by, tmp_path = audited
    d = do_export(tmp_path)
    r = {x["id"]: x for x in records(d)}[by["primary database"].id]
    assert r["now"] == "Postgres stays the primary database"  # the later "questions" doesn't replace it
    assert [h["stance"] for h in r["history"]] == ["new", "restates", "questions"]
    assert [h["said"] for h in r["history"]] == [
        "Use Postgres as the primary database",
        "Postgres stays the primary database",
        "Reconsider Postgres; maybe DynamoDB",
    ]
    dates = [h["date"] for h in r["history"]]
    assert dates == sorted(dates)
    assert r["since"] == "2026-02-20" and r["first"] == "2026-02-02"
    detail = (d / "items" / f"{r['id']}.md").read_text()
    assert "**Now:** Postgres stays the primary database" in detail
    hist = detail[detail.index("## History") :]
    assert hist.index("Use Postgres") < hist.index("stays the primary") < hist.index("Reconsider Postgres")


def test_states_and_open_md(audited):
    _, by, tmp_path = audited
    d = do_export(tmp_path)
    r = {x["id"]: x for x in records(d)}
    db, cad, dark, run = (r[by[s].id] for s in ("primary database", "release cadence", "dark mode", "incident runbook"))
    assert db["state"] == "open" and db["reopened"] == 1
    assert cad["state"] == "settled"
    assert run["state"] == "overdue" and run["due"] == "2026-03-01"
    openmd = (d / "open.md").read_text()
    assert db["id"] in openmd and run["id"] in openmd
    assert cad["id"] not in openmd and dark["id"] not in openmd
    assert openmd.startswith("# Not settled (2)")


def test_evidence_tags(audited):
    _, by, tmp_path = audited
    d = do_export(tmp_path)
    r = {x["id"]: x for x in records(d)}
    db, dark, cad = (r[by[s].id] for s in ("primary database", "dark mode", "release cadence"))
    assert db["proof"] == "done" and dark["proof"] == "reversed" and "evidence" not in db
    topics = sorted((d / "areas").glob("*.md"))

    def tags(i):
        for t in topics:
            for ln in t.read_text().splitlines():
                if ln.startswith(f"- {i['id']} "):
                    return ln
        return None

    assert "carried out" in tags(db) and "reopened 1x" in tags(db)
    assert "· reversed ·" in tags(dark)
    assert "evidence:" not in tags(cad)
    assert any(e["url"] == "https://github.com/acme/api/pull/42" and e["sign"] == "for" for e in db["evidence_items"])
    assert any(e["sign"] == "against" for e in dark["evidence_items"])
    detail = (d / "items" / f"{dark['id']}.md").read_text()
    assert "against" in detail and "Status: reversed" in detail


def test_commitment_with_contrary_evidence_is_dropped(audited):
    # the shipped data has no contrary commitment, so edit the record path through the state rule
    from sovittu.outputs import agent as agent_export

    _cache, by, _ = audited
    i = by["incident runbook"]
    i.proof_status = "reversed"
    assert agent_export._state(i, set()) == "dropped"
    i.proof_status = "done"
    assert agent_export._state(i, set()) == "done"


def test_no_people_by_default(audited):
    _cache, _by, tmp_path = audited
    d = do_export(tmp_path)
    text = all_text(d)
    assert not re.search(r"P-[0-9a-f?]{2,}", text)
    for n in NAMES:
        assert n not in text, n
    assert "sarah@acme.test" not in text


def test_names_flag_leaves_no_raw_pseudonyms(audited):
    cache, _by, tmp_path = audited
    # put a pseudonym into the scripted statement path via the private people map
    private = json.loads((cache / "private.json").read_text())
    assert private.get("people")
    pseud, name = next(iter(private["people"].items()))
    from sovittu.outputs import agent as agent_export

    p = agent_export._People(private, names=True)
    assert p(f"{pseud} agreed") == f"{name} agreed"
    assert agent_export._People(private, names=False)(f"{pseud} agreed") == "a teammate agreed"
    d = do_export(tmp_path, "--names")
    assert not re.search(r"P-[0-9a-f?]{2,}", all_text(d))


def test_reject_and_confirm(audited):
    cache, by, tmp_path = audited
    db, cad = by["primary database"], by["release cadence"]
    review.apply(cache, {"action": "reject", "ids": [db.id]})
    review.apply(cache, {"action": "confirm", "ids": [cad.id]})
    d = do_export(tmp_path)
    r = {x["id"]: x for x in records(d)}
    assert db.id not in r and len(r) == 3
    assert not (d / "items" / f"{db.id}.md").exists()
    assert db.id not in all_text(d)
    assert r[cad.id]["reviewed"] is True
    assert all(not x["reviewed"] for k, x in r.items() if k != cad.id)
    topic = next(t for t in (d / "areas").glob("*.md") if cad.id in t.read_text())
    assert "unreviewed" not in line_for(topic, cad.id)
    other = by["dark mode"].id
    topic = next(t for t in (d / "areas").glob("*.md") if other in t.read_text())
    assert "unreviewed" in line_for(topic, other)
    assert "not reviewed by the team yet" not in (d / "items" / f"{cad.id}.md").read_text()
    assert "not reviewed by the team yet" in (d / "items" / f"{other}.md").read_text()


def test_confirmed_only(audited):
    cache, by, tmp_path = audited
    cad = by["release cadence"]
    review.apply(cache, {"action": "confirm", "ids": [cad.id]})
    d = do_export(tmp_path, "--confirmed-only")
    assert [r["id"] for r in records(d)] == [cad.id]
    assert [p.stem for p in (d / "items").glob("*.md")] == [cad.id]
    assert "unreviewed" not in "".join(p.read_text() for p in d.rglob("*") if p.is_file() and p.name != "AGENTS.md")
    assert "confirmed by the team or marked unreviewed" not in (d / "AGENTS.md").read_text()


def test_rerun_removes_stale_items(audited):
    cache, by, tmp_path = audited
    d = do_export(tmp_path)
    dark = by["dark mode"]
    assert (d / "items" / f"{dark.id}.md").exists()
    review.apply(cache, {"action": "reject", "ids": [dark.id]})
    do_export(tmp_path)
    assert not (d / "items" / f"{dark.id}.md").exists()
    assert len(list((d / "items").glob("*.md"))) == 3 == len(records(d))
    assert dark.id not in all_text(d)
    # a topic that disappears loses its file too
    review.apply(cache, {"action": "reject", "ids": [i.id for i in by.values()]})
    do_export(tmp_path)
    assert not list((d / "areas").glob("*.md")) and not list((d / "items").glob("*.md"))
    assert records(d) == []


def test_export_before_audit_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["export", "--out", str(tmp_path / "x")]) == 2
    assert "sovittu audit" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()


def test_agents_md_table_matches_records(audited):
    _, _by, tmp_path = audited
    d = do_export(tmp_path)
    recs = records(d)
    guide = (d / "AGENTS.md").read_text()
    rows = re.findall(r"^\| (.+?) \| (areas/[^ ]+\.md) \| (\d+) \| (\d+) \| (\d+) \|$", guide, re.M)
    files = {f"areas/{p.name}" for p in (d / "areas").glob("*.md")}
    assert {r[1] for r in rows} == files and files
    for topic, path, dec, com, q in rows:
        mine = [r for r in recs if r["area"] == topic]
        assert (d / path).is_file()
        assert int(dec) == sum(r["type"] == "decision" for r in mine)
        assert int(com) == sum(r["type"] == "commitment" for r in mine)
        assert int(q) == sum(r["type"] == "question" and r["state"] == "open" for r in mine)
        body = (d / path).read_text()
        assert sum(1 for r in mine if f"- {r['id']} " in body) == len(mine)
    assert sum(int(r[2]) + int(r[3]) for r in rows) == len(recs)
    assert "3 decisions (1 open, 2 settled)" in guide and "1 commitment (1 overdue)" in guide


# Review fixes ------------------------------------------------------------------


def test_pseudonym_regex_leaves_lookalikes_alone():
    """Ticket keys and priority labels are not pseudonyms."""
    person = agent_export._People({"people": {"P-3fa1": "Sarah Lee"}}, names=False)
    assert (
        person("Fix APP-1234 before the P-1 incident; see SP-2048")
        == "Fix APP-1234 before the P-1 incident; see SP-2048"
    )
    assert person("P-3fa1 owns it, with P-? and P-3fa1b2") == "a teammate owns it, with a teammate and a teammate"


def test_slugs_are_unique_and_keep_any_script():
    s = agent_export._slugs(["C++", "C#", "価格", "API v2", "api/v2", ""])
    assert len(set(s.values())) == 6
    assert s["価格"] == "価格" and all("/" not in v and ".." not in v for v in s.values())


def test_export_refuses_a_folder_it_did_not_write(audited, capsys):
    _cache, _, tmp = audited
    repo = tmp / "repo"
    (repo / "items").mkdir(parents=True)
    (repo / "items" / "model.py").write_text("keep me")
    (repo / "AGENTS.md").write_text("mine")
    assert main(["export", "--out", str(repo)]) == 2
    assert "wasn't written by `sovittu export`" in capsys.readouterr().err
    assert (repo / "items" / "model.py").read_text() == "keep me" and (repo / "AGENTS.md").read_text() == "mine"
    # Its own folder can be written again.
    out = tmp / "agent"
    assert main(["export", "--out", str(out)]) == 0 and main(["export", "--out", str(out)]) == 0
    assert (out / agent_export.MARKER).exists()


def test_channel_names_and_links_name_no_one_by_default(audited):
    """Without --names, channel names are those the model saw, and links come only
    from text whose pseudonymized copy has them unchanged."""
    cache, _, _tmp = audited
    from sovittu.analysis import results

    _settings, _items = results.resolve(cache, unreviewed=True)
    by_unit = results._memo["by_unit"]
    uid = next(iter(by_unit))
    private = {"channels": {uid: "sarah-onboarding"}, "text": {}, "people": {"P-3fa1": "Sarah"}}
    by_unit = {
        uid: {
            **by_unit[uid],
            "channel": "P-3fa1-onboarding",
            "messages": [{"ts": "1.0", "text": "see github.com/P-3fa1/x"}],
        }
    }
    ctx = agent_export._Context(private, by_unit, False, set(), set())
    assert "sarah" not in ctx.where(uid, "").casefold() and "a teammate" in ctx.where(uid, "")
    assert ctx.url("https://github.com/sarahlee/x/pull/1", {"unit": uid, "ts": "1.0"}) == ""
    named = agent_export._Context(private, by_unit, True, set(), set())
    assert named.where(uid, "") == "#sarah-onboarding"
