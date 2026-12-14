"""The benchmark's scenario, scorer and runner, with fake models."""

import json
import re
from datetime import date

import pytest

from bench import run as bench_run
from bench import scenario
from bench.score import score
from sovittu.inputs.export import SlackExport
from sovittu.pipeline import group as group_mod
from sovittu.pipeline import model as model_mod
from sovittu.pipeline.prepare import prepare, select_channels

_CONV = re.compile(r"^### Conversation (\d+)\n", re.M)
_WHERE = re.compile(r"^Channel: #(\S+).*\nFrom (\S+) ", re.M)


@pytest.fixture
def built(tmp_path):
    path = tmp_path / "export.zip"
    key = scenario.build(path)
    home = tmp_path / "home"
    with SlackExport(path) as export:
        prepared = prepare(
            export,
            select_channels(export, ["all"], []),
            date.fromisoformat(scenario.SINCE),
            date.fromisoformat(scenario.UNTIL),
            home,
            read_images=False,
        )
    return key, prepared


def test_every_label_lies_in_one_conversation(built):
    key, prepared = built
    rows = [json.loads(line) for line in prepared.units_path.read_text().splitlines()]
    unit_of = {m["ts"]: r["id"] for r in rows for m in r["messages"]}
    assert prepared.messages == key.messages
    assert prepared.units == key.conversations  # one unit per conversation
    for item in key.items:
        assert {unit_of[ts] for ts in item.sources} and len({unit_of[ts] for ts in item.sources}) == 1, item.id


def test_scenario_is_pseudonymized_and_leak_free(built):
    _, prepared = built
    text = prepared.units_path.read_text()
    for _, _handle, real in scenario.PEOPLE:
        for name in (real, real.split()[0]):
            assert not re.search(rf"\b{re.escape(name)}\b", text), name
    assert not prepared.leaks.hits


def test_the_key_has_every_kind_of_item():
    kinds = {lab["kind"] for *_, labels in scenario.CONVERSATIONS for lab in labels}
    assert kinds == {"D", "C", "Q", "N"}


class FakeModel:
    """Answers from the answer key, or as told by `pick`."""

    name = "local:fake"

    def __init__(self, key, pick):
        self.key, self.pick = key, pick
        self.usage = model_mod.Usage()
        # Each conversation's messages in order, found by its channel and start time,
        # which is how the prompt shows it (messages appear as m1, m2, ...).
        by_conv = {}
        for ts, conv in key.conversation_of.items():
            by_conv.setdefault(conv, []).append(ts)
        self.order = {}
        for conv_id, channel, start, *_ in scenario.CONVERSATIONS:
            self.order[(channel, start.replace(" ", "T"))] = sorted(by_conv[conv_id], key=float)

    def complete_json(self, system, user, schema, max_tokens=8000):
        self.usage.calls += 1
        out = []
        parts = _CONV.split(user)[1:]
        for number, body in zip(parts[::2], parts[1::2], strict=True):
            where = _WHERE.search(body)
            order = self.order[(where[1], where[2])]
            ids = {ts: f"m{k}" for k, ts in enumerate(order, 1)}
            for c in self.pick(self.key, set(order)):
                out.append({**c, "sources": [ids[ts] for ts in c["sources"]], "conversation": int(number)})
        return {"candidates": out}


def _cand(type_, sources, stance="new", subject="a subject", statement="a statement", **extra):
    return {
        "type": type_,
        "subject": subject,
        "statement": statement,
        "scope": "",
        "topic": "process",
        "systems": [],
        "made_by": "",
        "stance": stance,
        "confidence": "high",
        "sources": sorted(sources),
        "debtor": "",
        "creditor": "",
        "owed": "the work" if type_ == "commitment" else "",
        "due": extra.get("due", ""),
    }


def _subject(key, item):
    """One subject per decision and everything that revisits it, so grouping joins them."""
    return scenario.chain_root(key, item.reopens or item.conversation).replace("-", " ") + f" {item.kind}"


def perfect(key, stamps):
    return [
        _cand(
            i.kind,
            i.sources,
            i.stances[0] if i.stances else "new",
            subject=_subject(key, i),
            statement=i.id,
            due=i.due,
        )
        for i in key.items
        if i.kind != "none" and i.required and i.sources <= stamps
    ]


def everything(key, stamps):
    return [_cand("decision", [ts]) for ts in stamps]


def _run(monkeypatch, tmp_path, pick):
    key = scenario.build(tmp_path / "key.zip")  # the same ts values as every build
    monkeypatch.setattr(model_mod, "load", lambda spec: FakeModel(key, pick))
    work = tmp_path / "work"
    work.mkdir()
    return bench_run.run_once("local:fake", work)


def test_a_perfect_model_scores_full_marks(monkeypatch, tmp_path):
    s, info = _run(monkeypatch, tmp_path, perfect)
    assert (s.precision, s.recall) == (1.0, 1.0), (s.misses, s.false_positives)
    assert s.negatives_hit == 0 and s.stance[0] == s.stance[1]
    assert s.reopenings[0] == s.reopenings[1] >= 10 and not s.false_reopenings, s.false_reopenings
    assert info["calls"] >= 1 and info["failed_units"] == 0


def _grouped(key, candidates):
    clusters, _ = group_mod.group([dict(c, id=f"c{n}", ts=min(c["sources"])) for n, c in enumerate(candidates)], None)
    return score(key, candidates, clusters)


def _item(key, item_id):
    return next(i for i in key.items if i.id == item_id)


def test_a_revisit_counts_when_grouped_with_its_decision_whatever_its_stance(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    made, undone = _item(key, "eng-reviews#0"), _item(key, "eng-reviews-undo#0")
    for stance in ("reverses", "new"):  # grouping counts a later, different "new" decision too
        s = _grouped(
            key,
            [
                _cand("decision", made.sources, subject="billing approvals", statement="two approvals"),
                _cand("decision", undone.sources, stance, subject="billing approvals", statement="one approval"),
            ],
        )
        assert s.reopenings[0] == 1 and not s.false_reopenings, stance


def test_a_revisit_reported_as_a_question_is_not_a_reopening(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    made, doubt = _item(key, "eng-db#0"), _item(key, "eng-db-doubt#0")
    s = _grouped(
        key,
        [
            _cand("decision", made.sources, subject="primary database", statement="use Postgres"),
            _cand("question", doubt.sources, subject="primary database", statement="still sure about Postgres?"),
        ],
    )
    assert s.tp == 2 and s.reopenings[0] == 0  # found, but the report shows no reopening


def test_a_reopening_of_the_wrong_decision_is_false(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    made, backups = _item(key, "eng-db#0"), _item(key, "eng-db-backups#0")
    s = _grouped(
        key,
        [
            _cand("decision", made.sources, subject="postgres", statement="the service uses Postgres"),
            _cand("decision", backups.sources, subject="postgres", statement="nightly backups, kept 30 days"),
        ],
    )
    assert s.false_reopenings == ["nightly backups, kept 30 days"]


def test_every_revisit_names_an_earlier_decision(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    revisits = [i for i in key.items if i.reopens]
    assert len(revisits) >= 12
    for item in revisits:
        assert scenario.first_decision(key, scenario.chain_root(key, item.reopens)) is not None


def test_a_silent_model_finds_nothing_and_reports_nothing_wrong(monkeypatch, tmp_path):
    s, _ = _run(monkeypatch, tmp_path, lambda key, stamps: [])
    assert (
        s.recall == 0.0 and s.fp == 0 and s.fn == sum(1 for i in scenario.build(tmp_path / "k.zip").items if i.required)
    )


def test_a_model_that_reports_everything_hits_every_hard_negative(monkeypatch, tmp_path):
    s, _ = _run(monkeypatch, tmp_path, everything)
    assert s.negatives_hit == s.negatives > 0
    assert s.precision < 0.7
    assert any("hard negative" in why for _, why in s.false_positives)


def test_wrong_type_is_a_false_positive_and_a_miss(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    item = next(i for i in key.items if i.kind == "question" and i.required)
    s = score(key, [_cand("commitment", item.sources)])
    assert s.tp == 0 and s.fp == 1 and item.id in s.misses
    assert s.confusion["question"]["commitment"] == 1


def test_a_second_candidate_for_the_same_item_is_a_duplicate(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    alone = [
        i
        for i in key.items
        if i.kind == "decision" and i.required and not any(j is not i and j.sources & i.sources for j in key.items)
    ]
    item = alone[0]
    s = score(key, [_cand("decision", item.sources), _cand("decision", item.sources)])
    assert (s.tp, s.fp, s.duplicates) == (1, 0, 1)


def test_an_accepted_alternative_type_counts(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    item = next(i for i in key.items if len(i.accepted) > 1 and i.required)
    s = score(key, [_cand(item.accepted[1], item.sources)])
    assert s.tp == 1 and s.fp == 0


def test_lenient_score_forgives_a_wrong_message_in_the_right_conversation(tmp_path):
    key = scenario.build(tmp_path / "e.zip")
    item = next(i for i in key.items if i.id == "general-allhands#0")
    thanks = {ts for ts, conv in key.conversation_of.items() if conv == "general-allhands"} - item.sources
    s = score(key, [_cand("decision", thanks)])  # cites "Thank you!" instead of the announcement
    assert (s.tp, s.fp, s.rescued) == (0, 1, 1)
    assert s.lenient_recall > s.recall and s.lenient_precision == 1.0
