# Benchmark: how well does a model find decisions?

Sovittu can run with Claude or with a model on your own machine (`--model local:<name>`), so that nothing leaves it. This benchmark measures what you give up, if anything, by going local. It scores two steps: extraction, which reads each conversation and reports its decisions, commitments and open questions, and grouping, which joins each revisit to the decision it is about and decides what the report shows as a reopening.

```bash
uv run python -m bench.run --model anthropic:claude-opus-5-5 --model local:qwen3:8b --runs 3
```

Claude needs `ANTHROPIC_API_KEY`. A local model needs a server such as [Ollama](https://ollama.com) running it (`ollama pull qwen3:8b`), at `SOVITTU_LOCAL_URL` if it isn't on the default port. Results are printed and written as JSON to `bench/results/` (not committed).

## Results

Claude through the API, 6 runs each; local models on Ollama with `OLLAMA_CONTEXT_LENGTH=32768`, at its default 4-bit quantization, on an NVIDIA H100, 9 runs each. A laptop is several times slower. F1, hard negatives and failed calls come from every run; reopenings and time from the runs since grouping last changed, 3 for Claude and 6 for each local model.

| Model | F1 (precision / recall) | Reopenings shown, of 12 | False reopenings | Hard negatives reported, of 11 | Runs with a failed call | Time a run |
|---|---|---|---|---|---|---|
| Claude Opus 5.5 | 98.8% (100 / 98) | 10.0 | 0.7 | 0 | 0 of 6 | 40 s |
| Claude Haiku 5.5 | 97.4% (100 / 95) | 9.3 | 0.3 | 0 | 0 of 6 | 27 s |
| qwen3:32b | 95.1% (95 / 95) | 8.7 | 1.2 | 2.1 | 0 of 9 | 168 s |
| qwen3:14b | 94.1% (96 / 92) | 8.3 | 1.7 | 1.3 | 1 of 9 | 129 s |
| qwen3:8b | 89.4% (91 / 88) | 7.2 | 1.2 | 3.2 | 5 of 9 | 149 s |

Every model gets commitments and their due dates right. Where they fall short:

- **Reopenings, a little, for every model.** Grouping asks the model which earlier decision a later one changes, questions or restates, so a doubt reported as a question ("are we still sure about Postgres?") still reopens its decision. What's left: a revisit that extraction folds into its reply, or worded too differently to be offered. False reopenings are mostly a commitment said again months later, and the reply to a doubt ("keep weekly until the pipeline work is done, then decide").
- **Failed calls, for smaller local models.** Now and then a local model writes past its output limit, and the conversations in that call fail. `audit` says so, and running it again retries only those. Most of qwen3:8b's lower recall is these.
- **Small talk, for local models.** They sometimes report "Team lunch on Friday: we're going with tacos" or a hypothetical as a decision.

Runs vary, qwen3:14b by as much as 12 points of F1: read the ranges in the JSON, not only the means.

### Why local models get a different prompt

Two settings in `src/sovittu/pipeline/extract.py` exist for smaller models. Each was measured on the first 38 conversations of the scenario, without and then with it:

| Setting | qwen3:8b | qwen3:14b |
|---|---|---|
| Messages cited by their Slack ts, 25 conversations a call | 69.5% | 75.0% |
| Messages cited as `m1`, `m2`, …, 25 conversations a call | 85.9% | 89.7% |
| `m1`, `m2`, …, and 5 conversations a call (what Sovittu does) | 94.9% | 92.7% |

- **Short message IDs**, for every model. A small model copying back a ts like `1772452800.000123` often cites the wrong message: a right finding, attached to "Thank you!" instead of the announcement. The scorer's lenient match, which forgives the citation, shows the gap.
- **Five conversations a call**, for local models only. In a call of 25, qwen3:8b finds much less in the second half than in the first. More, smaller calls take about 1.6 times as long.

Claude scores the same or better with short IDs, and keeps 25 conversations a call.

## The workspace

[`scenario.py`](scenario.py) is Larkspur, a made-up company that makes scheduling software. Every person, customer and competitor in it is invented. It has 47 conversations (102 messages) across five channels, from January to November 2026, each written by hand and labelled message by message:

| | Items | What they test |
|---|---|---|
| Decisions | 27 | New choices, restatements, and 12 revisits of earlier decisions: questioned ("are we still sure about Postgres?"), revised, reversed, in the same channel or another, then settled with a "final call" |
| Commitments | 11 | Work someone takes on, 9 with a date ("by Friday", "before the February 1 launch") and some on a condition |
| Open questions | 5 | Direction left unanswered: what to support, build or buy, and who owns what |
| Hard negatives | 11 | Must not be reported: a proposal nobody agreed to, opinions, an answered how-to question, a hypothetical, another company's decision, "we decided" as a joke, small talk |
| Near-misses | 3 | Must not be shown as reopenings: a reminder of a rule, a "final call" that settles a doubt, a new decision about the same system (Postgres backups, after choosing Postgres) |
| Gray zone | 16 | Fine to report or to skip: "I'll write it up as an ADR", "I'll keep an eye on the error rate" |

A few items accept two types, because a careful reader could pick either ("we'll ship dark mode in Q3" is a decision or a commitment; "are we still sure about Postgres?" reopens a decision or asks an open question).

The workspace goes through Sovittu's own `prepare` step, pseudonyms included, so the model sees exactly what it would see in a real audit.

## The score

A reported item matches a labelled one when they cite a shared source message. Each label takes one match, preferring a report whose type the key accepts.

- **Precision** is the share of reports that are right. A report counts against precision when it lands on a hard negative, on a message with no label, or on a labelled item with the wrong type (a commitment reported as a decision).
- **Recall** is the share of labelled items found with an accepted type.
- A second report for an item that is already matched is a duplicate. It counts neither way, since grouping merges duplicates later. Reports on gray-zone items count neither way either.

**Reopenings** are scored as the report shows them. Grouping runs with the same model, as in an audit, and a revisit counts when its decision group lists it as a reopening of the right decision. A reopening shown on anything else is a false reopening. The stance extraction gives a revisit isn't enough on its own: a revisit reported as a question never joins a decision, and one labelled "new" still reopens a decision it is grouped with. One revisit is optional, because a careful reader could call it a separate decision.

The output also shows recall by type, what each type was reported as (so you can see decisions and commitments being confused), stance, due dates on the nine dated commitments, and every miss, false positive and false reopening of the last run.

Models aren't deterministic: use `--runs 3` or more and read the range, not just the mean. 47 conversations is small. A difference of a point or two between two models is noise; ten points is not.

## Adding to it

Add conversations to `CONVERSATIONS` in `scenario.py` with their labels. Use only invented people and companies, never anything from a real workspace. A revisit names the conversation it revisits with `reopens=`. `tests/test_bench.py` checks that every label stays inside one conversation, that names are pseudonymized, that every revisit names an earlier decision, and that a perfect answer scores 100% with every reopening shown.

## The sample

`sovittu sample` ships Larkspur too, with the follow-ups a real workspace has: messages saying work shipped, and done reactions. They live in [`sample.py`](sample.py), not in the benchmark, so they never change its score. `uv run python -m bench.sample` writes the sample's export and runs a real audit of it with Claude Opus (about half a dollar). Run it after changing `scenario.py` or the follow-ups: `tests/test_sample.py` fails until you do.
