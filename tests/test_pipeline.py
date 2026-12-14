"""The whole pipeline on a synthetic workspace, with a scripted model."""

import json
import re

import pytest
from conftest import make_export, page_data, ts

from sovittu.cli import main
from sovittu.pipeline import model as model_mod
from sovittu.pipeline.classify import STATUS

# message text → what the scripted model "finds" there
SCRIPT = {
    "let's go with Postgres": {
        "type": "decision",
        "subject": "primary database",
        "statement": "Use Postgres as the primary database",
        "scope": "backend",
        "systems": ["Postgres"],
        "stance": "new",
    },
    "as we decided, Postgres": {
        "type": "decision",
        "subject": "primary database",
        "statement": "Postgres stays the primary database",
        "scope": "backend",
        "systems": ["Postgres"],
        "stance": "restates",
    },
    "should we reconsider Postgres": {
        "type": "decision",
        "subject": "primary database",
        "statement": "Reconsider Postgres; maybe DynamoDB",
        "scope": "backend",
        "systems": ["Postgres", "DynamoDB"],
        "stance": "questions",
    },
    "weekly releases from now on": {
        "type": "decision",
        "subject": "release cadence",
        "statement": "Release weekly",
        "scope": "whole company",
        "systems": [],
        "stance": "new",
    },
    "dark mode is in": {
        "type": "decision",
        "subject": "dark mode",
        "statement": "Ship dark mode in the app",
        "scope": "mobile app",
        "systems": ["DarkMode"],
        "stance": "new",
    },
    "I'll write the runbook by": {
        "type": "commitment",
        "subject": "incident runbook",
        "statement": "Write the incident runbook",
        "scope": "ops",
        "systems": [],
        "stance": "new",
        "debtor": "",
        "creditor": "team",
        "owed": "incident runbook",
        "due": "2026-03-01",
    },
}


class FakeModel:
    name = "fake:scripted"

    def __init__(self):
        self.usage = model_mod.Usage()
        self.seen = []

    def complete_json(self, system, user, schema, max_tokens=8000):
        self.seen.append(user)
        self.usage.calls += 1
        if "relation" in schema["properties"]:
            return {"relation": "different"}
        if "labels" in schema["properties"]:  # every item is a change, proof would be in Slack
            return {
                "labels": [
                    {
                        "item": int(n),
                        "area": "engineering",
                        "kind": "change",
                        "proof": "slack",
                        "tool": "",
                        "title": "Short title",
                        "line": "A short line.",
                        "real": True,
                    }
                    for n in re.findall(r"^\[(\d+)\] ", user, re.M)
                ]
            }
        if "verdicts" in schema["properties"]:  # evidence: judged by what the item says
            out = []
            for m in re.finditer(r"^\[(D\d+\.\d+)\] (.*)$", user, re.M):
                v = "done" if "pull/42" in m[2] else "reversed" if "reverted" in m[2] else "unrelated"
                out.append({"item": m[1], "verdict": v, "why": ""})
            self.verdict_calls = getattr(self, "verdict_calls", 0) + 1
            return {"verdicts": out}
        out = []
        conv = 1
        for line in user.splitlines():
            h = re.match(r"### Conversation (\d+)", line)
            if h:
                conv = int(h[1])
                continue
            m = re.match(r"\[(m\d+)\] (P-[0-9a-f?]+|bot:\S+|unknown)[^:]*: (.*)", line)
            if not m:
                continue
            for cue, c in SCRIPT.items():
                if cue in m[3]:
                    made_by = m[2] if m[2].startswith("P-") else ""
                    out.append(
                        {
                            "conversation": conv,
                            "confidence": "high",
                            "made_by": made_by,
                            "debtor": c.get("debtor", made_by) or made_by,
                            "creditor": c.get("creditor", ""),
                            "owed": c.get("owed", ""),
                            "due": c.get("due", ""),
                            "sources": [m[1], "999.0"],
                            **{k: c[k] for k in ("type", "subject", "statement", "scope", "systems", "stance")},
                        }
                    )
        return {"candidates": out}


def msg(user, iso, text, **kw):
    return {"type": "message", "user": user, "ts": ts(iso), "text": text, **kw}


@pytest.fixture
def workspace(tmp_path):
    t = ts("2026-02-02T10:00")
    files = {
        "eng/2026-02-02.json": [
            msg("U1", "2026-02-02T10:00", "Which database? let's go with Postgres", thread_ts=t),
            msg("U2", "2026-02-02T10:05", "agreed", thread_ts=t),
            msg("U2", "2026-02-05T09:00", "migration PR https://github.com/acme/api/pull/42 for Postgres", thread_ts=t),
        ],
        "eng/2026-02-10.json": [
            msg("U1", "2026-02-10T10:00", "weekly releases from now on"),
            msg("U2", "2026-02-10T10:01", "I'll write the runbook by March 1"),
        ],
        "random/2026-02-20.json": [msg("U3", "2026-02-20T10:00", "as we decided, Postgres it is")],
        "eng/2026-03-25.json": [msg("U2", "2026-03-25T10:00", "should we reconsider Postgres? Sarah thinks DynamoDB")],
        "eng/2026-04-01.json": [msg("U1", "2026-04-01T10:00", "dark mode is in, Will")],
        "eng/2026-04-20.json": [msg("U3", "2026-04-20T10:00", "we reverted DarkMode, too buggy")],
    }
    return make_export(tmp_path / "export.zip", files)


def run_audit(workspace, tmp_path, monkeypatch, fake):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(model_mod, "load", lambda spec: fake)
    return main(["audit", str(workspace), "--channels", "eng,random", "--since", "2026-01-01", "--until", "2026-12-31"])


def test_end_to_end(workspace, tmp_path, monkeypatch, capsys):
    fake = FakeModel()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    out = capsys.readouterr().out
    assert "3 decisions · 1 reopened · 1 commitment" in out
    assert "sent in 1 call" in out  # every conversation in one batch
    # nothing the model saw names anyone
    sent = "\n".join(fake.seen)
    for name in ("Sarah", "Will", "Kim", "Lee", "U1", "U2"):
        assert not re.search(rf"\b{name}\b", sent), name

    cache = tmp_path / ".sovittu" / "cache"
    from sovittu.analysis import results

    _settings, items = results.resolve(cache)
    by_subject = {i.cluster.first["subject"]: i for i in items}
    db = by_subject["primary database"]
    assert len(db.cluster.candidates) == 3 and len(db.cluster.reopenings) == 1
    assert db.open and db.evidence.state == "found"
    assert db.evidence.items[0]["kind"] == "linked"
    assert by_subject["dark mode"].evidence.state == "contrary"
    assert by_subject["release cadence"].evidence.state == "none"
    runbook = by_subject["incident runbook"]
    assert runbook.cluster.type == "commitment" and runbook.overdue
    # sources the unit doesn't have were dropped
    assert all(s != "999.0" for i in items for c in i.cluster.candidates for s in c["sources"])

    # before review, the private report counts what the model found, labelled; share counts none of it
    run = json.loads((tmp_path / ".sovittu" / "cache" / "run.json").read_text())  # the audit records itself
    assert run["steps"][0]["step"] == "finding decisions (with sorting)" and run["seconds"] >= 0
    assert all(set(m) >= {"calls", "input_tokens", "output_tokens"} for m in run["models"].values())
    assert all(set(s) >= {"calls", "input_tokens", "output_tokens", "cache_read_tokens"} for s in run["steps"])
    assert sum(s["calls"] for s in run["steps"]) == sum(m["calls"] for m in run["models"].values()) > 0
    assert run["steps"][0]["calls"] >= 1 and run["units"] >= 1
    data, view = page_data(tmp_path / "sovittu-report" / "index.html")
    assert view == "explorer" and data["review"] == {"confirmed": 0, "notReviewed": 4}
    assert len(data["decisions"]) == 3
    assert sum(1 for x in data["decisions"] + data["commitments"] if x["reviewed"] is False) == 4
    assert results.metrics(results.resolve(cache)[1]).decisions == []  # confirmed only, as share counts
    assert {d["reviewed"] for d in data["decisions"]} == {False}

    # review: confirm all, mark cadence settled
    from sovittu import review

    review.apply(cache, {"action": "confirm_pending"})
    review.apply(cache, {"action": "settled", "ids": [by_subject["release cadence"].id]})
    m = results.metrics(results.resolve(cache)[1])
    assert len(m.decisions) == 3 and m.reopened == [db.id] and m.reopenings == 1
    assert m.oldest_open == db.id and m.to_settle[0] == db.id
    assert m.overdue == [runbook.id] and set(m.debt) == {db.id, runbook.id}
    assert {k: v for k, v in m.evidence["decision"].items() if v} == {
        "done": [db.id],
        "reversed": [by_subject["dark mode"].id],
        "not_found": [by_subject["release cadence"].id],
    }
    assert set(m.evidence["decision"]) == set(STATUS)  # every status has a list, so none is ever missing
    assert db.labels.area == "engineering" and db.proof_status == "done"

    from sovittu.outputs import report

    data, _ = page_data(report.build(cache, tmp_path / "sovittu-report"))
    assert len(data["decisions"]) == 3
    assert "Sarah Lee" in (tmp_path / "sovittu-report" / "index.html").read_text()  # the private report shows names
    assert data["review"]["notReviewed"] == 0 and all(x["reviewed"] for x in data["decisions"])


def test_rerun_uses_the_cache_and_keeps_review_choices(workspace, tmp_path, monkeypatch, capsys):
    fake = FakeModel()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    cache = tmp_path / ".sovittu" / "cache"
    from sovittu import review
    from sovittu.analysis import results

    _, items = results.resolve(cache)
    review.apply(cache, {"action": "reject", "ids": [items[0].id]})
    calls = fake.usage.calls
    capsys.readouterr()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    assert fake.usage.calls == calls  # every unit came from the cache
    assert "0 conversations sent" in capsys.readouterr().out
    assert results.resolve(cache)[1][0].status == "rejected"


def test_merge_and_split(workspace, tmp_path, monkeypatch):
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    cache = tmp_path / ".sovittu" / "cache"
    from sovittu import review
    from sovittu.analysis import results

    _, items = results.resolve(cache)
    by = {i.cluster.first["subject"]: i for i in items}
    db, cadence = by["primary database"], by["release cadence"]
    review.apply(cache, {"action": "merge", "ids": [db.id, cadence.id]})
    _, items = results.resolve(cache)
    merged = next(i for i in items if i.id == db.id)
    assert len(merged.cluster.candidates) == 4 and all(i.id != cadence.id for i in items)
    moved = [c["id"] for c in merged.cluster.candidates if c["subject"] == "release cadence"]
    review.apply(cache, {"action": "split", "id": db.id, "members": moved})
    _, items = results.resolve(cache)
    assert len(next(i for i in items if i.id == db.id).cluster.candidates) == 3
    assert any(i.cluster.first["subject"] == "release cadence" for i in items)


def test_audit_needs_a_model(workspace, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    assert main(["audit", str(workspace), "--channels", "eng"]) == 2
    assert "no model set" in capsys.readouterr().err


def test_review_server_requires_token(workspace, tmp_path, monkeypatch):
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer

    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    from sovittu import review

    servers = []
    real = ThreadingHTTPServer.__init__

    def capture(self, *a, **k):
        real(self, *a, **k)
        servers.append(self)

    monkeypatch.setattr(ThreadingHTTPServer, "__init__", capture)
    monkeypatch.setattr(review.secrets, "token_urlsafe", lambda n: "tok")
    th = threading.Thread(
        target=review.serve, args=(tmp_path / ".sovittu" / "cache", tmp_path / "out", 0, False), daemon=True
    )
    th.start()
    while not servers:
        pass
    port = servers[0].server_address[1]
    base = f"http://127.0.0.1:{port}"

    def call(path, token=None, body=None, host=None):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None)
        if token:
            req.add_header("X-Sovittu-Token", token)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        if host:
            req.add_header("Host", host)
        return urllib.request.urlopen(req)

    for kw in ({}, {"token": "wrong"}, {"token": "tok", "host": "evil.test"}):
        with pytest.raises(urllib.error.HTTPError) as err:
            call("/api/items", **kw)
        assert err.value.code == 403
    items = json.loads(call("/api/items", token="tok").read())["items"]
    assert len(items) == 4 and items[0]["status"] == "pending"
    after = json.loads(call("/api/action", token="tok", body={"action": "confirm", "ids": [items[0]["id"]]}).read())
    assert after["items"][0]["status"] == "confirmed"
    servers[0].shutdown()


# --- findings of the pipeline break-it review --------------------------------------


def _items(cache):
    from sovittu.analysis import results

    return {i.cluster.first["subject"]: i for i in results.resolve(cache)[1]}


def test_review_split_off_the_first_mention_keeps_the_rest(workspace, tmp_path, monkeypatch):
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    cache = tmp_path / ".sovittu" / "cache"
    from sovittu import review

    db = _items(cache)["primary database"]
    first = db.cluster.candidates[0]["id"]
    review.apply(cache, {"action": "split", "id": db.id, "members": [first]})
    from sovittu.analysis import results

    groups = sorted(
        len(i.cluster.candidates) for i in results.resolve(cache)[1] if i.cluster.first["subject"] == "primary database"
    )
    assert groups == [1, 2]


def test_review_choices_survive_reordered_model_output(workspace, tmp_path, monkeypatch):
    fake = FakeModel()
    assert run_audit(workspace, tmp_path, monkeypatch, fake) == 0
    cache = tmp_path / ".sovittu" / "cache"
    from sovittu import review

    before = _items(cache)
    review.apply(cache, {"action": "confirm", "ids": [before["primary database"].id]})

    class Reversed(FakeModel):
        name = "fake:reversed"

        def complete_json(self, system, user, schema, max_tokens=8000):
            out = super().complete_json(system, user, schema, max_tokens)
            if "candidates" in out:
                out["candidates"].reverse()
            return out

    assert run_audit(workspace, tmp_path, monkeypatch, Reversed()) == 0
    after = _items(cache)
    assert after["primary database"].id == before["primary database"].id
    assert after["primary database"].status == "confirmed"
    assert after["release cadence"].status == "pending"


def test_review_conflict_with_a_rejected_item_does_not_keep_it_open(workspace, tmp_path, monkeypatch):
    class Conflicting(FakeModel):
        def complete_json(self, system, user, schema, max_tokens=8000):
            if "relation" in schema["properties"]:
                return {"relation": "conflict"}
            return super().complete_json(system, user, schema, max_tokens)

    SCRIPT["we'll keep releases monthly"] = {
        "type": "decision",
        "subject": "monthly release schedule",
        "statement": "Release monthly",
        "scope": "whole company",
        "systems": [],
        "stance": "new",
    }
    try:
        files_extra = make_export(
            tmp_path / "x.zip",
            {
                "eng/2026-02-10.json": [
                    msg("U1", "2026-02-10T10:00", "weekly releases from now on"),
                    msg("U2", "2026-02-11T10:00", "we'll keep releases monthly"),
                ]
            },
        )
        assert run_audit(files_extra, tmp_path, monkeypatch, Conflicting()) == 0
    finally:
        del SCRIPT["we'll keep releases monthly"]
    cache = tmp_path / ".sovittu" / "cache"
    from sovittu import review
    from sovittu.analysis import results

    it = _items(cache)
    a, b = it["release cadence"], it["monthly release schedule"]
    assert b.id in a.cluster.conflicts
    review.apply(cache, {"action": "confirm", "ids": [a.id]})
    review.apply(cache, {"action": "reject", "ids": [b.id]})
    m = results.metrics(results.resolve(cache)[1])
    assert m.open_decisions == [] and m.debt == []
    review.apply(cache, {"action": "confirm", "ids": [b.id]})
    m = results.metrics(results.resolve(cache)[1])
    assert set(m.open_decisions) == {a.id, b.id}


def test_review_odd_model_output_fails_one_unit_only(workspace, tmp_path, monkeypatch, capsys):
    class Odd(FakeModel):
        def complete_json(self, system, user, schema, max_tokens=8000):
            if "Postgres" in user and "relation" not in schema["properties"]:
                return {
                    "candidates": [
                        {
                            "type": "decision",
                            "subject": "x",
                            "statement": "y",
                            "sources": 5,
                            "systems": "Postgres",
                            "stance": ["new"],
                            "confidence": {},
                        }
                    ]
                }
            return super().complete_json(system, user, schema, max_tokens)

    assert run_audit(workspace, tmp_path, monkeypatch, Odd()) == 0
    assert "decisions" in capsys.readouterr().out


def test_review_cross_type_merge_refused_and_stale_results_refused(workspace, tmp_path, monkeypatch):
    assert run_audit(workspace, tmp_path, monkeypatch, FakeModel()) == 0
    cache = tmp_path / ".sovittu" / "cache"
    from sovittu import review

    it = _items(cache)
    with pytest.raises(ValueError, match="commitment"):
        review.apply(cache, {"action": "merge", "ids": [it["primary database"].id, it["incident runbook"].id]})
    with pytest.raises(ValueError, match="two"):
        review.apply(cache, {"action": "merge", "ids": [it["primary database"].id]})
    assert main(["audit", str(workspace), "--channels", "eng", "--dry-run"]) == 0
    from sovittu.analysis import results

    with pytest.raises(FileNotFoundError, match="audit"):
        results.resolve(cache)


def test_review_local_model_ignores_proxies(monkeypatch):
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    hits = []

    class Proxy(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            hits.append(self.path)
            self.send_response(502)
            self.end_headers()

    proxy = HTTPServer(("127.0.0.1", 0), Proxy)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    monkeypatch.setenv("HTTP_PROXY", f"http://127.0.0.1:{proxy.server_address[1]}")
    monkeypatch.setenv("http_proxy", f"http://127.0.0.1:{proxy.server_address[1]}")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    m = model_mod.LocalModel("x", "http://127.0.0.1:9/v1")  # nothing listens on port 9
    with pytest.raises(model_mod.ModelError):
        m.complete_json("s", "secret text", {"type": "object"})
    proxy.shutdown()
    assert hits == []


def test_done_reactions_count_for_commitments_not_for_decisions(tmp_path, monkeypatch):
    files = {
        "eng/2026-02-10.json": [
            msg(
                "U1",
                "2026-02-10T10:00",
                "weekly releases from now on",
                reactions=[{"name": "white_check_mark", "count": 4}],
            ),
            msg(
                "U2",
                "2026-02-11T10:00",
                "I'll write the runbook by March 1",
                reactions=[{"name": "heavy_check_mark::skin-tone-4", "count": 1}],
            ),
            msg("U2", "2026-03-11T10:00", "dark mode is in", reactions=[{"name": "done", "count": 1}]),
        ]
    }
    z = make_export(tmp_path / "e.zip", files)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(model_mod, "load", lambda spec: FakeModel())
    assert main(["audit", str(z), "--channels", "eng", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    it = _items(tmp_path / ".sovittu" / "cache")
    assert it["incident runbook"].evidence.state == "found"
    assert it["incident runbook"].evidence.items[0]["kind"] == "reaction"
    assert it["incident runbook"].evidence.days_to_evidence is None  # Slack doesn't date reactions
    assert it["release cadence"].evidence.state == "none"  # ✅ on a decision means "agreed"
    assert (
        main(
            [
                "audit",
                str(z),
                "--channels",
                "eng",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
                "--done-emoji",
                ":done:",
            ]
        )
        == 0
    )
    assert _items(tmp_path / ".sovittu" / "cache")["incident runbook"].evidence.state == "found"


def test_emoji_meanings(tmp_path, monkeypatch):
    from sovittu.inputs import emoji
    from sovittu.pipeline.extract import render

    (tmp_path / "emoji.txt").write_text("# ours\norange_heart = done\nnope-nope = blocked\n")
    t = emoji.table(tmp_path, ["party-parrot"])
    assert t["orange_heart"] == "done" and t["nope-nope"] == "blocked" and t["party-parrot"] == "done"
    assert emoji.meaning("+1::skin-tone-4", t) == "agreed" and emoji.meaning("eyes", t) == "looking"
    (tmp_path / "emoji.txt").write_text("orange_heart = maybe\n")
    with pytest.raises(emoji.EmojiFileError, match="line 1"):
        emoji.table(tmp_path)
    row = {
        "channel": "eng",
        "thread": False,
        "start": "2026-01-01T00:00",
        "end": "2026-01-01T00:00",
        "messages": [
            {
                "ts": "1.0",
                "who": "P-aaaa",
                "reply": False,
                "text": "fix login?",
                "reactions": {"eyes": 2, "white_check_mark": 1, "custom": 1},
            }
        ],
    }
    out = render(row, emoji.table())
    assert ":eyes:×2 (looking)" in out and ":white_check_mark:×1 (done)" in out and ":custom:×1 " not in out + " x"


def test_blocked_reaction_on_a_commitment_is_contrary(tmp_path, monkeypatch):
    files = {
        "eng/2026-02-11.json": [
            msg("U2", "2026-02-11T10:00", "I'll write the runbook by March 1", reactions=[{"name": "x", "count": 1}])
        ]
    }
    z = make_export(tmp_path / "e.zip", files)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(model_mod, "load", lambda spec: FakeModel())
    assert main(["audit", str(z), "--channels", "eng", "--since", "2026-01-01", "--until", "2026-12-31"]) == 0
    ev = _items(tmp_path / ".sovittu" / "cache")["incident runbook"].evidence
    assert ev.state == "contrary" and ev.items[0]["kind"] == "rejected"


def test_due_dates_are_read_by_code():
    from sovittu.inputs.dates import due

    tue = ts("2026-03-03T10:00")  # a Tuesday
    assert due("I'll write it by Friday", tue) == "2026-03-06"
    assert due("done by Tuesday", tue) == "2026-03-10"  # next Tuesday, not today
    assert due("by March 1", ts("2026-02-10T10:00")) == "2026-03-01"
    assert due("by the 5th of January", ts("2026-12-20T10:00")) == "2027-01-05"
    assert due("ship it 2026-04-30 at the latest", tue) == "2026-04-30"
    assert due("tomorrow", tue) == "2026-03-04" and due("by EOD", tue) == "2026-03-03"
    assert due("end of month", tue) == "2026-03-31" and due("eow", tue) == "2026-03-06"
    assert due("when the API is ready", tue) == "" and due("Feb 30", tue) == ""


def test_review_choice_follows_a_regrouped_decision(tmp_path):
    import json as _j

    from sovittu.analysis import results
    from sovittu.pipeline.group import Cluster

    cache = tmp_path
    (cache / "units.jsonl").write_text("{}\n")
    (cache / "results.json").write_text(
        _j.dumps(
            {
                "settings": {},
                "candidates": [],
                "clusters": [
                    {"id": "D-old", "members": ["a", "b", "c"], "conflicts": []},
                    {"id": "D-gone", "members": ["x", "y"], "conflicts": []},
                ],
            }
        )
    )
    results.save_review(
        cache, {"status": {"D-old": "confirmed", "D-gone": "rejected"}, "settled": {"D-old": True}, "ops": []}
    )

    def cl(cid, ids):
        return Cluster(id=cid, type="decision", candidates=[{"id": i} for i in ids], conflicts=[])

    results.save_results(
        cache, candidates=[], settings={}, clusters=[cl("D-new", ["a", "b"]), cl("D-x", ["x"]), cl("D-y", ["y"])]
    )
    r = results.load_review(cache)
    assert r["status"] == {"D-new": "confirmed"} and r["settled"] == {"D-new": True}
    # D-gone split evenly: no majority, so it's set aside, not left on an ID nothing has
    assert r["orphaned"] == {"D-gone": {"status": "rejected", "settled": None}}


def test_review_choices_follow_the_messages_not_the_wording(tmp_path):
    import json as _j

    from sovittu.analysis import results
    from sovittu.pipeline.group import Cluster

    cache = tmp_path
    (cache / "units.jsonl").write_text("{}\n")

    def cand(cid, subject, src, typ="decision"):
        return {"id": cid, "subject": subject, "type": typ, "unit": "C1:100", "sources": [src]}

    old = [cand("C1:1#a", "primary database", "1.0"), cand("C1:2#b", "release cadence", "2.0")]
    (cache / "results.json").write_text(
        _j.dumps(
            {
                "settings": {},
                "candidates": old,
                "clusters": [
                    {"id": "D-db", "members": ["C1:1#a"], "conflicts": []},
                    {"id": "D-rel", "members": ["C1:2#b"], "conflicts": []},
                ],
            }
        )
    )
    results.save_review(cache, {"status": {"D-db": "confirmed", "D-rel": "confirmed"}, "settled": {}, "ops": []})

    def cl(cid, c):
        return Cluster(id=cid, type=c["type"], candidates=[c], conflicts=[])

    # a re-run words the database decision differently and doesn't find the cadence one
    reworded = cand("C1:1#z", "main database", "1.0")
    n = results.save_results(cache, candidates=[reworded], settings={}, clusters=[cl("D-db2", reworded)])
    r = results.load_review(cache)
    assert n == 1 and r["status"] == {"D-db2": "confirmed"} and set(r["orphaned"]) == {"D-rel"}
    # a commitment from the same message is not the decision
    assert results.anchor(cand("x", "s", "1.0", "commitment")) != results.anchor(reworded)
    # the next run finds the cadence decision again: its choice comes back
    back = cand("C1:2#y", "how often we release", "2.0")
    n = results.save_results(
        cache, candidates=[reworded, back], settings={}, clusters=[cl("D-db2", reworded), cl("D-rel2", back)]
    )
    r = results.load_review(cache)
    assert n == 0 and r["status"] == {"D-db2": "confirmed", "D-rel2": "confirmed"} and r["orphaned"] == {}


def test_review_choices_on_splits_and_merges_survive_a_rerun(tmp_path):
    from sovittu.analysis import results
    from sovittu.pipeline.group import Cluster

    cache = tmp_path
    (cache / "units.jsonl").write_text("{}\n")

    def cand(cid, src, subject):
        return {"id": cid, "subject": subject, "type": "decision", "unit": "C1:100", "sources": src, "ts": src[0]}

    a, b = cand("C1:1#a", ["1.0"], "queue"), cand("C1:2#b", ["2.0", "2.5"], "cache")
    c = cand("C1:3#c", ["3.0"], "logging")

    def save(*clusters):
        cands = [x for _, xs in clusters for x in xs]
        return results.save_results(
            cache,
            candidates=cands,
            settings={},
            clusters=[Cluster(id=cid, type="decision", candidates=xs, conflicts=[]) for cid, xs in clusters],
        )

    save(("D-1", [a, b]), ("D-3", [c]))
    split_id = results.cluster_id([b], salt="split:D-1")
    results.save_review(
        cache,
        {
            "status": {split_id: "confirmed", "D-1": "rejected", "D-3": "confirmed"},
            "settled": {split_id: True},
            "ops": [["split", "D-1", ["C1:2#b"]]],
        },
    )
    # the same results again: nothing moves, nothing is set aside
    assert save(("D-1", [a, b]), ("D-3", [c])) == 0
    r = results.load_review(cache)
    assert r["status"] == {split_id: "confirmed", "D-1": "rejected", "D-3": "confirmed"} and r["orphaned"] == {}

    # a re-run words both differently (sources in another order too) and groups them apart:
    # same messages, so the same decisions, and the choices follow them
    b2 = cand("C1:2#z", ["2.5", "2.0"], "caching layer")
    a2 = cand("C1:1#y", ["1.0"], "job queue")
    assert save(("D-9", [a2]), ("D-2", [b2]), ("D-3", [c])) == 0
    r = results.load_review(cache)
    assert r["status"] == {"D-9": "rejected", "D-2": "confirmed", "D-3": "confirmed"}
    assert r["settled"] == {"D-2": True}
    assert r["ops"] == [["split", "D-9", ["C1:2#b"]]]  # the split follows its cluster's new ID

    # merging takes the merged item's choices with it, settled included
    from sovittu import review

    review.apply(cache, {"action": "merge", "ids": ["D-3", "D-2"]})
    r = results.load_review(cache)
    assert "D-2" not in r["status"] and "D-2" not in r["settled"]


def test_the_grouping_budget_is_per_run_and_what_it_leaves_is_said(monkeypatch):
    from sovittu.pipeline import group

    class Asker:
        name = "fake:asker"

        def __init__(self):
            self.asked = 0

        def complete_json(self, system, user, schema, max_tokens=8000):
            self.asked += 1
            if "refers_to" in schema["properties"]:
                return {"refers_to": 0, "relation": "changes"}  # which earlier decision: none
            return {"relation": "same"}

    def cand(n):
        return {
            "id": f"C1:{n}#x",
            "type": "decision",
            "subject": f"queue choice {n}",
            "statement": "s",
            "scope": "",
            "systems": [],
            "stance": "new",
            "ts": f"{1767225600 + n * 86400}.0",
            "sources": [str(n)],
            "unit": "C1:1",
            "channel": "eng",
            "made_by": "",
            "topic": "",
        }

    monkeypatch.setattr(group, "similarity", lambda a, b: 0.5)  # every pair is borderline
    monkeypatch.setattr(group, "MAX_ASKS", 2)
    old = {f"fake:asker|old{n}": "different" for n in range(50)}  # earlier runs' answers use no budget
    m = Asker()
    _clusters, gs = group.group([cand(n) for n in range(4)], m, asked=dict(old))
    assert gs.asks == 2 and gs.unchecked == 4  # 6 pairs: 2 asked, 4 left for the next run
    assert m.asked == gs.asks + gs.link_asks  # revisit questions have their own budget


def test_a_cheaper_model_can_find_the_decisions(workspace, tmp_path, monkeypatch, capsys):
    cheap, main_model = FakeModel(), FakeModel()
    cheap.name, main_model.name = "fake:cheap", "fake:main"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(model_mod, "load", lambda spec: {"fake:cheap": cheap, "fake:main": main_model}[spec])
    assert (
        main(
            [
                "audit",
                str(workspace),
                "--channels",
                "eng,random",
                "--since",
                "2026-01-01",
                "--until",
                "2026-12-31",
                "--model",
                "fake:main",
                "--extract-model",
                "fake:cheap",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Model: fake:main (finding decisions: fake:cheap)" in out
    assert any("### Conversation" in u for u in cheap.seen)
    assert not any("### Conversation" in u for u in main_model.seen)  # grouping and topics only
    calls = cheap.usage.calls + main_model.usage.calls
    assert f"Model use this run: {calls} calls" in out


def test_a_revisit_worded_differently_is_joined_to_its_decision():
    from sovittu.pipeline import group

    class Linker:
        name = "fake:linker"

        def __init__(self, answer=1, relation="changes"):
            self.answer, self.relation, self.seen = answer, relation, []

        def complete_json(self, system, user, schema, max_tokens=8000):
            self.seen.append(user)
            if "refers_to" in schema["properties"]:
                return {"refers_to": self.answer, "relation": self.relation}
            return {"relation": "different"}

    def cand(n, day, subject, systems, topic, stance, type_="decision"):
        return {
            "id": f"C1:{n}#x",
            "type": type_,
            "subject": subject,
            "statement": subject,
            "scope": "",
            "systems": systems,
            "stance": stance,
            "ts": f"{1767225600 + day * 86400}.0",
            "sources": [str(n)],
            "unit": "C1:1",
            "channel": "eng",
            "made_by": "",
            "topic": topic,
        }

    cands = [
        cand(1, 0, "job processing", ["SQS"], "infrastructure", "new"),
        cand(2, 40, "background work", ["Redis"], "infrastructure", "reverses"),
        cand(3, 50, "pricing page", [], "pricing", "revises"),  # nothing earlier shares anything
        cand(4, 60, "hiring plan", [], "hiring", "new"),
    ]  # not a revisit: never asked
    m = Linker()
    asked: dict = {}
    clusters, gs = group.group([dict(c) for c in cands], m, asked=asked)
    joined = next(c for c in clusters if len(c.candidates) == 2)
    assert [c["id"] for c in joined.candidates] == ["C1:1#x", "C1:2#x"] and joined.reopenings
    assert gs.linked == 1 and gs.link_asks == 1 and len(m.seen) == 1
    assert "Decision:" in m.seen[0] and "job processing" in m.seen[0]
    # cached: the next run asks nothing and joins the same way
    again = Linker(answer=0)
    clusters, gs = group.group([dict(c) for c in cands], again, asked=asked)
    assert gs.linked == 1 and gs.link_asks == 0 and again.seen == []
    # "none of them" keeps it apart
    clusters, gs = group.group([dict(c) for c in cands], Linker(answer=0), asked={})
    assert gs.linked == 0 and all(len(c.candidates) == 1 for c in clusters)
    # an answer out of range is not cached, so it's asked again next time
    bad: dict = {}
    group.group([dict(c) for c in cands], Linker(answer=7), asked=bad)
    assert not any("revisit|" in k for k in bad)

    # Extraction calls most revisits new: it can't see earlier batches. One that shares
    # a subject word or system is asked about, and takes the relation as its stance.
    made = cand(1, 0, "release cadence", [], "process", "new")
    for type_, relation, stance, reopened in (
        ("decision", "changes", "revises", True),
        ("decision", "restates", "restates", False),  # said again in other words: not a reopening
        ("question", "questions", "questions", True),  # "are we still sure about weekly releases?"
        ("question", "restates", "questions", True),  # a question can only question it
    ):
        later = cand(2, 40, "weekly release cadence", [], "process", "new", type_)
        clusters, gs = group.group([dict(made), later], Linker(relation=relation), asked={})
        (joined,) = clusters
        assert joined.type == "decision" and later["stance"] == stance and bool(joined.reopenings) is reopened
    # a new decision that shares only the topic isn't asked about
    m = Linker()
    group.group([dict(made), cand(2, 40, "hiring plan", [], "process", "new")], m, asked={})
    assert m.seen == []
    # a commitment is never a revisit
    m = Linker()
    group.group([dict(made), cand(2, 40, "release cadence doc", [], "process", "new", "commitment")], m, asked={})
    assert m.seen == []


def test_review_choices_follow_shared_source_messages(tmp_path):
    """A re-run that finds a decision from more (or fewer) messages changes its anchor;
    the choice still follows the new item sharing most of its messages, never a tie."""
    import json as _j

    from sovittu.analysis import results
    from sovittu.pipeline.group import Cluster

    cache = tmp_path
    (cache / "units.jsonl").write_text("{}\n")

    def cand(cid, srcs, unit="C1:100"):
        return {"id": cid, "subject": "s", "type": "decision", "unit": unit, "sources": srcs}

    old = [cand("C1:1#a", ["1.0", "2.0"]), cand("C1:3#b", ["3.0", "4.0"])]
    (cache / "results.json").write_text(
        _j.dumps(
            {
                "settings": {},
                "candidates": old,
                "clusters": [
                    {"id": "D-db", "members": ["C1:1#a"], "conflicts": []},
                    {"id": "D-tie", "members": ["C1:3#b"], "conflicts": []},
                ],
            }
        )
    )
    results.save_review(cache, {"status": {"D-db": "confirmed", "D-tie": "rejected"}, "settled": {}, "ops": []})

    def cl(cid, c):
        return Cluster(id=cid, type="decision", candidates=[c], conflicts=[])

    grown = cand("C1:1#z", ["1.0", "2.0", "9.0"])  # same decision, one more message: a new anchor
    left, right = cand("C1:3#l", ["3.0"]), cand("C1:4#r", ["4.0"])  # split evenly: no clear home
    other_channel = cand("C2:1#q", ["1.0"], unit="C2:100")  # same timestamp elsewhere is not the same message
    n = results.save_results(
        cache,
        candidates=[grown, left, right, other_channel],
        settings={},
        clusters=[cl("D-db2", grown), cl("D-l", left), cl("D-r", right), cl("D-q", other_channel)],
    )
    r = results.load_review(cache)
    assert r["status"] == {"D-db2": "confirmed"}
    assert n == 1 and set(r["orphaned"]) == {"D-tie"}


def test_shared_message_fallback_never_beats_an_exact_home_or_takes_a_weak_match(tmp_path):
    import json as _j

    from sovittu.analysis import results
    from sovittu.pipeline.group import Cluster

    cache = tmp_path
    (cache / "units.jsonl").write_text("{}\n")

    def cand(cid, srcs):
        return {"id": cid, "subject": "s", "type": "decision", "unit": "C1:100", "sources": srcs}

    # D-aaa sorts first and shares one of its three messages with the new item; D-zzz's
    # own mention is the new item's exact anchor. D-weak shares 1 of 5 messages elsewhere.
    old = [cand("C1:1#a", ["1.0", "2.0", "3.0"]), cand("C1:9#z", ["9.0"]), cand("C1:5#w", ["5", "6", "7", "8", "9"])]
    (cache / "results.json").write_text(
        _j.dumps(
            {
                "settings": {},
                "candidates": old,
                "clusters": [
                    {"id": "D-aaa", "members": ["C1:1#a"], "conflicts": []},
                    {"id": "D-zzz", "members": ["C1:9#z"], "conflicts": []},
                    {"id": "D-weak", "members": ["C1:5#w"], "conflicts": []},
                ],
            }
        )
    )
    results.save_review(
        cache, {"status": {"D-aaa": "rejected", "D-zzz": "confirmed", "D-weak": "rejected"}, "settled": {}, "ops": []}
    )

    def cl(cid, *cs):
        return Cluster(id=cid, type="decision", candidates=list(cs), conflicts=[])

    exact, partial = cand("C1:9#z", ["9.0"]), cand("C1:1#n", ["1.0"])
    elsewhere = cand("C1:5#e", ["5"])
    results.save_results(
        cache,
        candidates=[exact, partial, elsewhere],
        settings={},
        clusters=[cl("D-new", exact, partial), cl("D-other", elsewhere)],
    )
    r = results.load_review(cache)
    assert r["status"] == {"D-new": "confirmed"}  # D-zzz's exact home wins over D-aaa's one shared message
    assert set(r["orphaned"]) == {"D-aaa", "D-weak"}  # 1 of 3 and 1 of 5 shared: no majority, set aside


def test_messages_are_cited_by_short_ids():
    from sovittu.pipeline import extract

    row = {
        "id": "C1:1.0",
        "channel": "eng",
        "thread": True,
        "start": "2026-03-04T10:00:00+00:00",
        "end": "2026-03-04T10:06:00+00:00",
        "messages": [
            {
                "ts": "1772618400.000000",
                "who": "P-aa",
                "reply": False,
                "text": "we decided to use Postgres",
                "reactions": {},
            },
            {"ts": "1772618760.000000", "who": "P-bb", "reply": True, "text": "ok", "reactions": {}},
        ],
    }
    text = extract.render(row)
    assert "[m1] P-aa: we decided" in text and "[m2] P-bb (reply): ok" in text
    assert "1772618400" not in text  # long ts values are hard for small models to copy
    assert "decision-like phrases or approval reactions: m1" in text
    assert extract.message_ts(row, "m2") == "1772618760.000000"
    assert extract.message_ts(row, " [M1] ") == "1772618400.000000"
    assert extract.message_ts(row, "1772618760.000000") == "1772618760.000000"  # a ts still works
    assert extract.message_ts(row, "m3") is None and extract.message_ts(row, "m0") is None
    assert extract.message_ts(row, "999.0") is None
    kept, dropped = extract.clean(
        row,
        [
            {"type": "decision", "subject": "db", "statement": "Use Postgres", "sources": ["m1", "m9"]},
            {"type": "decision", "subject": "x", "statement": "y", "sources": ["m7"]},
        ],
    )
    assert [c["sources"] for c in kept] == [["1772618400.000000"]] and dropped == 1


def test_local_models_read_fewer_conversations_a_call():
    from sovittu.pipeline import extract

    assert extract.batch_limits("local:qwen3:8b") == (extract.LOCAL_BATCH_CHARS, extract.LOCAL_BATCH_UNITS)
    assert extract.batch_limits("anthropic:claude-opus-5-5") == (extract.BATCH_CHARS, extract.BATCH_UNITS)
    todo = [({}, None, "x" * 100)] * 12
    assert [len(b) for b in extract.batches(todo, *extract.batch_limits("local:m"))] == [5, 5, 2]


def test_a_candidate_given_the_wrong_conversation_number_follows_its_messages():
    from sovittu.pipeline import extract

    def row(cid, msgs):
        return {"id": cid, "messages": [{"ts": f"{n}.0", "who": w, "text": t} for n, (w, t) in enumerate(msgs, 1)]}

    def cand(conv, statement, by, src="m3"):
        return {
            "conversation": conv,
            "type": "decision",
            "subject": "database",
            "statement": statement,
            "made_by": by,
            "sources": [src],
        }

    lunch = row("C1:1.0", [("P-a", "pizza on friday?"), ("P-b", "sure"), ("P-c", "great")])
    db = row("C1:2.0", [("P-a", "context"), ("P-b", "which database?"), ("P-d", "we decided to use Postgres")])
    other = row("C1:3.0", [("P-a", "standup moved"), ("P-b", "ok"), ("P-c", "fine")])
    wrong = cand(1, "Use Postgres", "P-d")
    right = cand(2, "Use Postgres", "P-d")
    vague = cand(1, "Lunch is set", "P-x", "m1")
    by_conv, dropped = extract.route([lunch, db, other], [wrong, right, vague, {"conversation": 9}, "junk"])
    assert by_conv[2] == [wrong, right]  # its author and its words are only in conversation 2's m3
    assert by_conv[1] == [vague]  # fits nowhere: left where the model put it
    assert by_conv[3] == [] and dropped == 2
    # Words alone don't move it: a revisit repeats the words of the decision it revisits.
    revisit = row("C1:4.0", [("P-e", "x"), ("P-e", "y"), ("P-e", "still sure about Postgres?")])
    q = cand(2, "Reconsider Postgres", "P-e")
    by_conv, _ = extract.route([revisit, db], [dict(q, conversation=1)])
    assert by_conv[1] == [dict(q, conversation=1)]
    # Its author wrote in the conversation it named: the model had it right, whatever it cited.
    kafka = row("C1:6.0", [("P-a", "shall we move the queue to Kafka?"), ("P-b", "ok, let's do it")])
    late = row("C1:7.0", [("P-x", "hi"), ("P-a", "I will be late, the Kafka migration docs wait")])
    agreed = cand(1, "We will use Kafka for the queue", "P-a", "m2")
    by_conv, _ = extract.route([kafka, late], [agreed])
    assert by_conv[1] == [agreed]
    # Two other conversations fit: ambiguous, left alone.
    twin = row("C1:5.0", [("P-a", "a"), ("P-b", "b"), ("P-d", "Postgres it is")])
    by_conv, _ = extract.route([lunch, db, twin], [wrong])
    assert by_conv[1] == [wrong]
    # One conversation a call: nothing to confuse it with.
    by_conv, _ = extract.route([lunch], [dict(wrong, conversation=None)])
    assert by_conv[1] == [dict(wrong, conversation=None)]


def test_odd_digits_in_a_citation_are_not_a_message():
    from sovittu.pipeline import extract

    row = {"id": "C1:1.0", "messages": [{"ts": "1.0", "text": "x"}, {"ts": "2.0", "text": "y"}]}
    assert extract.message_ts(row, "m²") is None and extract.message_ts(row, "m٢") is None
    assert extract.message_ts(row, "m2") == "2.0"


def test_every_question_joined_to_a_decision_doubts_it():
    """A question group joined to a decision brings all its questions: each doubts the
    decision. None of them restates or settles it, or says what holds now."""
    from sovittu.outputs import agent
    from sovittu.pipeline import group

    class Model:
        name = "fake:linker"

        def complete_json(self, system, user, schema, max_tokens=8000):
            if "refers_to" in schema["properties"]:
                return {"refers_to": 1, "relation": "questions"}
            return {"relation": "same" if user.count("Question") >= 2 else "different"}

    def cand(n, day, subject, type_):
        return {
            "id": f"C1:{n}#x",
            "type": type_,
            "subject": subject,
            "statement": subject,
            "scope": "",
            "systems": [],
            "stance": "new",
            "ts": f"{1767225600 + day * 86400}.0",
            "sources": [str(n)],
            "unit": "C1:1",
            "channel": "eng",
            "made_by": "",
            "topic": "process",
        }

    cands = [
        cand(1, 0, "weekly release cadence", "decision"),
        cand(2, 20, "weekly release cadence still right", "question"),
        cand(3, 25, "weekly release cadence still right", "question"),
    ]
    clusters, _ = group.group([dict(c) for c in cands], Model(), asked={})
    joined = next(c for c in clusters if len(c.candidates) > 1)
    assert joined.type == "decision" and len(joined.candidates) == 3, [len(c.candidates) for c in clusters]
    assert [c["stance"] for c in joined.candidates[1:]] == ["questions", "questions"]
    assert [c["id"] for c in joined.reopenings] == ["C1:2#x"] and joined.settlers == []
    assert not joined.settled_after_last_reopening
    assert agent._current(type("I", (), {"cluster": joined})())["id"] == "C1:1#x"


def test_a_choice_on_a_later_item_does_not_move_onto_the_decision_it_joins(tmp_path):
    """Linking can join a later "new decision" B to the decision A it revisits. A
    choice made on B (say "rejected": not a decision) must not land on A, which stood
    on its own last run: it is set aside instead."""
    import json as _j

    from sovittu.analysis import results
    from sovittu.pipeline.group import Cluster

    cache = tmp_path
    (cache / "units.jsonl").write_text("{}\n")

    def cand(cid, srcs):
        return {"id": cid, "subject": "s", "type": "decision", "unit": "C1:100", "sources": srcs}

    a, b = cand("C1:1#a", ["1.0"]), cand("C1:5#b", ["5.0"])
    (cache / "results.json").write_text(
        _j.dumps(
            {
                "settings": {},
                "candidates": [a, b],
                "clusters": [
                    {"id": "D-a", "members": ["C1:1#a"], "conflicts": []},
                    {"id": "D-b", "members": ["C1:5#b"], "conflicts": []},
                ],
            }
        )
    )
    results.save_review(cache, {"status": {"D-b": "rejected"}, "settled": {}, "ops": []})
    n = results.save_results(
        cache, candidates=[a, b], settings={}, clusters=[Cluster(id="D-a", type="decision", candidates=[a, b])]
    )
    r = results.load_review(cache)
    assert r["status"] == {} and set(r["orphaned"]) == {"D-b"} and n == 1


def test_a_choice_follows_its_messages_into_a_regrouped_item_but_not_a_revisited_one(tmp_path):
    import json as _j

    from sovittu.analysis import results
    from sovittu.pipeline.group import Cluster

    def cand(cid, srcs):
        return {"id": cid, "subject": "s", "type": "decision", "unit": "C1:100", "sources": srcs}

    def run(old_clusters, old_cands, status, new_clusters, new_cands):
        cache = tmp_path / str(len(list(tmp_path.iterdir())))
        cache.mkdir()
        (cache / "units.jsonl").write_text("{}\n")
        (cache / "results.json").write_text(
            _j.dumps({"settings": {}, "candidates": old_cands, "clusters": old_clusters})
        )
        results.save_review(cache, {"status": status, "settled": {}, "ops": []})
        results.save_results(
            cache,
            candidates=new_cands,
            settings={},
            clusters=[Cluster(id=k, type="decision", candidates=v) for k, v in new_clusters],
        )
        return results.load_review(cache)

    x = [cand("C1:2#a", ["2.0"]), cand("C1:3#b", ["3.0"]), cand("C1:4#c", ["4.0"])]
    y = cand("C1:1#d", ["1.0"])
    # A re-run joins confirmed X (3 mentions) with unreviewed Y, earlier, under Y's ID:
    # most of the item is X's, so X's choice follows it.
    r = run(
        [
            {"id": "D-x", "members": [c["id"] for c in x], "conflicts": []},
            {"id": "D-y", "members": [y["id"]], "conflicts": []},
        ],
        [*x, y],
        {"D-x": "confirmed"},
        [("D-y", [y, *x])],
        [y, *x],
    )
    assert r["status"] == {"D-y": "confirmed"} and not r["orphaned"]
    # Last run had only the later B, rejected; this run finds the earlier A it revisits
    # and joins them under A's ID: B's "rejected" doesn't reject A.
    a, b = cand("C1:1#a", ["1.0"]), cand("C1:5#b", ["5.0"])
    r = run([{"id": "D-b", "members": [b["id"]], "conflicts": []}], [b], {"D-b": "rejected"}, [("D-a", [a, b])], [a, b])
    assert r["status"] == {} and set(r["orphaned"]) == {"D-b"}
    # Even when the rejected revisit has more mentions than the decision it joins.
    b2 = [cand("C1:5#b", ["5.0"]), cand("C1:6#c", ["6.0"])]
    r = run(
        [
            {"id": "D-a", "members": [a["id"]], "conflicts": []},
            {"id": "D-b", "members": [c["id"] for c in b2], "conflicts": []},
        ],
        [a, *b2],
        {"D-b": "rejected"},
        [("D-a", [a, *b2])],
        [a, *b2],
    )
    assert r["status"] == {} and set(r["orphaned"]) == {"D-b"}
