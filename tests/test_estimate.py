"""The dry run's estimate: extraction and sorting are counted by the run's own planning
code, so the calls it predicts are the calls the run makes."""

import json

import pytest
from test_extract_triage import discussion, record, slack, unit

from sovittu.cli.text import Stages
from sovittu.pipeline import estimate as est
from sovittu.pipeline import extract as ex
from sovittu.pipeline import model as model_mod


class Counting:
    """Answers nothing, keeps what each call carried."""

    def __init__(self, name):
        self.name = name
        self.usage = model_mod.Usage()
        self.sizes = []

    def complete_json(self, system, user, schema, max_tokens=8000):
        self.usage.calls += 1
        self.sizes.append(len(system) + len(json.dumps(schema)) + len(user))
        return {"keep": [1]} if "keep" in schema["properties"] else {"candidates": []}


def write(tmp_path, rows):
    path = tmp_path / "units.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (tmp_path / "cache").mkdir(exist_ok=True)
    return path, tmp_path / "cache"


def workspace(n=140):
    rows = []
    for k in range(n):
        rows.append(slack(f"S{k}:1", "let's go with Postgres " + "and some more words " * (k % 40)))
        rows.append(record(f"R{k}:{k}", title="Add a cache " * (k % 7 + 1)))
        if k % 5 == 0:
            rows.append(discussion(f"D{k}:{k + 200}"))
    rows.append(unit("B1:1", "eng", "Reminder: standup", who="bot:x"))  # a Slack notice: not sent
    rows[-1]["messages"][0]["who"] = "bot:reminder"
    return rows


@pytest.mark.parametrize("triage", [False, True])
def test_planned_calls_and_sizes_are_what_extract_sends(tmp_path, triage):
    path, cache = write(tmp_path, workspace())
    main_m, tri_m = Counting("fake:main"), Counting("fake:small")
    p = ex.plan(path, cache, main_m.name, tri_m.name if triage else None, {})
    # Sorting keeps only the first conversation of each call here, so what's planned for
    # the full read is the unsorted records' share: check the sorting first, exactly.
    result = ex.extract(path, cache, main_m, quiet=True, emoji_table={}, triage_model=tri_m if triage else None)
    assert p.bots == result.bots == 1
    if triage:
        assert p.triage_calls == result.triage_calls == len(tri_m.sizes)
        assert p.triage_chars == sum(tri_m.sizes)
    else:
        assert p.triage_calls == 0
    # The full read: every conversation not sorted away is sent, in the planned batches.
    sent = list(main_m.sizes)
    assert result.calls == len(sent)
    if not triage:
        assert p.calls == len(sent) and p.chars == sum(sent)
        assert p.units == result.sent


def test_planned_full_read_with_sorting_cached(tmp_path):
    """Once the sorter has answered, the plan is exact for the full read too."""
    path, cache = write(tmp_path, workspace())
    main_m, tri_m = Counting("fake:main"), Counting("fake:small")
    ex.extract(path, cache, main_m, quiet=True, emoji_table={}, triage_model=tri_m)
    (cache / "extract").rename(tmp_path / "gone")  # extraction answers lost, sorting answers kept
    (cache / "extract").mkdir()
    again = Counting("fake:main")
    p = ex.plan(path, cache, again.name, tri_m.name, {})
    assert p.unsorted == 0 and p.triage_calls == 0
    ex.extract(path, cache, again, quiet=True, emoji_table={}, triage_model=tri_m)
    assert p.calls == len(again.sizes) and p.chars == sum(again.sizes)


def test_answered_units_cost_nothing(tmp_path):
    path, cache = write(tmp_path, workspace(30))
    m = Counting("fake:main")
    ex.extract(path, cache, m, quiet=True, emoji_table={})
    p = ex.plan(path, cache, m.name, None, {})
    assert p.calls == 0 and p.chars == 0 and p.cached > 0


def test_estimate_range_and_cache_pricing(tmp_path):
    path, cache = write(tmp_path, workspace(60))
    parts, plan = est.build(
        path,
        cache,
        units=500,
        model_spec="anthropic:claude-sonnet-5-5",
        extract_spec=None,
        triage_spec="anthropic:claude-haiku-5-5",
        emoji_table={},
    )
    lo, hi = est.estimate_range(parts)
    assert lo.calls == hi.calls > plan.calls
    assert lo.input_tokens < hi.input_tokens and lo.usd < hi.usd
    many = est.Part("extraction", None, 40, 40 * 30_000, 4_600)
    assert est.usage_of(many, 2.2).cache_read_tokens > 0  # instructions are read from the cache after the first calls


def test_later_steps_scale_from_the_last_run(tmp_path):
    _, cache = write(tmp_path, workspace(10))
    rate = lambda: est._later(cache, 10_000, 1.0, "anthropic:claude-sonnet-5-5")  # noqa: E731
    default_calls = sum(p.calls for p in rate())
    run = {
        "units": 5000,
        "steps": [
            {"step": "labelling", "calls": 50, "input_tokens": 1000, "output_tokens": 10, "cache_read_tokens": 100},
            {
                "step": "checking evidence",
                "calls": 150,
                "input_tokens": 3000,
                "output_tokens": 30,
                "cache_read_tokens": 0,
            },
        ],
    }
    (cache / "run.json").write_text(json.dumps(run))
    (part,) = rate()
    assert part.calls == 400 and part.tokens == 8000 and part.cache_read == 200  # twice the units
    run["steps"][0]["calls"] = run["steps"][1]["calls"] = 1  # a mostly-cached run says little
    (cache / "run.json").write_text(json.dumps(run))
    assert sum(p.calls for p in rate()) == default_calls


def test_stages_keep_each_steps_usage():
    m = Counting("fake:main")
    clock = Stages([m, m, None])
    m.usage.calls, m.usage.input_tokens = 2, 100
    clock.lap("a")
    m.usage.calls, m.usage.input_tokens = 5, 150
    clock.lap("b")
    assert [u["calls"] for u in clock.usage] == [2, 3] and [u["input_tokens"] for u in clock.usage] == [100, 50]
