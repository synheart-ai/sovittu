# Benchmark: how well does a model find decisions?

Sovittu can run with Claude or with a model on your own machine (`--model local:<name>`), so that nothing leaves it. This benchmark measures what you give up, if anything, by going local. It scores the extraction step: reading each conversation and reporting its decisions, commitments and open questions. Every later step builds on that one.

```bash
uv run python -m bench.run --model anthropic:claude-opus-5-5 --model local:qwen3:8b --runs 3
```

Claude needs `ANTHROPIC_API_KEY`. A local model needs a server such as [Ollama](https://ollama.com) running it (`ollama pull qwen3:8b`), at `SOVITTU_LOCAL_URL` if it isn't on the default port. Results are printed and written as JSON to `bench/results/` (not committed).

## Results

December 2026, 3 runs each, mean F1 (precision and recall in brackets). Local models ran on Ollama 0.40 with `OLLAMA_CONTEXT_LENGTH=32768`, at Ollama's default 4-bit quantization, on an NVIDIA H100.

| Model | F1 | Reopenings seen | Hard negatives reported | Time a run |
|---|---|---|---|---|
| Claude Opus 5.5 | 100% (100 / 100) | 5–6 of 6 | 0 of 11 | 32 s |
| Claude Haiku 5.5 | 97.5% (100 / 95) | 5 of 6 | 0 of 11 | 25 s |
| qwen3:32b | 98.1% (97 / 99) | 1 of 6 | 2 of 11 | 91 s |
| qwen3:8b | 94.9% (92 / 98) | 2 of 6 | 3 of 11 | 79 s |
| qwen3:14b | 92.7% (95 / 91) | 0 of 6 | 2 of 11 | 53 s |

What the local models get wrong:
- **Reopenings.** "Are we still sure about Postgres?" is found, but as a new decision, not as one questioning an earlier choice.
- **Small talk.** They report "Team lunch on Friday: we're going with tacos", "the coffee machine is haunted" and a hypothetical as decisions.

Commitments and their due dates are right for every model.

Two changes to how Sovittu talks to a model made local models usable. Both are in `src/sovittu/pipeline/extract.py`:

| | qwen3:8b F1 | qwen3:14b F1 | qwen3:32b F1 |
|---|---|---|---|
| Before: messages cited by Slack ts, 25 conversations a call | 69.5% | 75.0% | 91.6% |
| Messages cited as `m1`, `m2`, … | 85.9% | 89.7% | |
| And 5 conversations a call for local models | 94.9% | 92.7% | 98.1% |

- **Short message IDs.** Small models often cited the wrong message when copying a ts like `1772452800.000123`: a right finding, attached to "Thank you!" instead of the announcement.
- **Fewer conversations a call.** In a call of 25, qwen3:8b found two thirds of what was in the first half and half of what was in the second.

Claude was unchanged by both, or better.

The 8b and 14b "before" rows ran on an Apple M2 Max; every other row ran on the H100. On the M2 Max, a qwen3:8b run took about 5 minutes and qwen3:14b about 8, before the smaller batches. Smaller batches take more calls: expect about 1.6x longer.

At 38 conversations the benchmark is near its ceiling for Claude, so it can't tell Claude models apart. It can tell local models apart, which is what it's for.

## The workspace

[`scenario.py`](scenario.py) is Larkspur, a made-up company that makes scheduling software. Every person, customer and competitor in it is invented. It has 38 conversations (84 messages) across five channels, from January to November 2026, each written by hand and labelled message by message:

| | Items | What they test |
|---|---|---|
| Decisions | 19 | New choices, restatements, and reopenings: a decision questioned, revised, reversed, then settled with a "final call" |
| Commitments | 11 | Work someone takes on, 9 with a date ("by Friday", "before the February 1 launch") and some on a condition |
| Open questions | 5 | Direction left unanswered: what to support, build or buy, and who owns what |
| Hard negatives | 11 | Must not be reported: a proposal nobody agreed to, opinions, an answered how-to question, a hypothetical, another company's decision, "we decided" as a joke, small talk |
| Gray zone | 8 | Fine to report or to skip: "I'll write it up as an ADR", "I'll keep an eye on the error rate" |

A few items accept two types, because a careful reader could pick either ("we'll ship dark mode in Q3" is a decision or a commitment; "are we still sure about Postgres?" reopens a decision or asks an open question).

The workspace goes through Sovittu's own `prepare` step, pseudonyms included, so the model sees exactly what it would see in a real audit.

## The score

A reported item matches a labelled one when they cite a shared source message. Each label takes one match, preferring a report whose type the key accepts.

- **Precision** is the share of reports that are right. A report counts against precision when it lands on a hard negative, on a message with no label, or on a labelled item with the wrong type (a commitment reported as a decision).
- **Recall** is the share of labelled items found with an accepted type.
- A second report for an item that is already matched is a duplicate. It counts neither way, since grouping merges duplicates later. Reports on gray-zone items count neither way either.

The output also shows recall by type, what each type was reported as (so you can see decisions and commitments being confused), stance on the six reopenings, due dates on the nine dated commitments, and every miss and false positive of the last run.

Models aren't deterministic: use `--runs 3` or more and read the range, not just the mean. 38 conversations is small. A difference of a point or two between two models is noise; ten points is not.

## Adding to it

Add conversations to `CONVERSATIONS` in `scenario.py` with their labels. Use only invented people and companies, never anything from a real workspace. `tests/test_bench.py` checks that every label stays inside one conversation, that names are pseudonymized, and that a perfect answer scores 100%.
