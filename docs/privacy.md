# Data and privacy

Sovittu reads your team's conversations, so you should know exactly what happens to them.

## Summary

| | |
|---|---|
| **Where it runs** | On your machine. There is no Sovittu or Synheart server. |
| **What it reads** | Only the channels, repositories, Linear teams, Notion pages and dates you choose. Never DMs or group DMs; from GitHub, only the conversation on pull requests and issues, never code; from Linear, issues, comments and projects (and the workspace's list of people, so names typed in text are replaced); from Notion, only the text of pages shared with your integration (titles too) and their comments, including comments on blocks. |
| **What leaves your machine** | Pseudonymized message text, sent to the model provider you configure, using your own API key. Nothing, if you use a local model. |
| **What it stores** | A working cache in `.sovittu/` and the report in `sovittu-report/`, both in the folder where you run it. |
| **Telemetry** | None. Sovittu makes no network calls other than to your model endpoint, and to Slack, api.github.com, api.linear.app and api.notion.com only when you run `sovittu fetch` (to files.slack.com and slack-files.com too, with `--images`). Each token goes only to its own host. |

## Before anything is sent to a model

1. **Channel filter.** Only the channels you listed. DMs and group DMs are skipped even if they're in the export. `--exclude` skips channels such as `#hr` or `#finance`.
2. **Pseudonyms.** Each Slack user ID becomes a stable pseudonym, computed as a keyed HMAC with a key that never leaves your machine. `@mentions` in the text are rewritten to match.
3. **Names in the text.** Every name a person goes by (real, display, first and last names, handles, and names seen on messages) is replaced with their pseudonym wherever it appears in message text, so "ask Sarah" becomes "ask P-3fa1". Email addresses and Slack user IDs are replaced too.
4. **Your own list.** Names in `.sovittu/names.txt` (nicknames, clients, people outside the workspace) become `[name]`.
5. **Screenshots.** Text in images is read on your machine (macOS Vision, or Tesseract), then goes through the same name rewriting and leak check as message text. The images themselves are never sent. `--no-ocr` skips them.
6. **Reactions.** Emoji reactions are sent as their name, count and meaning (`:white_check_mark:×2 (done)`), never with who reacted.
7. **No profile data.** Names, display names, emails, titles and avatars from `users.json` are never sent.
8. **Leak check.** A second pass reads everything that would be sent and looks for user IDs, anything shaped like one, emails (also written `name at host dot com`) and known names. It looks harder than the rewriting: in a copy of the text with case, accents and apostrophe styles folded away, it also catches a known name written as one word (`sarahlee`), and any possessive the rewriting left (`Sarahs` is rewritten for names that aren't common words). If it finds anything, nothing is sent until you fix it or approve it (`sovittu leaks`). Lowercase names that are also common words ("ask will", "the price") and lowercase two-letter names are counted but don't stop the run. It prints only counts and conversation IDs; `sovittu leaks` shows the text in your terminal. Each approval covers one hit as you saw it: if the text around it changes, it needs approving again.

Message text can still contain names nobody listed, misspellings, lowercase names that are also common words, phone numbers and other personal details. `sovittu leaks --words` lists capitalized words (bot names included) to look over for names. If a channel is sensitive, leave it out, or use a local model.

## Choosing a model

- **Hosted model, your key.** Text goes to that provider under your account and their terms. Check your provider's data retention settings; many offer zero data retention for API traffic.
- **Local model.** Run `--model local:<name>` against a model served on your own machine by Ollama, LM Studio or any OpenAI-compatible server. Nothing leaves your machine. It is slower, and a little less accurate: on the [benchmark](../bench/README.md), qwen3:32b scores an F1 of 95% and qwen3:8b 89%, against 99% for Claude Opus. They also show a few fewer reopenings (a decision questioned or reversed later): 7 to 9 of 12, against 10 for Claude Opus. With Ollama, set `OLLAMA_CONTEXT_LENGTH=32768`: by default it may shorten Sovittu's prompts without an error.

Run `sovittu models` to see what's supported.

## What is kept, and how to delete it

| Path | Contains | Delete with |
|---|---|---|
| `.sovittu/key` | The pseudonym key | `sovittu clean --all` |
| `.sovittu/names.txt` | Extra names you listed | Delete the file |
| `.sovittu/cache/` | The pseudonymized units, leak check results and approvals, what the model found, your review choices, and the original messages with names for the private report and review page (never sent to a model) | `sovittu clean` |
| `sovittu-report/` | The private report: the explorer (`index.html`) and the story (`story.html`), with names | `sovittu clean` |
| `sovittu-share/` | `share.json`: numbers and the shipped features you approved, no names | Delete the folder |
| `sovittu-agent/` | What `sovittu export` wrote for coding agents: your decisions and commitments; people appear as "a teammate" unless you passed `--names` | Delete the folder |
| `~/Library/Caches/sovittu/` (or `$XDG_CACHE_HOME/sovittu/`) | macOS only: the compiled helper that reads screenshot text with Vision. No data | Delete the folder |

`.sovittu/` is readable only by you and gets a `.gitignore`, so it isn't committed by accident. (With `SOVITTU_HOME` set to a folder that already exists, Sovittu doesn't add one.) Sovittu never modifies or deletes your export file.

## What Sovittu will not do

- Score, rank or count individual people, or measure anyone's activity.
- Put an image in the story's share box that you didn't pick, or put a shipped feature in `share.json` without your approval of that feature.
- Send anything to Synheart.
