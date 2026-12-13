"""Sorting work records before the full read: is_record, bots_only, triage, extract's
triage path, the default triage model, and an audit with a GitHub channel."""

import json
import re
import threading
import zipfile

import pytest
from conftest import ts

from sovittu.cli import app as cli
from sovittu.cli import main
from sovittu.pipeline import extract as ex
from sovittu.pipeline import model as model_mod
from sovittu.pipeline.model import ModelError


def message(text, who="P-aaaa", n=1, reply=False):
    return {"ts": f"{1700000000 + n}.000000", "who": who, "text": text, "reply": reply, "reactions": {}}


def unit(uid, channel, *texts, who="P-aaaa"):
    msgs = [message(t, who=who, n=k, reply=k > 1) for k, t in enumerate(texts, 1)]
    return {
        "id": uid,
        "channel": channel,
        "thread": True,
        "start": "2026-03-04T10:00:00",
        "end": "2026-03-04T11:00:00",
        "messages": msgs,
    }


def record(uid, title="Add a cache", channel="gh.acme.api"):
    n = uid.rsplit(":", 1)[-1]
    return unit(
        uid,
        channel,
        f"Pull request #{n}: {title}\nWhat it does.",
        "Approved the pull request",
        f"Merged pull request #{n}: {title} https://github.com/acme/api/pull/{n}",
    )


def discussion(uid, text="we decided to use SQS"):
    return unit(uid, "gh.acme.api", "Pull request #90: Queue\nMoves jobs.", text)


def slack(uid, text="let's go with Postgres", who="P-aaaa"):
    return unit(uid, "eng", text, who=who)


# 1. is_record


def test_approval_with_a_comment_is_not_a_record():
    """A reviewer's comment on an approval is discussion, so the unit gets the full read."""
    u = unit(
        "R1:1",
        "gh.acme.api",
        "Pull request #3: add v2 routes",
        "Approved the pull request: going forward all endpoints use v2",
    )
    assert not ex.is_record(u)
    assert ex.is_record(unit("R1:2", "gh.acme.api", "Pull request #3: add v2 routes", "Approved the pull request"))


def test_is_record():
    assert ex.is_record(record("C1:1"))
    assert ex.is_record(
        unit("C1:2", "gh.acme.api", "Pull request #3: x", "Approved the pull request", "Merged pull request #3 x")
    )
    assert ex.is_record(unit("C1:3", "gh.acme.api", "Pull request #3: x", "Closed pull request #3: x"))
    assert not ex.is_record(discussion("C1:4", "Why not Redis?"))  # a human comment
    assert not ex.is_record(
        unit("C1:5", "gh.acme.api", "Issue #4: Rate limiting\nPlease design it.", "Approved the pull request")
    )
    assert not ex.is_record(unit("C1:6", "eng", "Pull request #3: x", "Approved the pull request"))  # Slack
    assert not ex.is_record(slack("C1:7"))
    assert not ex.is_record(unit("C1:8", "gh.acme.api"))  # empty


# 2. bots_only


def test_bots_only():
    bot = "bot:github"
    # Only Slack's own notices are skipped; other bot posts carry people's words.
    assert ex.bots_only(
        unit("C1:1", "eng", "added an integration to this channel: Linear", "Reminder: standup", who=bot)
    )
    assert not ex.bots_only(unit("C1:1b", "eng", "PR #12 merged", "Reminder: standup", who=bot))
    assert not ex.bots_only(
        unit("C1:1c", "eng", "Today: migrate billing; owner of the auth rewrite until March", who=bot)
    )
    assert not ex.bots_only(unit("C1:2", "eng", "we decided to ship Friday", who=bot))  # a cue
    assert not ex.bots_only(unit("C1:3", "eng", "I'll look at it", who=bot))
    mixed = unit("C1:4", "eng", "PR merged", "thanks")
    mixed["messages"][0]["who"] = bot
    assert not ex.bots_only(mixed)
    assert not ex.bots_only(unit("C1:5", "gh.acme.api", "Pull request #1: x", who=bot))  # GitHub is never a bot unit
    assert not ex.bots_only(unit("C1:6", "linear.eng", "Issue ENG-1: x", who=bot))
    assert not ex.bots_only(unit("C1:7", "notion.page", "text", who=bot))


# Fakes for extract()


class Fake:
    """A model that records what it was sent and answers from `answer(user, schema)`."""

    def __init__(self, name, answer):
        self.name, self.answer = name, answer
        self.usage = model_mod.Usage()
        self.seen = []
        self.lock = threading.Lock()

    def complete_json(self, system, user, schema, max_tokens=8000):
        with self.lock:
            self.seen.append(user)
            self.usage.calls += 1
        return self.answer(user, schema)


def convs(user):
    """Conversation number → its rendered text."""
    parts = re.split(r"### Conversation (\d+)\n", user)
    return {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}


def keeper(marker):
    """A triage answer keeping the conversations whose text contains `marker`."""

    def answer(user, schema):
        assert "keep" in schema["properties"]
        return {"keep": [k for k, t in convs(user).items() if marker in t]}

    return answer


def main_answer(user, schema):
    assert "candidates" in schema["properties"]
    return {"candidates": []}


def write_units(tmp_path, rows):
    p = tmp_path / "units.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    cache = tmp_path / "cache"
    cache.mkdir(exist_ok=True)
    return p, cache


def run(tmp_path, rows, main, tri, **kw):
    p, cache = write_units(tmp_path, rows)
    return ex.extract(p, cache, main, quiet=True, emoji_table={}, triage_model=tri, **kw), cache


def sent_ids(model):
    return sorted(set(re.findall(r"Pull request #(\d+):", "\n".join(model.seen))))


# 3. extract with triage


def test_triage_keeps_some_records_and_passes_over_the_rest(tmp_path):
    rows = [
        record("C1:1", "Add a cache"),
        record("C1:2", "Open questions: Redis or not"),
        record("C1:3", "Fix typo"),
        discussion("C1:4"),
        slack("C1:5"),
    ]
    main, tri = Fake("fake:main", main_answer), Fake("fake:tri", keeper("Open questions"))
    res, cache = run(tmp_path, rows, main, tri)
    assert res.records == 3 and res.triaged == 3 and res.passed_over == 2 and res.triage_calls == 1
    # non-records never go to triage; only the kept record and the non-records get the full read
    assert len(tri.seen) == 1 and "#90" not in tri.seen[0] and "Postgres" not in tri.seen[0]
    full = "\n".join(main.seen)
    assert "Open questions: Redis" in full and "Add a cache" not in full and "Fix typo" not in full
    assert "Queue" in full and "Postgres" in full
    assert res.sent == 3
    assert len(list((cache / "triage").glob("*.json"))) == 3


def test_triage_answers_are_cached_and_extraction_cache_skips_triage(tmp_path):
    rows = [record("C1:1", "Add a cache"), record("C1:2", "Open questions: Redis or not")]
    main, tri = Fake("fake:main", main_answer), Fake("fake:tri", keeper("Open questions"))
    run(tmp_path, rows, main, tri)
    # second run: the kept record is in the extraction cache, the other has a cached triage answer
    main2, tri2 = Fake("fake:main", main_answer), Fake("fake:tri", keeper("Open questions"))
    res, cache = run(tmp_path, rows, main2, tri2)
    assert tri2.seen == [] and main2.seen == []
    assert res.triage_calls == 0 and res.cached == 1
    assert res.records == 1 and res.triaged == 0 and res.passed_over == 1  # the cached "nothing" still counts
    # a record already in the extraction cache is not triaged at all
    (cache / "triage").rename(tmp_path / "gone")
    tri3 = Fake("fake:tri", keeper("Open questions"))
    res = ex.extract(
        tmp_path / "units.jsonl", cache, Fake("fake:main", main_answer), quiet=True, emoji_table={}, triage_model=tri3
    )
    assert (
        res.records == 1
        and len(tri3.seen) == 1
        and "Add a cache" in tri3.seen[0]
        and "Open questions" not in tri3.seen[0]
    )


def test_triage_is_keyed_by_the_triage_model(tmp_path):
    rows = [record("C1:1", "Fix typo")]
    run(tmp_path, rows, Fake("fake:main", main_answer), Fake("fake:tri-a", keeper("zzz")))
    tri_b = Fake("fake:tri-b", keeper("zzz"))
    res, _ = run(tmp_path, rows, Fake("fake:main", main_answer), tri_b)
    assert len(tri_b.seen) == 1 and res.triaged == 1


def test_triage_batches_respect_units_and_chars(tmp_path, monkeypatch):
    rows = [record(f"C1:{k}", f"Change number {k}") for k in range(1, 8)]
    monkeypatch.setattr(ex, "TRIAGE_UNITS", 3)
    tri = Fake("fake:tri", keeper("zzz"))
    res, _ = run(tmp_path, rows, Fake("fake:main", main_answer), tri)
    assert res.triage_calls == 3 and res.passed_over == 7
    assert sorted(len(convs(u)) for u in tri.seen) == [1, 3, 3]
    # by characters: each record is about this big, so two don't fit in one call
    size = len(ex.render(rows[0], {}))
    monkeypatch.setattr(ex, "TRIAGE_UNITS", 20)
    monkeypatch.setattr(ex, "TRIAGE_CHARS", size * 2 - 1)
    tri = Fake("fake:tri", keeper("zzz"))
    rows = [record(f"C2:{k}", f"Change number {k}") for k in range(1, 5)]
    (tmp_path / "b").mkdir()
    res, _ = run(tmp_path / "b", rows, Fake("fake:main", main_answer), tri)
    assert max(len(convs(u)) for u in tri.seen) == 1 and len(tri.seen) == 4


def test_a_triage_batch_that_fails_is_read_in_full(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "TRIAGE_UNITS", 2)
    rows = [record(f"C1:{k}", f"Change number {k}") for k in range(1, 5)]

    def answer(user, schema):
        if "Change number 1" in user or "Change number 2" in user:
            raise ModelError("overloaded")
        return {"keep": []}

    main, tri = Fake("fake:main", main_answer), Fake("fake:tri", answer)
    res, cache = run(tmp_path, rows, main, tri)
    # the first batch (1, 2) fails open: both reach the main model; the second batch (3, 4) is dropped
    assert res.passed_over == 2 and res.triage_calls == 1 and res.triaged == 2
    assert sent_ids(main) == ["1", "2"]
    assert len(list((cache / "triage").glob("*.json"))) == 2  # failures are not cached


def test_a_bad_triage_answer_is_read_in_full(tmp_path):
    rows = [record("C1:1", "Fix typo")]

    def broken(user, schema):
        raise ValueError("not json")

    main = Fake("fake:main", main_answer)
    res, _ = run(tmp_path, rows, main, Fake("fake:tri", broken))
    assert sent_ids(main) == ["1"] and res.passed_over == 0


@pytest.mark.parametrize("answer", [{}, {"keep": None}, {"keep": ["1"]}, {"keep": [True]}])
def test_an_unreadable_keep_list_is_read_in_full_and_not_cached(tmp_path, answer):
    """A malformed answer must not drop the batch, nor be cached as "nothing here"."""
    rows = [record("C1:1"), record("C1:2")]
    main = Fake("fake:main", main_answer)
    res, cache = run(tmp_path, rows, main, Fake("fake:tri", lambda user, schema: answer))
    assert sent_ids(main) == ["1", "2"] and res.passed_over == 0
    assert not list((cache / "triage").glob("*.json"))


def test_a_fatal_triage_error_propagates(tmp_path):
    def bad_key(user, schema):
        raise ModelError("bad key", fatal=True)

    main = Fake("fake:main", main_answer)
    with pytest.raises(ModelError, match="bad key"):
        run(tmp_path, [record("C1:1")], main, Fake("fake:tri", bad_key))
    assert main.seen == []


def test_without_a_triage_model_everything_is_sent(tmp_path):
    rows = [record("C1:1"), record("C1:2"), slack("C1:3")]
    main = Fake("fake:main", main_answer)
    res, cache = run(tmp_path, rows, main, None)
    assert res.sent == 3 and res.records == 0 and res.passed_over == 0 and res.triage_calls == 0
    assert not (cache / "triage").exists()


def test_bot_units_are_counted_and_not_sent(tmp_path):
    rows = [unit("C1:1", "eng", "Reminder: standup", who="bot:slackbot"), slack("C1:2")]
    main = Fake("fake:main", main_answer)
    res, _ = run(tmp_path, rows, main, None)
    assert res.bots == 1 and res.sent == 1 and "Reminder" not in "\n".join(main.seen)


def test_kept_records_are_read_in_the_order_of_the_units(tmp_path):
    rows = [record("C1:1", "Open questions: A"), slack("C1:2"), record("C1:3", "Open questions: B")]
    main = Fake("fake:main", main_answer)
    run(tmp_path, rows, main, Fake("fake:tri", keeper("Open questions")))
    text = main.seen[0]
    assert text.index("Open questions: A") < text.index("Postgres") < text.index("Open questions: B")


# 4. triage_spec


class Args:
    def __init__(self, **kw):
        self.model = self.extract_model = self.triage_model = None
        self.no_triage = False
        self.__dict__.update(kw)


@pytest.fixture
def no_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


def test_triage_spec(no_key, monkeypatch):
    assert cli.triage_spec(Args(model="anthropic:claude-opus-5-5", no_triage=True, triage_model="local:x")) is None
    assert cli.triage_spec(Args(model="anthropic:claude-opus-5-5", triage_model="local:tiny")) == "local:tiny"
    assert cli.triage_spec(Args(model="anthropic:claude-opus-5-5")) == "anthropic:claude-haiku-5-5"
    assert cli.triage_spec(Args(model="local:llama")) is None
    assert cli.triage_spec(Args(model="anthropic:claude-opus-5-5", extract_model="local:llama")) is None
    assert (
        cli.triage_spec(Args(model="local:llama", extract_model="anthropic:claude-sonnet-5-5"))
        == "anthropic:claude-haiku-5-5"
    )
    assert cli.triage_spec(Args()) is None  # no model, no key
    assert cli.triage_spec(Args(model="bogus")) is None
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert cli.triage_spec(Args()) == "anthropic:claude-haiku-5-5"
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "tok")
    assert cli.triage_spec(Args()) == "anthropic:claude-haiku-5-5"


def test_elapsed(monkeypatch):
    from sovittu.cli import text

    now = 1000.0
    monkeypatch.setattr(text.time, "monotonic", lambda: now)
    assert text.elapsed(now - 7) == "7s"
    assert text.elapsed(now - 59.4) == "59s"
    assert text.elapsed(now - 60) == "1m 00s"
    assert text.elapsed(now - 125) == "2m 05s"


def test_stages_time_each_step(monkeypatch):
    from sovittu.cli import text

    clock = iter([100.0, 107.0, 232.0, 240.0])
    monkeypatch.setattr(text.time, "monotonic", lambda: next(clock))
    s = text.Stages()
    assert s.lap("finding") == " · 7s"
    assert s.lap("grouping") == " · 2m 05s"
    assert s.laps == [("finding", 7.0), ("grouping", 125.0)]
    assert s.total() == 140.0


def test_parser_has_the_triage_flags():
    a = cli.build_parser().parse_args(["audit", "x.zip", "--triage-model", "local:m", "--no-triage"])
    assert a.triage_model == "local:m" and a.no_triage is True


# 5. an audit over a workspace with a GitHub channel


def github_export(tmp_path):
    t = ts("2026-02-02T10:00")
    files = {
        "gh.acme.api/2026-02-02.json": [
            {
                "type": "message",
                "user": "U1",
                "ts": t,
                "thread_ts": t,
                "text": "Pull request #3: Add a cache\nCaches reads.",
            },
            {
                "type": "message",
                "user": "U2",
                "ts": ts("2026-02-02T11:00"),
                "thread_ts": t,
                "text": "Approved the pull request",
            },
            {
                "type": "message",
                "user": "U2",
                "ts": ts("2026-02-02T12:00"),
                "thread_ts": t,
                "text": "Merged pull request #3: Add a cache https://github.com/acme/api/pull/3",
            },
        ],
        "eng/2026-02-03.json": [
            {"type": "message", "user": "U1", "ts": ts("2026-02-03T10:00"), "text": "let's go with Postgres"}
        ],
    }
    p = tmp_path / "export.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("channels.json", json.dumps([{"id": "C1", "name": "eng"}, {"id": "C9", "name": "gh.acme.api"}]))
        z.writestr(
            "users.json",
            json.dumps(
                [
                    {
                        "id": "U1",
                        "name": "sarah",
                        "real_name": "Sarah Lee",
                        "profile": {"real_name": "Sarah Lee", "display_name": "sarah"},
                    },
                    {
                        "id": "U2",
                        "name": "will.k",
                        "real_name": "Will Kim",
                        "profile": {"real_name": "Will Kim", "display_name": "Will"},
                    },
                ]
            ),
        )
        for name, msgs in files.items():
            z.writestr(name, json.dumps(msgs))
    return p


def audit_with_github(tmp_path, monkeypatch, *flags):
    loaded = {}

    def load(spec):
        loaded[spec] = Fake(
            f"fake:{spec}",
            lambda user, schema: (
                {"keep": []}
                if "keep" in schema["properties"]
                else {"candidates": []}
                if "candidates" in schema["properties"]
                else {"relation": "different"}
            ),
        )
        return loaded[spec]

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(model_mod, "load", load)
    rc = main(
        [
            "audit",
            str(github_export(tmp_path)),
            "--channels",
            "eng,gh.acme.api",
            "--since",
            "2026-01-01",
            "--until",
            "2026-12-31",
            "--model",
            "anthropic:claude-opus-5-5",
            *flags,
        ]
    )
    return rc, loaded


def test_audit_sorts_pull_request_descriptions(tmp_path, monkeypatch, capsys):
    rc, loaded = audit_with_github(tmp_path, monkeypatch)
    out = capsys.readouterr().out
    assert rc == 0
    assert "sorting pull request descriptions: fake:anthropic:claude-haiku-5-5" in out
    assert "Sorting pull request descriptions: 1 of 1 hold nothing to read in full (1 call, 0 from cache)" in out
    tri = loaded["anthropic:claude-haiku-5-5"]
    assert len(tri.seen) == 1 and "Add a cache" in tri.seen[0] and "Postgres" not in tri.seen[0]
    main_seen = "\n".join(loaded["anthropic:claude-opus-5-5"].seen)
    assert "Add a cache" not in main_seen and "Postgres" in main_seen


def test_audit_no_triage_reads_everything(tmp_path, monkeypatch, capsys):
    rc, loaded = audit_with_github(tmp_path, monkeypatch, "--no-triage")
    out = capsys.readouterr().out
    assert rc == 0 and "Sorting pull request descriptions" not in out and "sorting pull request" not in out
    assert "anthropic:claude-haiku-5-5" not in loaded
    assert "Add a cache" in "\n".join(loaded["anthropic:claude-opus-5-5"].seen)
