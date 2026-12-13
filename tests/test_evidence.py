"""Evidence step: candidates, model verdicts, and the states built from them."""

import json
import re
import threading
import time

import pytest

from sovittu.analysis import results
from sovittu.pipeline import evidence
from sovittu.pipeline.evidence import Candidate, assess_one, candidates, verdict_key, verify
from sovittu.pipeline.group import Cluster
from sovittu.pipeline.model import ModelError, Usage

DAY = 86400
T0 = 1_000_000  # the decision's time
EMOJI = {"white_check_mark": "done", "x": "blocked"}


def msg(ts, text, reactions=None):
    return {"ts": f"{ts}.0", "who": "P-aaaa", "reply": False, "text": text, "reactions": reactions or {}}


def unit(uid, *messages, channel="eng"):
    return {"id": uid, "channel": channel, "thread": True, "messages": list(messages)}


def cand(statement, subject=None, systems=(), ts=T0, uid="D", stance="decides", ctype="decision"):
    return {
        "id": f"{uid}-{ts}",
        "type": ctype,
        "subject": subject or statement,
        "statement": statement,
        "scope": "",
        "systems": list(systems),
        "stance": stance,
        "ts": f"{ts}.0",
        "unit": uid,
        "channel": "eng",
        "sources": [f"{ts}.0"],
    }


def cluster(*cands, ctype="decision"):
    return Cluster(id="K1", type=ctype, candidates=list(cands))


def filler(n=300):
    """Unrelated chatter in which slack, dev and prod are common words."""
    return [unit("F", *[msg(i + 1, f"slack dev prod chatter {i}") for i in range(n)], channel="chat")]


def world(*rows, emoji=None):
    rows = list(rows) + filler()
    return {r["id"]: r for r in rows}, evidence._Index(rows, emoji if emoji is not None else {})


def decision(statement="Share team secrets through Vault instead of slack", systems=("Vault",), **kw):
    return cluster(cand(statement, systems=systems, **kw))


def own_unit(*extra):
    return unit("D", msg(T0, "we decided it"), *extra)


class FakeModel:
    """Answers each item with rule(label, line) -> (verdict, why)."""

    name = "fake"

    def __init__(self, rule=lambda label, line: ("done", "shows it")):
        self.rule, self.usage, self.calls, self.lock = rule, Usage(), [], threading.Lock()

    def complete_json(self, system, user, schema, max_tokens=0):
        with self.lock:
            self.calls.append(user)
        out = []
        for m in re.finditer(r"^\[(D\d+\.\d+)\] (.*)$", user, re.M):
            v, why = self.rule(m[1], m[2])
            out.append({"item": m[1], "verdict": v, "why": why})
        return {"verdicts": out}


def thread_cl(*extra):
    """A decision whose own thread has later messages; returns (cluster, by_unit, index)."""
    by_unit, index = world(own_unit(*extra))
    return decision(), by_unit, index


# 1 -----------------------------------------------------------------------


def test_common_words_alone_do_not_make_a_candidate():
    """A message sharing only 'slack' is not a candidate; one naming Vault is."""
    by_unit, index = world(
        unit("E1", msg(T0 + 100, "posted the slack announcement")),
        unit("E2", msg(T0 + 200, "rotated the Vault keys")),
    )
    got = candidates(decision(), by_unit, index, 30)
    assert [c.unit for c in got] == ["E2"]


# 2 -----------------------------------------------------------------------

STATEMENT = "Adopt vaultwarden rotation policy"


def long_text(gap):
    pad = " ".join(["padding"] * 60)  # ~480 characters
    return f"Release notes\n{pad} vaultwarden {pad if gap else ''} rotation {pad}"


def test_long_message_needs_matching_words_close_together():
    """Two rare words 500+ characters apart do not match; adjacent ones do."""
    by_unit, index = world(unit("E1", msg(T0 + 10, long_text(True))), unit("E2", msg(T0 + 20, long_text(False))))
    got = candidates(decision(STATEMENT, systems=()), by_unit, index, 30)
    assert [c.unit for c in got] == ["E2"]


def test_snippet_is_bounded_and_holds_the_match():
    """The model reads at most about SNIPPET characters, around the matching words."""
    by_unit, index = world(unit("E2", msg(T0 + 20, long_text(False))))
    (c,) = candidates(decision(STATEMENT, systems=()), by_unit, index, 30)
    assert len(c.snippet) <= evidence.SNIPPET + 10
    assert "vaultwarden" in c.snippet and "rotation" in c.snippet


# 3 -----------------------------------------------------------------------


def test_system_name_words_must_be_adjacent():
    """'Object Storage' with its words far apart is not a mention of the system."""
    apart = "object " + "filler " * 80 + "storage"
    by_unit, index = world(unit("E1", msg(T0 + 10, apart)), unit("E2", msg(T0 + 20, "the object storage is up")))
    got = candidates(decision("Move to Object Storage", systems=("Object Storage",)), by_unit, index, 30)
    assert [c.unit for c in got] == ["E2"]


# 4 -----------------------------------------------------------------------


def test_own_unit_sources_and_horizon_are_excluded():
    """Earlier messages, the decision's own sources, and anything past the horizon never count."""
    own = own_unit(
        msg(T0 - 50, "Vault migration shipped https://github.com/a/b/pull/1"),
        msg(T0 + 50, "Vault migration shipped"),
    )
    cl = cluster(cand("Share team secrets through Vault instead of slack", systems=["Vault"]))
    cl.candidates[0]["sources"] = [f"{T0}.0", f"{T0 + 50}.0"]
    by_unit, index = world(own, unit("E1", msg(T0 + 8 * DAY, "Vault keys is live")))
    assert candidates(cl, by_unit, index, 7) == []
    assert [c.unit for c in candidates(cl, by_unit, index, 9)] == ["E1"]


# 5 -----------------------------------------------------------------------


def verdicts_for(cl, by_unit, index, mapping):
    """{key: verdict} giving each candidate (by unit) the verdict mapping[unit]."""
    out = {}
    for c in candidates(cl, by_unit, index, 30):
        v = mapping.get((c.unit, c.ts))
        if v:
            out[verdict_key(cl, c)] = {"p": evidence.PROMPT_VERSION, **v}
    return out


def test_no_verdicts_means_none_and_unchecked():
    """Without verdicts nothing is found, and every candidate is unchecked."""
    cl, by_unit, index = thread_cl(
        msg(T0 + DAY, "shipped https://github.com/a/b/pull/1"), msg(T0 + 2 * DAY, "also merged")
    )
    ev = assess_one(cl, by_unit, index, 30, {})
    assert ev.state == "none" and ev.unchecked == 2 and ev.items == []


def test_done_verdict_is_found_with_days_and_why():
    """A done verdict gives found, the days since the decision, and the model's why."""
    cl, by_unit, index = thread_cl(msg(T0 + 2 * DAY, "shipped https://github.com/a/b/pull/1"))
    v = verdicts_for(cl, by_unit, index, {("D", f"{T0 + 2 * DAY}.0"): {"v": "done", "why": "merges it"}})
    ev = assess_one(cl, by_unit, index, 30, v)
    assert ev.state == "found" and ev.days_to_evidence == pytest.approx(2.0)
    assert ev.items[0]["why"] == "merges it" and ev.unchecked == 0


def test_reversed_after_done_is_contrary():
    """The last sign decides: a reversal after the work means contrary."""
    cl, by_unit, index = thread_cl(msg(T0 + DAY, "merged"), msg(T0 + 3 * DAY, "reverted it"))
    v = verdicts_for(
        cl,
        by_unit,
        index,
        {("D", f"{T0 + DAY}.0"): {"v": "done"}, ("D", f"{T0 + 3 * DAY}.0"): {"v": "reversed", "why": "backs it out"}},
    )
    ev = assess_one(cl, by_unit, index, 30, v)
    assert ev.state == "contrary"
    assert ev.items[-1]["kind"] == "contrary" and ev.items[-1]["why"] == "backs it out"


def test_done_after_reversed_is_found():
    """A later redo outweighs an earlier reversal."""
    cl, by_unit, index = thread_cl(msg(T0 + DAY, "reverted it"), msg(T0 + 3 * DAY, "merged again"))
    v = verdicts_for(
        cl, by_unit, index, {("D", f"{T0 + DAY}.0"): {"v": "reversed"}, ("D", f"{T0 + 3 * DAY}.0"): {"v": "done"}}
    )
    assert assess_one(cl, by_unit, index, 30, v).state == "found"


def test_unrelated_counts_nothing():
    """An unrelated verdict is checked (not unchecked) and adds no sign."""
    cl, by_unit, index = thread_cl(msg(T0 + DAY, "merged"))
    v = verdicts_for(cl, by_unit, index, {("D", f"{T0 + DAY}.0"): {"v": "unrelated"}})
    ev = assess_one(cl, by_unit, index, 30, v)
    assert (ev.state, ev.total, ev.unchecked, ev.items) == ("none", 0, 0, [])


# 6 -----------------------------------------------------------------------


def commitment(reaction):
    row = unit("D", msg(T0, "can you move the vault?", {reaction: ["P-bbbb"]}))
    by_unit, index = world(row, emoji=EMOJI)
    return cluster(cand("Move the vault", ctype="commitment"), ctype="commitment"), by_unit, index


def test_done_reaction_on_commitment_is_found_untimed():
    """A done reaction on the request itself is found, with no time to evidence."""
    cl, by_unit, index = commitment("white_check_mark")
    ev = assess_one(cl, by_unit, index, 30, {})
    assert ev.state == "found" and ev.days_to_evidence is None


def test_blocked_reaction_on_commitment_is_contrary():
    """A blocked reaction on the request itself means it won't happen."""
    cl, by_unit, index = commitment("x")
    assert assess_one(cl, by_unit, index, 30, {}).state == "contrary"


def test_done_reaction_on_a_decision_is_ignored():
    """On a decision a check mark means 'agreed', not 'done'."""
    row = unit("D", msg(T0, "we decided", {"white_check_mark": ["P-bbbb"]}))
    by_unit, index = world(row, emoji=EMOJI)
    assert assess_one(decision(), by_unit, index, 30, {}).state == "none"


def test_later_reversing_mention_is_contrary_without_a_model():
    """A later cluster candidate with stance 'reverses' is contrary on its own."""
    by_unit, index = world(own_unit())
    cl = decision()
    cl.candidates.append(cand("Back to slack", uid="X", ts=T0 + DAY, stance="reverses"))
    ev = assess_one(cl, by_unit, index, 30, {})
    assert ev.state == "contrary" and ev.items[0]["kind"] == "reversed"


# 7 -----------------------------------------------------------------------


def todo_of(n_clusters, per=2):
    """n clusters, each with `per` distinct candidates, and a by_unit to match."""
    todo = []
    for k in range(n_clusters):
        cl = cluster(cand(f"statement number {k}"))
        todo.append((cl, [Candidate("E", f"{T0 + k * 100 + j}.0", "mention", f"snippet {k} {j}") for j in range(per)]))
    return todo, {"E": unit("E", channel="ops")}


def test_batches_respect_batch_items(monkeypatch):
    """Whole clusters are packed into calls of at most BATCH_ITEMS candidates."""
    monkeypatch.setattr(evidence, "BATCH_ITEMS", 3)
    todo, by_unit = todo_of(4)
    model, verdicts = FakeModel(), {}
    stats = verify(todo, by_unit, model, verdicts)
    assert len(model.calls) == 4 and stats.calls == 4 and stats.asked == 8 and len(verdicts) == 8


def test_one_call_when_everything_fits():
    """With the default batch size four small clusters share one call."""
    todo, by_unit = todo_of(4)
    model = FakeModel()
    verify(todo, by_unit, model, {})
    assert len(model.calls) == 1


def test_cached_keys_are_not_asked_again():
    """A second run asks nothing and counts every candidate as cached."""
    todo, by_unit = todo_of(3)
    model, verdicts = FakeModel(), {}
    verify(todo, by_unit, model, verdicts)
    again = FakeModel()
    stats = verify(todo, by_unit, again, verdicts)
    assert again.calls == [] and stats.cached == 6 and stats.asked == 0


def test_unknown_labels_and_invalid_verdicts_are_failed():
    """Answers for unknown items or with a bad verdict are dropped and counted failed."""
    todo, by_unit = todo_of(1)

    class Sloppy(FakeModel):
        def complete_json(self, system, user, schema, max_tokens=0):
            return {
                "verdicts": [
                    {"item": "D1.1", "verdict": "done", "why": "ok"},
                    {"item": "D1.2", "verdict": "maybe", "why": ""},
                    {"item": "D9.9", "verdict": "done", "why": "ghost"},
                ]
            }

    verdicts = {}
    stats = verify(todo, by_unit, Sloppy(), verdicts)
    assert len(verdicts) == 1 and stats.asked == 1 and stats.failed == 1


def test_non_fatal_error_fails_only_its_batch(monkeypatch):
    """A recoverable error counts that batch's items as failed; other batches still land."""
    monkeypatch.setattr(evidence, "BATCH_ITEMS", 3)
    todo, by_unit = todo_of(2)

    class Flaky(FakeModel):
        def complete_json(self, system, user, schema, max_tokens=0):
            if "statement number 0" in user:
                raise ModelError("overloaded")
            return super().complete_json(system, user, schema, max_tokens)

    verdicts = {}
    stats = verify(todo, by_unit, Flaky(), verdicts)
    assert stats.failed == 2 and stats.asked == 2 and len(verdicts) == 2


def test_fatal_error_propagates():
    """A fatal model error stops the run."""
    todo, by_unit = todo_of(1)

    class Dead(FakeModel):
        def complete_json(self, *a, **k):
            raise ModelError("bad key", fatal=True)

    with pytest.raises(ModelError):
        verify(todo, by_unit, Dead(), {})


def test_unrelated_verdict_drops_why_and_why_is_trimmed():
    """Stored verdicts keep a why only for done/reversed."""
    todo, by_unit = todo_of(1, per=2)
    model = FakeModel(lambda label, line: ("unrelated", "noise") if label.endswith(".1") else ("done", "x " * 100))
    verdicts = {}
    verify(todo, by_unit, model, verdicts)
    vals = sorted(verdicts.values(), key=lambda v: v["v"])
    assert vals[0] == {"v": "done", "p": evidence.PROMPT_VERSION, "why": vals[0]["why"]} and len(vals[0]["why"]) <= 120
    assert vals[1] == {"v": "unrelated", "p": evidence.PROMPT_VERSION}


# 8 -----------------------------------------------------------------------


def test_verdict_key_changes_with_statement_and_snippet():
    """A changed statement or snippet is asked again."""
    a, b = cluster(cand("one thing")), cluster(cand("another thing"))
    c1, c2 = Candidate("E", "1.0", "mention", "text"), Candidate("E", "1.0", "mention", "other text")
    assert len({verdict_key(a, c1), verdict_key(b, c1), verdict_key(a, c2)}) == 3
    assert verdict_key(a, c1) == verdict_key(a, Candidate("E", "1.0", "linked", "text"))


# 9 -----------------------------------------------------------------------


def test_questions_get_empty_evidence():
    """Questions are never assessed."""
    by_unit, index = world(own_unit(msg(T0 + DAY, "shipped https://github.com/a/b/pull/1")))
    ev = assess_one(cluster(cand("Who owns it?", ctype="question"), ctype="question"), by_unit, index, 30, {})
    assert (ev.state, ev.items, ev.total, ev.unchecked) == ("none", [], 0, 0)


# follow-up: reactions, ranking, rare words ----------------------------------


def test_commitment_thread_reaction_is_shown_to_the_model():
    """A done reaction on a later thread message becomes a candidate whose snippet names it."""
    row = unit("D", msg(T0, "can you move the vault?"), msg(T0 + DAY, "on it", {"white_check_mark": 1}))
    by_unit, index = world(row, emoji=EMOJI)
    cl = cluster(cand("Move the vault", ctype="commitment"), ctype="commitment")
    (c,) = candidates(cl, by_unit, index, 30)
    assert c.kind == "reaction" and ":white_check_mark:\u00d71 (done)" in c.snippet


def test_decision_thread_reaction_is_not_a_candidate():
    """On a decision's thread a check mark means 'agreed'."""
    row = unit("D", msg(T0, "we decided"), msg(T0 + DAY, "on it", {"white_check_mark": 1}))
    by_unit, index = world(row, emoji=EMOJI)
    assert candidates(decision(), by_unit, index, 30) == []


def test_thread_keeps_the_merge_and_the_latest_dones():
    """Eleven 'Done.' replies don't crowd out the merge; the kept ones are the latest."""
    dones = [msg(T0 + i * 60, "Done.") for i in range(1, 12)]
    merge = msg(T0 + 1000, "Merged pull request #12 https://github.com/a/b/pull/12")
    by_unit, index = world(unit("D", msg(T0, "we decided it"), *dones, merge))
    got = candidates(decision(), by_unit, index, 30)
    assert len(got) == evidence.MAX_THREAD and got[0].kind == "linked"
    kept = {c.ts for c in got[1:]}
    assert kept == {d["ts"] for d in dones[-(evidence.MAX_THREAD - 1) :]}


def test_words_of_its_own_conversation_stay_rare():
    """A word said 30 times in the decision's own thread, once elsewhere, still finds that mention."""
    own = unit("D", msg(T0, "we decided it"), *[msg(T0 + i, f"vaultwarden rotation talk {i}") for i in range(1, 31)])
    by_unit, index = world(own, unit("E1", msg(T0 + 500, "vaultwarden rotation is live")))
    got = candidates(decision(STATEMENT, systems=()), by_unit, index, 30)
    assert [c.unit for c in got] == ["E1"]


@pytest.mark.parametrize("holders, rare", [(15, True), (25, False)])
def test_rare_floor_on_a_small_corpus(holders, rare):
    """On 300 messages, a word in 15 counts as rare (RARE_FLOOR=20) and in 25 does not."""
    rows = [unit("F", *[msg(i + 1, "zebra stripes" if i < holders else "plain text") for i in range(300)])]
    assert evidence._Index(rows, {}).rare("zebra") is rare


# follow-up: stored verdicts ----------------------------------------------------


def test_verify_stores_the_prompt_version():
    """Every stored verdict says which prompt version produced it."""
    todo, by_unit = todo_of(1)
    verdicts = {}
    verify(todo, by_unit, FakeModel(), verdicts)
    assert {v["p"] for v in verdicts.values()} == {evidence.PROMPT_VERSION}


@pytest.mark.parametrize(
    "stored", [{"v": "foo", "p": evidence.PROMPT_VERSION}, {"v": "done"}, {"v": "done", "p": "0"}, "done"]
)
def test_unreadable_or_foreign_verdicts_are_asked_again(stored):
    """Malformed, unversioned or old-version verdicts are not cached, and count as unchecked."""
    todo, by_unit = todo_of(1, per=1)
    (cl, (c,)) = todo[0]
    verdicts = {verdict_key(cl, c): stored}
    model = FakeModel()
    stats = verify(todo, by_unit, model, verdicts)
    assert stats.cached == 0 and stats.asked == 1 and len(model.calls) == 1
    assert verdicts[verdict_key(cl, c)]["v"] == "done"
    cl2, by2, index2 = thread_cl(msg(T0 + DAY, "merged"))
    (c2,) = candidates(cl2, by2, index2, 30)
    assert assess_one(cl2, by2, index2, 30, {verdict_key(cl2, c2): stored}).unchecked == 1


def test_same_statement_and_candidate_is_asked_once():
    """Two clusters with one statement share a single question."""
    cl_a, cl_b = cluster(cand("same words")), cluster(cand("same words"))
    c = Candidate("E", f"{T0}.0", "mention", "snippet")
    model = FakeModel()
    stats = verify([(cl_a, [c]), (cl_b, [c])], {"E": unit("E")}, model, {})
    assert stats.asked == 1 and stats.cached == 1
    assert len(re.findall(r"^\[D", model.calls[0], re.M)) == 1


def test_fatal_error_keeps_verdicts_already_finished(monkeypatch):
    """Batches answered before a fatal error stay in the verdicts dict."""
    monkeypatch.setattr(evidence, "BATCH_ITEMS", 3)
    monkeypatch.setattr(evidence, "WORKERS", 1)
    todo, by_unit = todo_of(2)
    verdicts = {}

    class DiesSecond(FakeModel):
        def complete_json(self, system, user, schema, max_tokens=0):
            if self.calls:  # let the first batch's answer be stored before failing
                for _ in range(200):
                    if verdicts:
                        break
                    time.sleep(0.01)
                raise ModelError("bad key", fatal=True)
            return super().complete_json(system, user, schema, max_tokens)

    with pytest.raises(ModelError):
        verify(todo, by_unit, DiesSecond(), verdicts)
    assert len(verdicts) == 2


# follow-up: check_evidence ------------------------------------------------------


def test_check_evidence_keeps_current_prompt_verdicts_and_drops_others(tmp_path):
    """Saved verdicts not about current candidates survive if their prompt is current; others go."""
    cache = tmp_path
    rows = [unit("D", msg(T0, "we decided it"), msg(T0 + DAY, "merged https://github.com/a/b/pull/1"))]
    (cache / "units.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    c = cand("Share team secrets through Vault")
    results.save_results(
        cache,
        candidates=[c],
        clusters=[Cluster(id="D1", type="decision", candidates=[c])],
        settings={"evidence_horizon": 30, "reopen_gap": 30, "until": "2027-01-01", "emoji": EMOJI},
    )
    pv = evidence.PROMPT_VERSION
    (cache / results.VERDICTS).write_text(
        json.dumps({"keep": {"v": "done", "p": pv}, "old": {"v": "done", "p": "0"}, "bare": {"v": "done"}})
    )
    stats = results.check_evidence(cache, FakeModel())
    saved = json.loads((cache / results.VERDICTS).read_text())
    assert stats.asked == 1
    assert "keep" in saved and "old" not in saved and "bare" not in saved
    assert len(saved) == 2 and all(v["p"] == pv for v in saved.values())
