# Benchmark: how well does a model find decisions?

Sovittu can run with Claude or with a model on your own machine (`--model local:<name>`), so that nothing leaves it. This benchmark measures what you give up, if anything, by going local. It scores the extraction step: reading each conversation and reporting its decisions, commitments and open questions. Every later step builds on that one.

```bash
uv run python -m bench.run --model anthropic:claude-opus-5-5 --model local:qwen3:8b --runs 3
```

Claude needs `ANTHROPIC_API_KEY`. A local model needs a server such as [Ollama](https://ollama.com) running it (`ollama pull qwen3:8b`), at `SOVITTU_LOCAL_URL` if it isn't on the default port. Results are printed and written as JSON to `bench/results/` (not committed).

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
