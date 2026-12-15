# CLI reference

```
sovittu <command> [options]
```

## `sovittu audit <export.zip>`

Runs the pipeline on a Slack export, or on the zip `sovittu fetch` wrote, and builds a draft report. After the estimate it asks before sending anything (in a terminal); `--yes` skips the question.

| Option | Default | Description |
|---|---|---|
| `--channels a,b,c` | a zip from fetch: everything it fetched; else asks | Channels to read: names, `all` (every channel not archived), or patterns like `'eng-*'`. Without it, a zip from `sovittu fetch` is read whole (you chose at fetch); for a Slack export, Sovittu lists the channels it found and asks. `--exclude` takes the same forms. |
| `--exclude a,b` | none | Channels to skip, even if listed. |
| `--since YYYY-MM-DD` | the fetched period, else Jan 1 this year | Start of the period. |
| `--until YYYY-MM-DD` | the fetched period, else today | End of the period. |
| `-y`, `--yes` | off | Send without asking after the estimate. Audit asks only when both input and output are a terminal; a script or a log doesn't get the question. Declining exits with code 5. The question names every model that will read the text. |
| `--model <provider:name>` | first provider with a key set | The model for every step, e.g. `anthropic:<model>`. Use `local:<name>` for a model served on your machine by Ollama, LM Studio or any OpenAI-compatible server (see `SOVITTU_LOCAL_URL`). |
| `--extract-model <provider:name>` | `--model` | A model for finding decisions only, the step that reads every conversation: a cheaper one keeps the cost down while grouping, topics and what shipped use `--model`. Answers are cached per model, so switching it sends everything again. |
| `--triage-model <provider:name>` | `anthropic:claude-haiku-5-5` with an Anthropic model; none with a local one | A small model that first reads pull requests with no discussion (only a description, plain approvals and the merge) and keeps those that might hold a decision, commitment or open question. Only those get the full read. On a GitHub-heavy run this cuts the cost of finding decisions by about a third, and it is told to keep anything in doubt. Its answers are cached. |
| `--no-triage` | off | Read every pull request description in full. |
| `--reopen-gap <days>` | `14` | Minimum days before a revisit counts as a reopening. |
| `--evidence-horizon <days>` | `180` | How long after a decision to look for evidence. |
| `--out <dir>` | `./sovittu-report` | Where to write the report. |
| `--name <team>` | `Your team` | Your team's name, shown on the story (`story.html`). |
| `--dry-run` | off | Filter, pseudonymize and run the leak check, print a token range and a cost range for the chosen model, plus the characters of message text and the path of the prepared file, and stop. No model calls. Prints counts, conversation IDs and the names of the channels you chose; no message text. |
| `--preview` | off | With `--dry-run`, also print the first conversation as the model would see it. |
| `--no-ocr` | off | Don't read the text in screenshots fetched with `fetch --images`. |
| `--done-emoji a,b` | none | More reactions that mean "done". For every meaning, use `.sovittu/emoji.txt`: `name = done\|blocked\|agreed\|looking\|question\|thanks`. |

Before any model call, `audit` runs a leak check over everything it would send and stops if it finds a user ID, an email or a known name (lowercase names that are also common words, like "will" or "price", and lowercase two-letter names are counted instead). See `sovittu leaks`.

Re-running `audit` reuses the cache and your review choices. Only conversations whose text as the model would see it changed (new messages, a new emoji meaning that touches them) are sent again.

## `sovittu run`

`fetch`, then `audit` on the zip it wrote (every channel and the period fetched; the estimate, then a yes before anything is sent), then `review`. It takes fetch's options (`--channels`, `--repos`, `--linear`, `--notion`, `--exclude`, `--since`, `--until`, `--images`, `--full`) and audit's model options (`--model`, `--extract-model`, `--triage-model`, `--no-triage`, `--yes`, ...), plus `--zip` (default `sovittu-export.zip`), `--out`, `--no-review` and `--port`. With no source flag, it opens fetch's picker.

## `sovittu sample`

Opens Larkspur, a made-up company, so you can see what Sovittu finds without your own Slack: its report (`sovittu-sample/`) and the review page. Larkspur's 113 messages in five Slack channels were written by hand for the [benchmark](../bench/README.md). What the report shows is what an audit of them with Claude Opus found, shipped with Sovittu, so no model or key is needed and nothing is sent.

The sample has its own home, `.sovittu/sample/`, apart from your own audits. It starts fresh each time, so review choices made in it are not kept.

| Option | Default | Description |
|---|---|---|
| `--live` | off | Audit the sample with your own model instead, as `audit` would: the estimate, then a yes before anything is sent. It takes audit's model options (`--model`, `--extract-model`, `--yes`, ...). |
| `--out <dir>` | `./sovittu-sample` | Where to write the report. |
| `--no-review` | off | Write the report; don't open review. |
| `--port <n>` | `7337` | Review's local port. |

## `sovittu fetch`

Reads Slack channels (private ones included), GitHub pull requests and issues, Linear issues and projects, and Notion pages into one zip with the same layout as a Slack export, so `audit` reads it like one. Slack's token comes from `SLACK_TOKEN`; GitHub's from `GITHUB_TOKEN` or the GitHub CLI; Linear's from `LINEAR_API_KEY`; Notion's from `NOTION_TOKEN`. Direct messages and group DMs are never requested. See [Getting a Slack export](slack-export.md#private-channels-through-the-api) for the Slack app, [GitHub](github.md), [Linear](linear.md) and [Notion](notion.md) for the others.

Sources are fetched at the same time, each within its own service's rate limits; inside a source, Slack channels (4 at a time), GitHub repositories (8) and Linear teams (4) are read together too, and the zip is the same whatever finishes first. When a service answers "slow down", every reader of that service waits, not just the one refused. Slack's member list is read first, so the other sources can match people to it (guests from other Slack organizations are looked up last, so they aren't matched).

With none of `--channels`, `--repos`, `--linear` and `--notion`, in a terminal, fetch lists what each token can see and lets you pick with the arrow keys: ↑↓ move, space selects, typing filters, Tab selects everything shown, Enter fetches, Esc clears the filter or cancels. Your last choice is preselected, and fetch prints it as flags afterwards. Outside a terminal it prints the lists instead.

| Option | Default | Description |
|---|---|---|
| `--list` | off | List the channels, repositories, Linear teams and Notion pages the tokens can see, and stop. |
| `--channels a,b,c` | picker | Slack channels: names, `all`, or patterns like `'eng-*'`. |
| `--repos o/a,o/b` | picker | GitHub repositories: `owner/name`, `all`, or patterns like `'acme/*'`. |
| `--linear ENG,SEC` | picker | Linear teams: keys, `all`, or patterns like `'E*'`. Their issues, comments and projects. |
| `--notion all` | picker | Notion pages: `all` (every page shared with the integration), or page titles and the titles of their parents, or patterns. |
| `--exclude a,b` | none | Skip these even if selected, in every source: channels, `owner/name` repositories, Linear team keys and Notion page titles (a page is skipped with the pages under it), or patterns like `'*-alerts'`. The same forms as `audit --exclude`. An entry that matches nothing in any source is named in a warning. |
| `--since`, `--until` | Jan 1 this year, today | The period. Threads started up to 90 days before it are checked for replies inside it; replies after it are not fetched. |
| `--out <file>` | `sovittu-export.zip` | The zip to write, readable only by you. |
| `--images` | off | Also download Slack images (screenshots), so `audit` can read their text on your machine. Needs the `files:read` scope (in the manifest). The picker asks. |
| `--full` | off | Read everything again. Without it, when the zip at `--out` was fetched with the same choices and start date, only the days from three days before its end are read; earlier days, images, people and channels are kept from it. New messages, replies to old threads and new comments on old pull requests and issues are all caught this way; edits to old messages are not. Notion is always read in full. |

## `sovittu leaks`

Shows what the leak check found in the last `audit`, with the text around each hit. This prints message text: keep it in your terminal.

| Option | Default | Description |
|---|---|---|
| `--words` | off | Also list capitalized words that aren't known names (nicknames, clients, people outside the workspace), most frequent first. Add the real ones to `.sovittu/names.txt` (UTF-8, one per line, `#` at the start of a line for comments) and run `audit` again; they're replaced with `[name]` in any case. |
| `--accept` | off | Approve every current hit, so `audit` sends them as they are. An approval covers the hit with the text around it; if that text changes, it's a new hit. Approvals are deleted with the cache. |

## `sovittu review`

Opens the local review page (`http://127.0.0.1:7337`, with a one-time token in the link; other sites in your browser can't read it). It has the look of the report: decisions, commitments and questions in tabs, a list on the left and the item you're reading on the right, with every place it was said. For each one you **Confirm** or **Reject** it (left out of every number), say whether a decision is settled or a question answered (or leave it to Sovittu), merge items that are one, or move mentions that aren't into a new item. Messages show their Slack formatting (bold, italic, strike, code, lists, emoji and mentions); their text is never run as HTML. Each item shows its state, an item you act on stays in the list, dimmed, until you change the view or click **Hide**, and every choice can be undone while the page is open. Choices are saved as you make them. Click **Build report**, or stop the command with Ctrl+C, to rebuild the report from them; Build report also opens it in a new tab, unless you passed `--no-open`.

Keys: `j`/`k` move, `y` confirms, `n` rejects, `s` cycles settled, `x` picks an item to merge, `u` undoes, `/` searches. **Confirm the rest…** confirms every item not reviewed yet, of every type, after asking; it can be undone too.

| Option | Default | Description |
|---|---|---|
| `--port <n>` | `7337` | Local port. When it is taken (say, by another review), the next free one is used and printed. |
| `--no-open` | off | Don't open the browser automatically. |
| `--out <dir>` | `./sovittu-report` | Where Build report writes the report. |

## `sovittu share`

Writes `share.json`: numbers that are safe to post publicly, plus the shipped features you approve. In a terminal it lists every shipped feature in a picker, exactly as it would be shared, with your earlier choices (or else the model's suggestions) ticked. A choice covers that exact wording: if a later audit words a feature differently, it is asked about again. The file never holds names, quotes, the wording of decisions, channels, repositories or links. Decision numbers count only what you confirmed in `sovittu review`. The format is in [share.md](share.md).

| Option | Default | Description |
|---|---|---|
| `--out <dir>` | `./sovittu-share` | Where to write `share.json`. |
| `--features <ids>` | asks | Include these features without asking: IDs (as listed without a terminal), `approved` (your earlier choices, where the wording hasn't changed), or `none`. Without a terminal and without `--features`, the features are listed as they would be shared, and nothing is written. |

## `sovittu export`

Writes the decisions, commitments and open questions as files a coding agent can read cheaply, in layers, so it reads only what a task needs:

| File | What it holds |
|---|---|
| `AGENTS.md` | How to read the rest, and the topics with their counts. Point your agent here. |
| `open.md` | What isn't settled: open or clashing decisions, open or overdue commitments, open questions. One line each. |
| `areas/<area>.md` | One line per item in an area (engineering, product, design, research, marketing, sales, finance, people, legal-compliance, operations): id, state, proof status, date, and what holds now. |
| `items/<id>.md` | One item in full: what holds now, its history, the evidence for or against it, possible clashes. |
| `items.jsonl` | The same records as JSON, one per line, for tools. |

A decision that was revised or reversed shows its latest statement as what holds now, with the earlier ones as history. Rejected items are never written; unreviewed ones are, marked.

| Option | Default | Meaning |
|---|---|---|
| `--out <dir>` | `sovittu-agent` | Where to write the files: a new or empty folder, or one an earlier export wrote (it is replaced). The folder is readable only by you. |
| `--names` | off | Keep people's names, and channel and repository names as they are. By default each person is "a teammate", channel names are as the model saw them (a person's name in one is replaced), and a link is kept only when it names no one. |
| `--confirmed-only` | off | Only what you confirmed in review. |

The files hold your team's decisions in plain words: check them before committing them to a repository others can read.

After an export, `audit` and each **Build report** in `review` (and closing review) write it again, with the same options, as long as the folder is still there, so an agent doesn't read stale decisions. A failure to write it is reported, not ignored.

## `sovittu models`

Lists the supported model providers, the environment variable each one needs, and how to use a local model.

## `sovittu clean`

Deletes `.sovittu/cache/` and `sovittu-report/`, and the sample's `.sovittu/sample/` and `sovittu-sample/`. Add `--all` to delete the pseudonym key too.

## Environment

| Variable | Used for |
|---|---|
| `ANTHROPIC_API_KEY` | Model calls to Anthropic, the only hosted provider. `ANTHROPIC_AUTH_TOKEN` is accepted in its place |
| `SLACK_TOKEN` | `fetch` only: the Slack user token (`xoxp-…`) the app from [`slack-app-manifest.yaml`](../slack-app-manifest.yaml) gives you |
| `GITHUB_TOKEN` | `fetch --repos` only. Sovittu tries `GITHUB_TOKEN`, then `GH_TOKEN`, then the GitHub CLI's token (`gh auth token`) if you're signed in |
| `GH_TOKEN` | The same as `GITHUB_TOKEN`, used when that isn't set |
| `LINEAR_API_KEY` | `fetch --linear` only: a Linear personal API key (read-only is enough) |
| `NOTION_TOKEN` | `fetch --notion` only: a Notion internal integration secret |
| `SOVITTU_LOCAL_URL` | The OpenAI-compatible endpoint for `local:` models (default `http://localhost:11434/v1`, Ollama's). Local endpoints are called without a key: a server that requires an API key isn't supported |
| `SOVITTU_HOME` | Change the location of `.sovittu/` |
