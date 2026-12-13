"""Labels and the one proof status each decision or commitment gets."""

from datetime import date

import pytest

from sovittu.pipeline import classify as c
from sovittu.pipeline import evidence as ev
from sovittu.pipeline.group import Cluster
from sovittu.pipeline.model import ModelError, Usage

UNTIL = date(2026, 12, 31)
JAN = "1767312000"  # 2026-01-02
LATE = "1798243200"  # 2026-12-26


def cl(kind="decision", ts=JAN, due="", statement="Use Postgres", channel="eng"):
    return Cluster(
        id="K",
        type=kind,
        candidates=[
            {
                "id": "x",
                "type": kind,
                "subject": "db",
                "statement": statement,
                "systems": ["Postgres"],
                "ts": ts,
                "due": due,
                "channel": channel,
                "unit": "U",
                "sources": [ts],
            }
        ],
    )


def lab(kind="change", proof="github", real=True, tool=""):
    return c.Labels("engineering", kind, proof, tool, real)


@pytest.mark.parametrize("state,want", [(ev.FOUND, c.DONE), (ev.CONTRARY, c.REVERSED)])
def test_proof_seen_wins_over_every_label(state, want):
    for L in (lab(), lab("choice", "nowhere"), lab(real=False), None):
        assert c.status(cl(), ev.Evidence(state=state), L, UNTIL) == want


def test_no_proof_says_why():
    none = ev.Evidence()
    assert c.status(cl(), none, lab(real=False), UNTIL) == c.NOT_DECISION
    assert c.status(cl(), none, lab("choice", "nowhere"), UNTIL) == c.NO_ACTION
    assert c.status(cl(), none, lab("rule", "slack"), UNTIL) == c.NO_ACTION
    assert c.status(cl(), none, lab("change", "elsewhere", tool="Payroll Tool"), UNTIL) == c.OUTSIDE
    assert c.status(cl(ts=LATE), none, lab(), UNTIL) == c.TOO_EARLY
    assert c.status(cl("commitment", due="2027-02-01"), none, lab("plan"), UNTIL) == c.TOO_EARLY
    assert c.status(cl(), none, lab(), UNTIL) == c.NOT_FOUND
    assert c.status(cl(), none, None, UNTIL) == c.NOT_CHECKED  # unlabelled: claim nothing


def test_a_commitment_is_never_no_action():
    """Commitments are always work: a mislabelled "choice" still needs proof."""
    assert c.status(cl("commitment"), ev.Evidence(), lab("choice", "github"), UNTIL) == c.NOT_FOUND


def test_every_status_has_a_meaning_and_only_three_are_checkable():
    assert set(c.CHECKABLE) == {c.DONE, c.REVERSED, c.NOT_FOUND} and set(c.CHECKABLE) <= set(c.STATUS)
    assert len(c.STATUS) == 8 and all(c.STATUS.values())


def test_labels_are_read_only_from_the_closed_lists():
    assert (
        c.Labels.read(
            {
                "area": "engineering",
                "kind": "change",
                "proof": "github",
                "tool": "x",
                "title": "Short title",
                "line": "A short line.",
                "real": True,
            }
        ).tool
        == ""
    )
    assert (
        c.Labels.read(
            {
                "area": "engineering",
                "kind": "change",
                "proof": "elsewhere",
                "tool": " AWS  console ",
                "title": "Short title",
                "line": "A short line.",
                "real": True,
            }
        ).tool
        == "AWS console"
    )
    for bad in (
        {
            "area": "eng",
            "kind": "change",
            "proof": "github",
            "title": "Short title",
            "line": "A short line.",
            "real": True,
        },
        {
            "area": "engineering",
            "kind": "decide",
            "proof": "github",
            "title": "Short title",
            "line": "A short line.",
            "real": True,
        },
        {
            "area": "engineering",
            "kind": "change",
            "proof": "jira",
            "title": "Short title",
            "line": "A short line.",
            "real": True,
        },
        {
            "area": "engineering",
            "kind": "change",
            "proof": "github",
            "title": "Short title",
            "line": "A short line.",
            "real": "yes",
        },
        None,
        "x",
    ):
        assert c.Labels.read(bad) is None


def test_sources_read_from_channel_names():
    assert c.sources_read(["eng", "gh.a.b", "notion.pages"]) == ["slack", "github", "notion"]
    assert c.sources_read(["gh.a.b"]) == ["github"]


class Fake:
    name = "fake"

    def __init__(self, answer):
        self.answer, self.usage, self.calls = answer, Usage(), 0

    def complete_json(self, system, user, schema, max_tokens=8000):
        self.calls += 1
        return self.answer(user)


def test_label_asks_once_caches_and_moves_unread_sources_elsewhere(monkeypatch):
    items = [cl(statement=f"Decision {k}") for k in range(3)] + [cl("question")]
    for k, x in enumerate(items):
        x.id = f"K{k}"
    store = {}
    m = Fake(
        lambda user: {
            "labels": [
                {
                    "item": n,
                    "area": "product",
                    "kind": "change",
                    "proof": "linear",
                    "tool": "",
                    "title": "Short title",
                    "line": "A short line.",
                    "real": True,
                }
                for n in (1, 2, 3)
            ]
        }
    )
    s = c.label(items, ["slack", "github"], m, store)
    assert s.asked == 3 and m.calls == 1  # the answer named items 1-3 only: the question is left for next run
    got = c.labels_of(items[0], ["slack", "github"], store)
    assert got.proof == "elsewhere" and got.tool == "Linear"  # Linear wasn't read: its proof can't be seen
    again = c.label(items, ["slack", "github"], m, store)
    assert again.cached == 3 and again.asked == 1 and m.calls == 2  # only the question is asked again
    assert (
        c.labels_of(items[3], ["slack", "github"], store).kind == "choice"
    )  # labelled, with an area; a question is a choice


def test_label_failures_leave_items_unlabelled_and_fatal_errors_propagate():
    store = {}

    def broken(user):
        raise ModelError("overloaded")

    s = c.label([cl()], ["slack"], Fake(broken), store)
    assert s.failed == 1 and not store

    def fatal(user):
        raise ModelError("bad key", fatal=True)

    with pytest.raises(ModelError):
        c.label([cl()], ["slack"], Fake(fatal), store)
    bad = Fake(
        lambda user: {
            "labels": [
                {
                    "item": 1,
                    "area": "nope",
                    "kind": "change",
                    "proof": "slack",
                    "tool": "",
                    "title": "Short title",
                    "line": "A short line.",
                    "real": True,
                }
            ]
        }
    )
    assert c.label([cl()], ["slack"], bad, store).failed == 1 and not store


def test_a_due_date_decides_too_early():
    """Past due is checkable even when made recently; due after the period is too early."""
    recent_past_due = cl("commitment", ts=LATE, due="2026-12-28")
    assert c.status(recent_past_due, ev.Evidence(), lab("plan"), UNTIL) == c.NOT_FOUND
    assert c.status(cl("commitment", ts=JAN, due="2027-01-05"), ev.Evidence(), lab("plan"), UNTIL) == c.TOO_EARLY


def test_contradictory_labels_are_not_read():
    """A change or plan whose proof shows nowhere contradicts itself: it is asked again."""
    assert (
        c.Labels.read(
            {
                "area": "product",
                "kind": "change",
                "proof": "nowhere",
                "tool": "",
                "title": "Short title",
                "line": "A short line.",
                "real": True,
            }
        )
        is None
    )
    assert c.Labels.read(
        {
            "area": "product",
            "kind": "choice",
            "proof": "nowhere",
            "tool": "",
            "title": "Short title",
            "line": "A short line.",
            "real": True,
        }
    )


def test_commitments_and_questions_get_consistent_kinds():
    items = [cl("commitment", statement="Fix it"), cl("question", statement="Should we?")]
    items[1].id = "Q"
    store = {}
    m = Fake(
        lambda user: {
            "labels": [
                {
                    "item": n,
                    "area": "product",
                    "kind": "rule",
                    "proof": "slack",
                    "tool": "",
                    "title": "Short title",
                    "line": "A short line.",
                    "real": True,
                }
                for n in (1, 2)
            ]
        }
    )
    c.label(items, ["slack"], m, store)
    assert c.labels_of(items[0], ["slack"], store).kind == "plan"  # a commitment is always work
    q = c.labels_of(items[1], ["slack"], store)
    assert q.kind == "choice" and q.proof == "nowhere"


def test_labels_survive_a_merge_that_changes_the_first_statement():
    a, b = cl(statement="Use Postgres"), cl(statement="Postgres it is", ts=str(int(JAN) - 86400))
    store = {
        c.key(a, ["slack"]): {
            "area": "engineering",
            "kind": "change",
            "proof": "slack",
            "tool": "",
            "title": "Short title",
            "line": "A short line.",
            "real": True,
            "p": c.PROMPT_VERSION,
        }
    }
    merged = Cluster(id="K", type="decision", candidates=b.candidates + a.candidates)  # b is now first
    assert c.labels_of(merged, ["slack"], store).area == "engineering"


def test_confirming_in_review_overrides_not_a_decision():
    assert c.status(cl(), ev.Evidence(), lab(real=False), UNTIL) == c.NOT_DECISION
    assert c.status(cl(), ev.Evidence(), lab(real=False), UNTIL, confirmed=True) == c.NOT_FOUND
