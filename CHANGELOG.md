# Changelog

All notable changes to this project are documented here, in [Keep a Changelog](https://keepachangelog.com/) style.

## Unreleased

- `sovittu sample` opens Larkspur, a made-up company, without your own Slack: its report and the review page, from results shipped with Sovittu, so no model or key is needed. `--live` audits it with your own model instead. The same report is [online](https://synheart-ai.github.io/sovittu/).

- Local models are much more accurate: on the new benchmark (`bench/`), qwen3:8b goes from an F1 of 70% to 95%, and qwen3:32b from 92% to 98%. Messages are now cited as `m1`, `m2`, … instead of Slack timestamps, and local models read 5 conversations per call instead of 25. The first audit after upgrading asks the model again, because the prompt changed.
- The docs say to start Ollama with `OLLAMA_CONTEXT_LENGTH=32768`. With a smaller context window, Ollama shortens prompts without an error.
- `bench/`: a made-up workspace with an answer key, to measure any model, Claude or local.
- More reopenings are found. A later decision that changes an earlier one without saying so, and a question that doubts a decision ("are we still sure about Postgres?"), are now joined to that decision and shown as reopenings. On the benchmark, Claude Opus shows 10 of 12 reopenings instead of 8, Haiku 9 instead of 5, and the qwen3 models 7 to 9 instead of 1 to 3. Grouping asks the model a few more small questions, and the first audit after upgrading asks them all once.
- The benchmark scores reopenings as the report shows them, after grouping.
- `sovittu review`: **Build report** opens the report in a new tab. Messages show their Slack formatting (bold, italic, strike, code, lists, emoji, mentions) instead of the raw marks. The Confirm / Reject / Next bar no longer covers the end of an item. Items you just reviewed stay in the list, dimmed, with a note saying why. When port 7337 is taken, review uses the next free port instead of stopping with a traceback.

## 0.1.0 — 2026-12-13

The first release. It is alpha: expect rough edges.

- Reads a Slack export, or fetches Slack channels, GitHub pull requests and issues, Linear issues and projects, and Notion pages into one zip with `sovittu fetch`.
- Replaces every person with a stable pseudonym before any text leaves your machine, then runs a leak check over everything that would be sent and stops if it finds a name, an email or a user ID.
- Finds decisions and commitments, merges restatements into one decision, and records when a settled question was reopened, with each item linked to the messages it came from.
- Looks for evidence that a decision was carried out (a merged pull request, a completed issue, a reply like "shipped") and says "no evidence found" rather than counting it as a failure.
- Shows a dry-run estimate before anything is sent: a token range, a cost range, and the size of the message text. Nothing is sent until you say yes.
- Runs with Claude through your own API key, or with a local model so that nothing leaves your machine.
- Opens a local review page where you confirm, reject, merge or split each item before it counts.
- Builds an offline report: an explorer to search and filter every decision, commitment and open question, and a story of the year to play through.
- Saves share images from the story's share box with no names, channels or quotes, and writes `share.json` with numbers and only the features you approve.
- Exports your decisions as files a coding agent can read cheaply: `AGENTS.md`, what is still open, one file per area and per item, and JSON Lines.
- Reads text in screenshots on your machine (macOS Vision or Tesseract); images are never sent to a model.
- No telemetry, and no scoring or ranking of people.
