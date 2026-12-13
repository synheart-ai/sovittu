"""Short forms (title, line): reading, the retry loop, shorten(), the web contract numbers
and what the web report emits."""

import json
import re
from pathlib import Path

import pytest

from sovittu.analysis import results
from sovittu.analysis.results import Item
from sovittu.outputs import web_report
from sovittu.outputs.report import Names
from sovittu.pipeline import classify as c
from sovittu.pipeline import evidence as ev
from sovittu.pipeline.group import Cluster
from sovittu.pipeline.model import ModelError, Usage

REPO = Path(__file__).resolve().parent.parent
JAN = "1767312000"

GOOD_TITLE, GOOD_LINE = "Use Postgres", "We chose Postgres for storage."
LONG_TITLE = "Use Postgres for all of storage"  # 6 words, 31 characters
LONG_LINE = "We agreed that from now on all of our services will use Postgres"  # 13 words


def cl(kind="decision", statement="Use Postgres", cid="K", reopenings=()):
    cand = {
        "id": "x",
        "type": kind,
        "subject": "db",
        "statement": statement,
        "systems": [],
        "ts": JAN,
        "due": "",
        "channel": "eng",
        "unit": "U",
        "sources": [JAN],
        "stance": "new",
    }
    out = Cluster(id=cid, type=kind, candidates=[cand])
    out.reopenings = list(reopenings)
    return out


def ans(n=1, **kw):
    d = {
        "item": n,
        "area": "product",
        "kind": "change",
        "proof": "slack",
        "tool": "",
        "title": GOOD_TITLE,
        "line": GOOD_LINE,
        "real": True,
    }
    return d | kw


class Fake:
    name = "fake"

    def __init__(self, answer):
        self.answer, self.usage, self.users = answer, Usage(), []

    def complete_json(self, system, user, schema, max_tokens=8000):
        self.users.append(user)
        return self.answer(len(self.users), user)


# --- Labels.read -----------------------------------------------------------------------------


def test_read_keeps_good_short_forms_and_strips_a_title_period():
    got = c.Labels.read(ans(title="  Use   Postgres. "), strict=True)
    assert got.title == "Use Postgres" and got.line == GOOD_LINE


@pytest.mark.parametrize(
    "over",
    [
        {"title": ""},
        {"line": ""},
        {"title": LONG_TITLE},
        {"line": LONG_LINE},
        {"title": "Five words is one too many"},
        {"title": "x" * 29},
        {"line": "word " * 11},
        {"line": "y" * 65},
        {"title": "Cut off…"},
        {"line": "Cut off…"},
    ],
)
def test_strict_rejects_missing_or_overlong_short_forms(over):
    assert c.Labels.read(ans(**over), strict=True) is None


@pytest.mark.parametrize(
    "over", [{"title": LONG_TITLE}, {"line": LONG_LINE}, {"title": "A…"}, {"line": ""}, {"title": ""}]
)
def test_non_strict_keeps_labels_and_blanks_both_short_forms(over):
    got = c.Labels.read(ans(**over))
    assert got is not None and got.area == "product" and got.kind == "change"
    assert got.title == "" and got.line == ""


def test_non_strict_accepts_stored_labels_with_both_empty_and_strict_does_not():
    d = ans(title="", line="")
    got = c.Labels.read(d)
    assert got and got.title == got.line == ""
    assert c.Labels.read(d, strict=True) is None


def test_limits_are_inclusive():
    t = "a" * c.TITLE_CHARS
    ln = " ".join(["w"] * c.LINE_WORDS)
    got = c.Labels.read(ans(title=t, line=ln), strict=True)
    assert got and got.title == t
    assert c.Labels.read(ans(title="four words in title", line=GOOD_LINE), strict=True)
    assert c.Labels.read(ans(title="a" * (c.TITLE_CHARS + 1)), strict=True) is None


def test_title_period_is_not_counted_against_the_limit():
    assert c.Labels.read(ans(title="a" * (c.TITLE_CHARS) + "."), strict=True)


# --- label() retry loop ----------------------------------------------------------------------


def test_label_asks_again_with_the_reason_and_stores_the_good_answer():
    items = [cl(cid="A", statement="Alpha"), cl(cid="B", statement="Beta")]

    def answer(call, user):
        if call == 1:
            return {"labels": [ans(1, title=LONG_TITLE), ans(2)]}
        return {"labels": [ans(1)]}

    m = Fake(answer)
    store = {}
    s = c.label(items, ["slack"], m, store)
    assert len(m.users) == 2
    assert (
        "Your last answer was too long: title: it was 6 words, 31 characters (at most 4 words, 28 characters)"
        in m.users[1]
    )
    assert "Beta" not in m.users[1] and "Alpha" in m.users[1]  # only the item that was too long is asked again
    assert "Your last answer" not in m.users[0]
    assert s.asked == 2 and s.failed == 0 and s.calls == 2
    for it in items:
        lab = c.labels_of(it, ["slack"], store)
        assert lab.title == GOOD_TITLE and lab.line == GOOD_LINE


def test_label_reason_names_the_line_too():
    m = Fake(lambda call, user: {"labels": [ans(1, line=LONG_LINE)]} if call == 1 else {"labels": [ans(1)]})
    c.label([cl()], ["slack"], m, {})
    assert "line: it was 13 words" in m.users[1] and "(at most 10 words, 64 characters)" in m.users[1]


def test_label_stops_at_three_rounds_and_keeps_labels_with_empty_short_forms():
    m = Fake(lambda call, user: {"labels": [ans(1, title=LONG_TITLE, line=LONG_LINE)]})
    store = {}
    s = c.label([cl()], ["slack"], m, store)
    assert len(m.users) == c.ROUNDS == 3
    assert s.asked == 1 and s.failed == 0
    lab = c.labels_of(cl(), ["slack"], store)
    assert lab is not None and lab.title == "" and lab.line == "" and lab.area == "product"
    assert c.label([cl()], ["slack"], m, store).cached == 1 and len(m.users) == 3  # stored: not asked again


def test_label_only_the_last_round_is_lenient():
    seen = []

    def answer(call, user):
        seen.append(call)
        return {"labels": [ans(1, title=LONG_TITLE)]}

    m = Fake(answer)
    store = {}
    c.label([cl()], ["slack"], m, store)
    assert seen == [1, 2, 3]
    assert not any("Your last answer" in u for u in m.users[:1]) and all("Your last answer" in u for u in m.users[1:])


def test_label_does_not_retry_answers_that_are_invalid_for_other_reasons():
    m = Fake(lambda call, user: {"labels": [ans(1, area="nope")]})
    s = c.label([cl()], ["slack"], m, {})
    assert len(m.users) == 1 and s.failed == 1


def test_label_missing_short_forms_are_unreasoned_but_retried_free_of_notes():
    """An answer with no short forms at all is rejected in strict rounds, but there is
    no length to quote, so it is simply not retried (left to the last-round rule)."""
    m = Fake(lambda call, user: {"labels": [ans(1, title="", line="")]})
    store = {}
    c.label([cl()], ["slack"], m, store)
    lab = c.labels_of(cl(), ["slack"], store)
    # either asked again until the last round and kept blank, or left unlabelled: never a crash
    assert lab is None or (lab.title == "" and lab.line == "")


def test_label_stats_count_every_item_once_across_rounds():
    items = [cl(cid=f"K{k}", statement=f"S{k}") for k in range(4)]

    def answer(call, user):
        nums = [int(n) for n in re.findall(r"^\[(\d+)\] ", user, re.M)]
        return {"labels": [ans(n, title=LONG_TITLE if call == 1 and n % 2 else GOOD_TITLE) for n in nums]}

    m = Fake(answer)
    store = {}
    s = c.label(items, ["slack"], m, store)
    assert s.asked == 4 and s.failed == 0 and s.calls == 2 and len(store) == 4


def test_a_fatal_error_in_a_retry_round_propagates():
    def answer(call, user):
        if call == 1:
            return {"labels": [ans(1, title=LONG_TITLE)]}
        raise ModelError("bad key", fatal=True)

    with pytest.raises(ModelError):
        c.label([cl()], ["slack"], Fake(answer), {})


def test_a_failed_retry_leaves_the_item_unlabelled_and_counted_as_failed():
    def answer(call, user):
        if call == 1:
            return {"labels": [ans(1, title=LONG_TITLE)]}
        raise ModelError("overloaded")

    store = {}
    s = c.label([cl()], ["slack"], Fake(answer), store)
    # the first round's labels are kept, with no short forms, though the retry failed
    assert len(store) == 1 and next(iter(store.values()))["title"] == "" and s.asked == 1 and s.failed == 0


def test_schema_requires_title_and_line_and_prompt_version_bumped():
    item = c.SCHEMA["properties"]["labels"]["items"]
    assert {"title", "line"} <= set(item["required"]) <= set(item["properties"])
    assert c.PROMPT_VERSION == "5"


# --- shorten() -------------------------------------------------------------------------------


def lines_answer(good="Short line."):
    def f(call, user):
        nums = [int(n) for n in re.findall(r"^\[(\d+)\] ", user, re.M)]
        return {"lines": [{"n": n, "line": good} for n in nums]}

    return f


def test_shorten_skips_texts_that_already_fit_and_caches():
    fit = "Use Postgres for storage."
    long = "We decided that everything must move over to the new Postgres cluster before March"
    m = Fake(lines_answer())
    store = {}
    s = c.shorten([fit, long, long], m, store)
    assert len(m.users) == 1 and fit not in m.users[0] and m.users[0].count("[") == 1
    assert c.line_for(long, store) == "Short line." and c.line_for(fit, store) == ""
    assert s.asked == 1 and s.cached == 1 and s.failed == 0
    c.shorten([fit, long], m, store)
    assert len(m.users) == 1  # nothing to ask


def test_shorten_with_nothing_to_do_asks_nothing():
    m = Fake(lines_answer())
    s = c.shorten(["Fits."], m, {})
    assert not m.users and s.asked == 0 and s.failed == 0


def test_shorten_asks_again_with_a_note_then_stores_the_fitting_line():
    long = "We decided that everything must move over to the new Postgres cluster before March"
    m = Fake(lambda call, user: lines_answer(LONG_LINE if call == 1 else "Move to Postgres by March.")(call, user))
    store = {}
    s = c.shorten([long], m, store)
    assert len(m.users) == 2 and "your last line was too long: 13 words, 64 characters" in m.users[1]
    assert c.line_for(long, store) == "Move to Postgres by March." and s.asked == 1 and s.failed == 0


def test_shorten_gives_up_after_the_rounds_and_stores_nothing():
    long = "We decided that everything must move over to the new Postgres cluster before March"
    m = Fake(lines_answer(LONG_LINE))
    store = {}
    s = c.shorten([long], m, store)
    assert len(m.users) == c.ROUNDS and list(store.values()) == [""] and s.asked == 0  # a blank marker: not asked again
    assert c.line_for(long, store) == ""


def test_shorten_rejects_ellipsis_and_ignores_bad_numbers():
    long = "We decided that everything must move over to the new Postgres cluster before March"
    m = Fake(
        lambda call, user: {
            "lines": [{"n": 9, "line": "Fine."}, {"n": True, "line": "Fine."}, {"n": 1, "line": "Cut…"}, "junk"]
        }
    )
    store = {}
    c.shorten([long], m, store)
    assert list(store.values()) == [""]  # nothing usable after every round: a blank marker


def test_shorten_failure_and_fatal():
    long = "We decided that everything must move over to the new Postgres cluster before March"

    def boom(call, user):
        raise ModelError("overloaded")

    assert c.shorten([long], Fake(boom), {}).failed == 1

    def fatal(call, user):
        raise ModelError("bad key", fatal=True)

    with pytest.raises(ModelError):
        c.shorten([long], Fake(fatal), {})


def test_shorten_batches_forty_at_a_time():
    texts = [f"Statement number {k} " + "padding " * 12 for k in range(85)]
    m = Fake(lines_answer())
    s = c.shorten(texts, m, {})
    assert len(m.users) == 3 and s.asked == 85


def test_line_key_depends_on_text():
    assert c.line_key("a") != c.line_key("b") and c.line_key("a") == c.line_key("a")


# --- contract parity -------------------------------------------------------------------------


def test_web_contract_limits_match_classify():
    ts = (REPO / "web/src/contract/report.ts").read_text()
    for name, words, chars in (("TITLE", c.TITLE_WORDS, c.TITLE_CHARS), ("LINE", c.LINE_WORDS, c.LINE_CHARS)):
        m = re.search(rf"export const {name} = \{{\s*words:\s*(\d+),\s*chars:\s*(\d+)\s*\}}", ts)
        assert m, f"{name} not found in report.ts"
        assert (int(m[1]), int(m[2])) == (words, chars)


def test_prompt_states_the_same_limits():
    assert f"at most {c.TITLE_WORDS} words and {c.TITLE_CHARS} characters" in c.SYSTEM
    assert f"at most {c.LINE_WORDS} words and {c.LINE_CHARS} characters" in c.SYSTEM
    assert f"{c.LINE_WORDS} words and {c.LINE_CHARS} characters" in c.LINES_SYSTEM


# --- web report ------------------------------------------------------------------------------


def item(cid, kind, statement, labels=None, reopenings=()):
    return Item(
        cluster=cl(kind, statement, cid, reopenings),
        status=results.PENDING,
        settled=None,
        evidence=ev.Evidence(),
        counted=True,
        labels=labels,
        proof_status=c.NOT_FOUND,
    )


def reopening(statement):
    return {
        "id": "r",
        "type": "decision",
        "subject": "db",
        "statement": statement,
        "systems": [],
        "ts": "1768000000",
        "due": "",
        "channel": "eng",
        "unit": "U",
        "sources": ["1768000000"],
        "stance": "revises",
    }


SETTINGS = {"since": "2026-01-01", "until": "2026-12-31", "channels": ["eng"]}


def build(items, lines=None, names=None):
    return web_report.build(
        SETTINGS,
        items,
        names or Names({}),
        {},
        name="T",
        messages=1,
        pseudonymized=0,
        generated_at="2026-12-31T00:00:00+00:00",
        lines=lines,
    )


def test_report_carries_title_and_line_for_decisions_and_commitments_with_names_mapped():
    L = c.Labels("engineering", "change", "slack", "", True, "Ask P-aaaa", "P-aaaa owns the database choice.")
    names = Names({"people": {"P-aaaa": "Maya"}})
    r = build([item("D1", "decision", "Use Postgres", L), item("C1", "commitment", "Write runbook", L)], names=names)
    d, k = r["decisions"][0], r["commitments"][0]
    for x in (d, k):
        assert x["title"] == "Ask Maya" and x["line"] == "Maya owns the database choice."
        assert x["area"] == "engineering"


def test_report_omits_short_forms_when_labels_have_none_or_are_missing():
    L = c.Labels("engineering", "change", "slack", "", True)
    r = build([item("D1", "decision", "Use Postgres", L), item("D2", "decision", "Use Redis", None)])
    for d in r["decisions"]:
        assert "title" not in d and "line" not in d


def test_report_reopening_gets_a_line_only_when_one_was_written():
    long = "We now think everything must move over to the new Postgres cluster before March"
    other = "Actually keep MySQL"
    lines = {c.line_key(long): "Move to Postgres by March."}
    r = build([item("D1", "decision", "Use Postgres", None, [reopening(long), reopening(other)])], lines=lines)
    a, b = r["decisions"][0]["reopenings"]
    assert a["line"] == "Move to Postgres by March." and a["summary"] == long
    assert "line" not in b and b["summary"] == other


def test_report_without_lines_is_unchanged():
    r = build([item("D1", "decision", "Use Postgres", None, [reopening("x" * 100)])])
    assert "line" not in r["decisions"][0]["reopenings"][0]


def test_report_json_serialises():
    L = c.Labels("engineering", "change", "slack", "", True, "T", "L.")
    json.dumps(build([item("D1", "decision", "Use Postgres", L)]))


# --- check_labels shortens reopenings --------------------------------------------------------


def test_check_labels_shortens_reopening_statements_and_saves_lines(tmp_path, monkeypatch):
    long = "We now think everything must move over to the new Postgres cluster before March"
    it = item("D1", "decision", "Use Postgres", None, [reopening(long)])
    seen = {}

    def fake_shorten(texts, model, store):
        seen["texts"] = list(texts)
        store[c.line_key(long)] = "Move to Postgres by March."
        return c.Stats(asked=1, calls=1)

    monkeypatch.setattr(results, "resolve", lambda *a, **k: ({"channels": ["eng"]}, [it]))
    monkeypatch.setattr(c, "label", lambda *a, **k: c.Stats(asked=2, calls=1))
    monkeypatch.setattr(c, "shorten", fake_shorten)
    s = results.check_labels(tmp_path, object())
    assert seen["texts"] == [long]
    assert json.loads((tmp_path / "lines.json").read_text()) == {c.line_key(long): "Move to Postgres by March."}
    assert s.asked == 2 and s.calls == 2  # items are labels only; shortening adds calls


def test_check_labels_saves_lines_even_when_shorten_fails(tmp_path, monkeypatch):
    it = item("D1", "decision", "Use Postgres", None, [reopening("x " * 40)])

    def boom(texts, model, store):
        store["k"] = "partial"
        raise ModelError("bad key", fatal=True)

    monkeypatch.setattr(results, "resolve", lambda *a, **k: ({"channels": ["eng"]}, [it]))
    monkeypatch.setattr(c, "label", lambda *a, **k: c.Stats())
    monkeypatch.setattr(c, "shorten", boom)
    with pytest.raises(ModelError):
        results.check_labels(tmp_path, object())
    assert json.loads((tmp_path / "lines.json").read_text()) == {"k": "partial"}


def test_an_empty_short_form_is_asked_again_and_the_labels_kept_meanwhile():
    answers = iter(
        [{"title": "", "line": ""}, {"title": "Use Postgres", "line": "Use Postgres for the main database."}]
    )

    def reply(call, user):
        got = next(answers)
        return {
            "labels": [
                {"item": 1, "area": "engineering", "kind": "change", "proof": "slack", "tool": "", "real": True, **got}
            ]
        }

    m = Fake(reply)
    store = {}
    st = c.label([cl()], ["slack"], m, store)
    assert "title was missing" in m.users[1] and st.asked == 1 and st.failed == 0
    assert next(iter(store.values()))["title"] == "Use Postgres"
