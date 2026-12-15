# Sovittu

[![PyPI](https://img.shields.io/pypi/v/sovittu.svg)](https://pypi.org/project/sovittu/)
[![Python](https://img.shields.io/pypi/pyversions/sovittu.svg)](https://pypi.org/project/sovittu/)
[![CI](https://github.com/synheart-ai/sovittu/actions/workflows/ci.yml/badge.svg)](https://github.com/synheart-ai/sovittu/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

**What we agreed. What we promised. What happened next.**

**[See a sample report](https://synheart-ai.github.io/sovittu/)** of Larkspur, a made-up company, or open it on your machine in a minute, with no Slack and no API key:

```bash
uv tool install sovittu    # or: pipx install sovittu
sovittu sample
```

No `uv` yet? [Install it first](https://docs.astral.sh/uv/getting-started/installation/).

A choice gets made in one thread. Someone takes the next step in another. A month later, the same question comes back—and the reasoning is buried somewhere between them.

Sovittu follows that history. It turns the Slack channels you choose into a source-linked record of decisions, commitments, and the moments a settled question became open again. You review the findings before they count.

## The name means “agreed”

[*Sovittu*](https://www.suomisanakirja.fi/englanti/sovittu) is Finnish for **agreed**, **arranged**, or **settled**. It names the moment a conversation becomes something a team can act on.

> “Let's use Postgres.”
>
> “I'll own the migration by Friday.”
>
> “Are we still going with Postgres?”

Three messages. A decision, a commitment, and a question about whether the agreement still holds. Sovittu connects them, keeps the evidence close, and gives the team a place to review what stands.

| What we agreed | What Sovittu helps you trace |
|---|---|
| **A decision** | What was chosen, where it applies, and when it was revisited. |
| **A commitment** | What someone undertook to do, for whom, and by when. |
| **Follow-through** | Messages and linked work that suggest what happened afterward, with uncertainty made explicit. |

The aim is a shared memory of what the team meant to do—and a useful starting point for the next conversation.

## Start with your conversations

Sovittu runs on your machine. Bring a Slack export, or fetch selected channels through Slack's API. The report helps you see:

- distinct decisions, with repeated mentions grouped together;
- the choices that kept coming back, with a timeline of each reopening;
- commitments and the available evidence of follow-through;
- up to three open decisions worth settling next.

```bash
uv tool install sovittu           # or: pipx install sovittu
sovittu run                       # pick sources, fetch, see the estimate, say yes, review
# or, from a Slack export you already have:
sovittu audit slack-export.zip    # asks which channels, shows the estimate, asks before sending
sovittu review
```

The [usage guide](#usage) walks through a whole run.

Your export stays on your machine. Sovittu sends message text only to the model provider you choose, using your own API key, after pseudonymizing workspace identities and checking for potential leaks. Or [run it fully locally](#nothing-has-to-leave-your-machine), so that nothing leaves your machine at all.

## Nothing has to leave your machine

With a model running on your own computer, no message text goes to a model provider. The only network calls left are `sovittu fetch` reading your own Slack, GitHub, Linear and Notion; with a Slack export you already have, there are none.

```bash
# Ollama serves the model: install it from ollama.com, then
OLLAMA_CONTEXT_LENGTH=32768 ollama serve   # a smaller window cuts long prompts silently
ollama pull qwen3:8b               # about 10 GB in use: fits a 16 GB laptop
sovittu run --model local:qwen3:8b
```

With 48 GB of memory or more, use `qwen3:32b` (about 29 GB in use) instead: it finds more, reports fewer things that aren't decisions, and its calls rarely fail.

On [the benchmark](https://github.com/synheart-ai/sovittu/blob/main/bench/README.md), qwen3:32b finds almost everything Claude does, and qwen3:8b about nine in ten. They also differ in four ways:
- they report a few more things that aren't decisions, which you reject in review;
- now and then a call fails, more often with qwen3:8b; `audit` says so, and running it again retries only those conversations;
- they show a few fewer reopenings, the moments a settled decision is questioned or reversed: 7 to 9 of 12 on the benchmark, against 10 for Claude Opus;
- they are slower: several times slower than Claude on a laptop, so start a large run and come back to it.

---

## What you get

Two private pages in `sovittu-report/`, both offline, both linked back to the messages behind every item:

- **`index.html`, the explorer.** Every decision, commitment, open question and shipped feature from the period. Search them, filter by area, proof status or month, and open any one to read what was said. The view lives in the address, so a filtered list can be bookmarked. It leads with the numbers that matter: decisions carried out, still open, reopened, in a possible clash, promises past due, and three to settle first.
- **`story.html`, the story of the year.** Fourteen cards to play through or share.

Each decision and commitment has one proof status: *carried out*, *reversed*, *no proof found*, *proof in another tool*, *too early to tell*, *nothing to carry out* or *not a decision* (see [the report](https://github.com/synheart-ai/sovittu/blob/main/docs/report.md)).

## How it works

```
export.zip ─► filter ─► pseudonymize ─► extract ─► group ─► reopenings ─► evidence ─► metrics ─► review ─► report
              (you pick   (keyed,        (model +    (one      (same subject  (links,     (plain    (you      (private;
               channels    on your        phrase     decision   decided again  "done",     code)     confirm)  share only
               and dates)  machine)       cues)      per        later)         linked PRs)                     if approved)
                                                     cluster)
```

1. **Filter.** You choose the channels and the date range. DMs are never read. Channels you exclude, such as `--exclude hr,finance`, are skipped.
2. **Pseudonymize.** Every user is replaced by a stable keyed pseudonym (`P-3fa1`) before any text reaches a model, and names from the workspace's user list are replaced wherever they appear in the text. The key is generated on your machine and never leaves it.
3. **Extract.** A model, helped by phrases like "we decided", "let's go with" and 👍 reactions, proposes decision and commitment candidates. Each candidate cites the exact messages it comes from.
4. **Group.** Restatements of the same decision are merged into one, so the count is distinct decisions.
5. **Reopenings.** A later message that revisits, reverses or questions a settled decision is recorded as a reopening, with its date.
6. **Evidence.** Sovittu looks for signs each decision was carried out: a linked or merged pull request, an issue, or a reply like "shipped". Code finds the candidates and the model checks that each one is really about that decision. It records *evidence found*, *contrary evidence found* or *no evidence found*. **No evidence found is not counted as failure**, because plenty of work happens outside Slack.
7. **Metrics.** Every number is computed by plain, deterministic code from the grouped results. The model finds things and never writes a number.
8. **Review.** `sovittu review` opens a local page where you confirm, merge or reject each decision before the final report is built.

## Principles

- **No scoring of people.** There are no per-person scores, rankings or activity counts, and the code has no way to produce one.
- **Every number has a source.** Click any figure to see the messages behind it.
- **Missing evidence stays missing.** "No evidence found" is shown as such and never counted as a failure.
- **A person checks before anything is shown.** The report is built from what you confirm in `sovittu review`.
- **Sharing is opt-in.** The story's share box saves only the cards you pick, as images with no names, channels or quotes; `sovittu share` writes numbers and only the features you approve.

## Usage

A full run, start to finish: install, get your Slack data, choose a model, check what would be sent, run, review, share. Every command runs on your machine.

### 1. Install

Sovittu needs Python 3.10 or newer. If you don't have [uv](https://docs.astral.sh/uv/getting-started/installation/) or [pipx](https://pipx.pypa.io/stable/how-to/install-pipx.html), install one first (uv also installs Python for you).

```bash
uv tool install sovittu      # or: pipx install sovittu
# or, from a checkout: uv tool install .
sovittu --version
```

Work in a folder of its own, outside any git repository and any synced folder (iCloud, Dropbox): Sovittu keeps its working files in `./.sovittu/` and writes the report to `./sovittu-report/`.

```bash
mkdir -p ~/sovittu-runs/acme && cd ~/sovittu-runs/acme
```

### 2. Get your data

Sovittu reads one zip. It can come from a Slack export, or from `sovittu fetch`, which reads Slack channels, GitHub pull requests and issues, Linear issues and projects, and Notion pages into one zip.

| | Slack export | `sovittu fetch` |
|---|---|---|
| Who can do it | A workspace admin | Anyone, with a small Slack app you add once and/or a GitHub, Linear or Notion token |
| Private channels | Business+ and Enterprise, with export approval | The ones you're a member of |
| GitHub pull requests and issues | No | Yes: descriptions, comments, reviews, and whether each was merged or closed |
| Linear issues and projects | No | Yes: descriptions, comments, and whether each was completed or canceled |
| Notion pages | No | Yes: the text of pages shared with your integration, and their comments |
| Screenshots | No | Yes (asked when you pick, or `--images`) |
| Direct messages | Never read | Never requested |

**A. A Slack export.** In Slack: *Workspace settings → Import/Export data → Export*, pick the dates, download the zip. See [Getting a Slack export](https://github.com/synheart-ai/sovittu/blob/main/docs/slack-export.md).

**B. `sovittu fetch`.** Give it a token for each source you want. Sovittu reads credentials from your shell's environment only; it does not load a `.env` file.

- **Slack**: at [api.slack.com/apps](https://api.slack.com/apps), choose **Create New App → From a manifest**, pick your workspace, and paste [`slack-app-manifest.yaml`](https://github.com/synheart-ai/sovittu/blob/main/slack-app-manifest.yaml). It asks only for read access to channels, the member list and files: no direct messages, no emails, nothing posted, no bot. Then **OAuth & Permissions → Install to Workspace**, and copy the **User OAuth Token** (`xoxp-…`; not the Bot token, not the secrets on *Basic Information*).
- **GitHub**: nothing to do if you're signed in to the GitHub CLI (`gh auth login`): Sovittu uses its token. Otherwise make a [fine-grained token](https://github.com/settings/personal-access-tokens/new) with read-only *Issues*, *Pull requests* and *Metadata* on the repositories you want. See [GitHub](https://github.com/synheart-ai/sovittu/blob/main/docs/github.md).
- **Linear**: a read-only personal API key in `LINEAR_API_KEY`. See [Linear](https://github.com/synheart-ai/sovittu/blob/main/docs/linear.md).
- **Notion**: an internal integration secret in `NOTION_TOKEN`, with the pages you want shared with it. See [Notion](https://github.com/synheart-ai/sovittu/blob/main/docs/notion.md).

Then run `fetch` and pick with the arrow keys:

```bash
read -rs SLACK_TOKEN && export SLACK_TOKEN     # paste and press Enter; nothing is shown or saved in history
read -rs GITHUB_TOKEN && export GITHUB_TOKEN   # skip this if you use the GitHub CLI
sovittu fetch
```

```
✔ Slack user token for @you in Acme
✔ GitHub token from the GitHub CLI (gh) for @you
? What should Sovittu fetch? › Jan 1, 2026 – Dec 9, 2026
  › type to filter                   5 selected · 3 channels · 2 repositories
  Slack channels  3/12
❯ ◉ #engineering     private · 14 members
  ◉ #platform        private · 9 members
  ◯ #random          31 members
  ⊘ #team-leaders    join it in Slack first
  GitHub repositories  2/24
  ◉ acme/api         private · pushed Dec 9
  ◉ acme/web         private · pushed Dec 8
  ↓ 22 more
  ↑↓ move · space select · tab all shown · enter confirm · esc cancel
```

It draws in place, in colour, under your prompt. The arrow keys or the mouse wheel move, space selects, typing filters (`api` shows only matching channels and repositories), Tab selects everything shown, Enter confirms. A yes/no for screenshots follows; each answer stays on screen as a ✔ line. Your last choice is remembered. Afterwards fetch prints the same choice as flags, for scripts:

```bash
sovittu fetch --channels 'eng*,platform' --repos 'acme/*' --images   # globs and `all` work for each
sovittu fetch --linear ENG,SEC --notion all                          # Linear teams, Notion pages
sovittu fetch --channels all --exclude '*-alert*'                    # skip bot noise in any source
sovittu fetch --list                                                  # just list what the tokens can see
sovittu fetch --until 2026-12-31                                      # again later: reads only the new days, keeps the rest
```

This writes `sovittu-export.zip`, readable only by you. Each repository becomes a channel there (`acme/api`), each pull request or issue a conversation, and a merge counts as evidence that the decision behind it was carried out. Each Linear team becomes a channel (`Linear ENG`) with its issues as conversations, and Notion pages one channel (`Notion pages`). People who appear in more than one source are matched by their full name, and by email when the Slack data includes emails (a Slack export does; the app above doesn't ask for them), so they keep one pseudonym.

Why a Slack app: Slack's API only accepts tokens issued to an app. One made in your own workspace gets Slack's normal rate limits and needs no server; your membership decides what it can read.

### 3. Choose a model

| Model | How | When |
|---|---|---|
| Claude (default) | `export ANTHROPIC_API_KEY=…`, from a [Claude Console](https://platform.claude.com) account (a Claude chat plan doesn't include API access) | The numbers you'll share |
| Claude Haiku | add `--model anthropic:claude-haiku-5-5` | Trying the flow; costs a few cents for a year of a busy channel |
| A local model | `ollama pull qwen3:32b`, then `--model local:qwen3:32b` (48 GB of memory); `qwen3:8b` on a 16 GB laptop | Nothing may leave your machine. On [the benchmark](https://github.com/synheart-ai/sovittu/blob/main/bench/README.md), qwen3:32b finds 97% of what Claude Opus finds and qwen3:8b 90%, with a few more false alarms; both are slower |

With Ollama, start the server with a larger context window, `OLLAMA_CONTEXT_LENGTH=32768 ollama serve` (or set it in the Ollama app's settings). Ollama shortens a longer prompt without an error, and the model then misses whatever was cut.

To get an Anthropic key: create a Claude Console account at [platform.claude.com](https://platform.claude.com), open **Settings → API keys**, choose **Create key**, and copy it. Then set it the same way as the Slack token, so it stays out of your shell history:

```bash
read -rs ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY
```

Run `sovittu models` for the full list.

### 4. Check what would be sent

A dry run prepares everything and calls no model. It prints counts only, never message text:

```bash
sovittu audit sovittu-export.zip --dry-run   # a zip from fetch: every channel and the period it fetched
```

```
  Reading 3 channels, Jan 1, 2026 – Dec 7, 2026
    #engineering: 519 messages in 483 conversations
    #platform: 380 messages in 342 conversations
    #product: 290 messages in 280 conversations
  20 people in these messages, pseudonymized (names of all 20 people known are replaced wherever they appear)
  1,189 messages · 1,105 conversations · 0.1M characters of message text
  Prepared: .sovittu/cache/units.jsonl
  Leak check: clean
    22 capitalized words to look over for names: `sovittu leaks --words`
  Model use: about 65 calls (10 to group them, about 2 to label and 7 to check evidence, 45 to find decisions, 0 for what shipped), ~186k–280k tokens in (some read from the prompt cache, a tenth of the price), ~116,685 out, about $2.89–$3.16 with claude-opus-5-5

  Dry run: nothing was sent to a model.
```

Then make sure no names get through:

```bash
sovittu leaks --words       # capitalized words that might be names: nicknames, clients, people outside Slack
```

Add the real names to `.sovittu/names.txt`, one per line, and run the dry run again. They're replaced with `[name]` wherever they appear.

If the leak check finds something, the run stops before anything is sent. `sovittu leaks` shows each hit with the text around it, in your terminal only. Fix it with `names.txt`, leave that channel out, or approve the hits with `sovittu leaks --accept`.

### 5. Run

The same command without `--dry-run`. It shows the estimate again and asks before anything is sent (`--yes` skips the question, for scripts):

```bash
sovittu audit sovittu-export.zip
```

`sovittu run` does fetch, this step and review in one go, with your choices made once.

Conversations are sent in batches, each with only pseudonymized text. The answers are cached, so running it again (with more channels, a fix in `names.txt`, a later date) only sends what's new or changed.

### 6. Review, then read the report

```bash
sovittu review              # opens a page on 127.0.0.1; confirm, reject, merge or split each item
```

Mark decisions settled or unsettled there too. Choices save as you go; **Build report** (or Ctrl+C) rebuilds `sovittu-report/` (the explorer, `index.html`, and the story), which counts what the model found and what you confirmed (tagging what you haven't reviewed) until you've reviewed everything, then only what you confirmed. Open it in your browser:

```bash
open sovittu-report/index.html            # macOS; xdg-open on Linux
```

### 7. Share (optional)

```bash
sovittu share                              # pick which shipped features can be posted; writes sovittu-share/share.json
```

`share.json` holds numbers (decisions, rhythm, pull requests merged) and the features you chose, and nothing else. The explorer has everything, with names, for the team; to post images, use the share box in `story.html`. Both formats are in [docs/share.md](https://github.com/synheart-ai/sovittu/blob/main/docs/share.md).

### 8. Clean up

```bash
rm sovittu-export.zip                     # or your export zip: it's a copy of your team's conversations
sovittu clean                              # deletes .sovittu/cache and the report
sovittu clean --all                        # also deletes the pseudonym key
```

If you used `fetch`, remove the app at api.slack.com/apps (that also revokes the token).

### Options worth knowing

| What | How |
|---|---|
| Choose channels | `--channels eng,product`, `--channels all` (every channel not archived), `--channels 'eng-*'`; skip some in `audit` with `--exclude hr,finance` or `--exclude 'private-*'` (`fetch` and `run` take `--exclude` too, for every source) |
| Choose the period | `--since 2026-01-01 --until 2026-12-31` (default: this calendar year) |
| Names Slack doesn't know | `.sovittu/names.txt`: nicknames, clients, family; replaced with `[name]` in any case |
| What your emoji mean | `.sovittu/emoji.txt`, one per line: `orange_heart = done`. Meanings: `done` (counts as evidence), `blocked` (contrary evidence on a request), `agreed`, `looking`, `question`, `thanks`. The ✅ ❌ 👍 👀 families are built in; `--done-emoji` adds a few without a file |
| Screenshots | `fetch --images`, then `audit` reads their text locally (macOS Vision, or Tesseract if installed); `--no-ocr` skips it. Images are never sent to a model |
| Reopenings | `--reopen-gap 14`: minimum days before a revisit counts as a reopening |
| Evidence window | `--evidence-horizon 180`: how long after a decision to look for evidence |
| See what a model gets | `audit --dry-run --preview` prints the first conversation as it would be sent |

Every command and option: [CLI reference](https://github.com/synheart-ai/sovittu/blob/main/docs/cli.md).

### When something goes wrong

| You see | Do |
|---|---|
| `not visible to this GitHub token` | The token can't read that repository: give it access, or check the name with `sovittu fetch --list` |
| `… is now … on GitHub` | The repository was renamed; Sovittu follows it. Use the new name next time |
| `not visible to this Linear key` | The key can't see that team: check the key with `sovittu fetch --list` |
| `not visible to this Notion integration` | Share the page with the integration (*⋯ → Connections*), or check the title with `sovittu fetch --list` |
| `Slack: bot token …` in `fetch --list` | You copied the *Bot* token. Use the **User OAuth Token** (`xoxp-`) |
| `you're not a member of this channel` | Join the channel in Slack, then fetch again |
| `N images couldn't be` downloaded | Add `files:read` to the app (paste the current manifest under **App Manifest**) and reinstall |
| `Nothing was sent: the leak check found something` | `sovittu leaks`, then add names to `names.txt` or `leaks --accept` |
| `no model set` | Set `ANTHROPIC_API_KEY`, or use `--model local:<name>` |
| `the prepared conversations changed since the last full audit` | You ran a dry run with other channels or dates: run the full `audit` again before `review` |

## Data and privacy

| | |
|---|---|
| **Where it runs** | On your machine. No Synheart server is involved. |
| **What a model sees** | Pseudonymized message text from the channels and dates you chose, sent with your own key. It sees nothing at all with a local model. |
| **What is stored** | `sovittu-report/` and a local working cache in `.sovittu/`. `sovittu clean` deletes both. |
| **Names** | Replaced before extraction, both as Slack users and where their names appear in the text. The pseudonym key stays in `.sovittu/key` and is used only to show names back to you in your private report. |
| **Telemetry** | None. The only network calls go to your model endpoint, and to Slack, GitHub, Linear and Notion if you run `sovittu fetch`. Screenshots are read on your machine. |

## After the audit

`sovittu export` writes what you found as files a coding agent reads cheaply: a short `AGENTS.md`, what isn't settled in `open.md`, one file per area and per item, and JSON Lines for tools. Each decision shows what holds now, so an agent doesn't act on a choice the team has since changed (see [the CLI reference](https://github.com/synheart-ai/sovittu/blob/main/docs/cli.md#sovittu-export)).

Sovittu looks backward. If you'd rather your team, and your coding agents, stop reopening settled decisions, [Synapse](https://synapse.work/?utm_source=producthunt&utm_campaign=sovittu) keeps the decisions you confirm and brings them back when a related change comes up. A planned `sovittu export --synapse` will send your confirmed decisions there as proposals, which only become binding once someone on your team approves them. Using Sovittu doesn't require Synapse.

Questions? Write to opensource@synheart.ai.

## Docs

- [How it works](https://github.com/synheart-ai/sovittu/blob/main/docs/how-it-works.md): each step of the pipeline, in detail
- [The code](https://github.com/synheart-ai/sovittu/blob/main/docs/code.md): where each part lives, and the checks CI runs
- [The report](https://github.com/synheart-ai/sovittu/blob/main/docs/report.md): the explorer and the story, and exactly how each number is computed
- [Data and privacy](https://github.com/synheart-ai/sovittu/blob/main/docs/privacy.md): what is read, what leaves your machine, what is kept
- [CLI reference](https://github.com/synheart-ai/sovittu/blob/main/docs/cli.md): every command and option
- [Getting a Slack export](https://github.com/synheart-ai/sovittu/blob/main/docs/slack-export.md): how to export only the channels you want
- [GitHub](https://github.com/synheart-ai/sovittu/blob/main/docs/github.md): the token, which repositories, and what is read from them
- [Linear](https://github.com/synheart-ai/sovittu/blob/main/docs/linear.md): the key, which teams, and what is read from them
- [Notion](https://github.com/synheart-ai/sovittu/blob/main/docs/notion.md): the token, which pages, and what is read from them

## Status

Sovittu is alpha: expect rough edges, and tell us about them in the [issues](https://github.com/synheart-ai/sovittu/issues). It reads Slack exports, or fetches public and private Slack channels, GitHub pull requests and issues, Linear issues and projects, and Notion pages, and reads screenshot text on your machine. Planned: export to Synapse, Microsoft Teams exports.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](https://github.com/synheart-ai/sovittu/blob/main/CONTRIBUTING.md) for the dev loop and the checks CI runs. Never include real messages or names from your workspace in an issue or pull request. Security and privacy reports go through [SECURITY.md](https://github.com/synheart-ai/sovittu/blob/main/SECURITY.md).

## License

[Apache 2.0](https://github.com/synheart-ai/sovittu/blob/main/LICENSE) © Synheart. The report pages bundle third-party code and fonts under their own licenses: see [THIRD_PARTY_NOTICES.md](https://github.com/synheart-ai/sovittu/blob/main/THIRD_PARTY_NOTICES.md).

Built by [Synheart](https://synheart.ai) in Montréal.
