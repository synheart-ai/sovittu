# How it works

Sovittu turns a chat history into a list of decisions, each with its full history, and builds a report from what you confirm. Every step runs on your machine. The only network calls go to the model you configure, and to Slack and GitHub if you run `sovittu fetch`. Screenshot text is read locally (macOS Vision or Tesseract) and is rewritten and leak-checked like message text before it is sent.

```
export.zip ─► filter ─► pseudonymize ─► extract ─► group ─► reopenings ─► evidence ─► metrics ─► review ─► report
```

## 1. Filter

Sovittu reads a standard Slack export: one folder per channel, with one JSON file per day, plus `users.json` and `channels.json`. `sovittu fetch` writes the same layout, with each GitHub repository as a channel and each pull request or issue as a thread (see [GitHub](github.md)).

- **Channels.** Only the channels you list with `--channels` are read. Without it, Sovittu lists the channels it found and asks you to choose.
- **Dates.** `--since` and `--until` limit the period. The default is the current calendar year.
- **Excluded by default.** Direct messages and group DMs (`dms.json`, `mpims.json` and their folders) are never read, even if they're in the export. Channels named with `--exclude` are skipped as well.
- **Units.** Messages are grouped into threads, and messages outside threads are grouped by channel and time gap. Each unit is the smallest piece of conversation where a decision can be read in context.

## 2. Pseudonymize

Before any text reaches a model, every person is replaced with a stable pseudonym such as `P-3fa1`.

- A pseudonym is `P-` followed by the first four hex characters of an HMAC-SHA256 of the Slack user ID, keyed with a random key generated on first run and stored in `.sovittu/key`. If two people would share a pseudonym, both get two more characters.
- `@mentions` in message text are rewritten to the same pseudonym, so the model can still follow who asked, who agreed and who owes what.
- Every name a person goes by is replaced with their pseudonym wherever it appears in the text: real, display and first names from `users.json`, their normalized and accent-free forms, each word of the real name (so surnames too), the Slack handle, and names carried on the messages themselves (guests from other workspaces, renamed people). A name is matched as a whole word: no letter may touch it, so `Sarah-approved`, `@sarah` and `sarah_lee` are caught; for names of three letters or more that aren't common words, a possessive is too (`Sarahs`, `Sarah's` become `P-3fa1's`). Slack's stand-in for accounts it no longer names ("Deactivated User") is not a name, so "user" and "users" stay as they are. Names are split at spaces and hyphens, the full name is also matched as one word (`sarahlee`), curly and straight apostrophes match each other, and names in scripts written without spaces (Chinese, Japanese, Korean, Thai) are matched anywhere; for a three- or four-character name written without a space (김민수, 田中太郎), the last two characters (the given name) and, for four, the first two are matched too. Many such given names are also words (지원 is "support"), so those words get replaced as well. A display name stops at `|`, ` - ` or `(`, so "Priya | Platform" doesn't make "Platform" a name. A name two people share becomes `P-?` instead of guessing. Names that are also common words (Will, May, Price, Hall) and two-letter names (Li, Jo) are replaced only when capitalized; every other name is replaced in any case; one-letter names and two-letter English words (It, Is) are never treated as names. The private report always shows the original text.
- Known Slack user IDs, email addresses (including URL-encoded ones), bot display names and custom reaction names are rewritten the same way.
- Names you list in `.sovittu/names.txt` become `[name]`, in any case.
- Display names, real names and emails from `users.json` are never sent to the model.
- A leak check then reads everything that would be sent and stops the run if a user ID, email or known name is left. For names it looks harder than the rewriting: case, accents and apostrophe styles are folded away, and a name joined to other letters it couldn't safely rewrite counts (see `sovittu leaks`).
- Your private report maps pseudonyms back to names using the local key. Shared story images never contain names or pseudonyms: the story's share box draws them from a copy with names, channels and quotes replaced.

## 3. Extract

Two kinds of conversation are sorted first, by code and a small model, so the full read goes where decisions are:

- **Slack's own notices alone** ("added an integration", reminders, joins and leaves) are not sent at all. Other bot posts are: standup bots and meeting notes carry people's words.
- **Work records**, a pull request with no discussion (only its description, plain approvals and merge), are most of the text on a run that includes GitHub, and only a small share of them hold a decision, commitment or open question. A small model (`--triage-model`, Haiku by default with an Anthropic model) reads them first and keeps any that might; it is told to keep anything in doubt. `--no-triage` turns this off.

For each unit, the model proposes zero or more **candidates**. Phrase cues such as "we decided", "let's go with", "agreed" and "going forward", and approval reactions like 👍 or ✅, are passed along as hints.

A **decision candidate** has:
- **subject:** what it's about (e.g. "primary database");
- **statement:** what was chosen;
- **scope:** the team, system or area it applies to;
- **made by:** a pseudonym or role;
- **time;**
- **confidence;**
- **sources:** references to the exact messages (channel and timestamp).

A **commitment candidate** also has a debtor, a creditor, what is owed, and a due date or condition.

A candidate with no source message is discarded.

## 4. Group restatements

Teams state the same decision many times, in different channels and words. Candidates about the same decision are grouped into one **cluster**:
- grouping uses subject similarity together with overlap of named systems and scope;
- borderline pairs can be confirmed by the model (at most 400 new questions a run; the rest are asked on the next run);
- a decision or open question with nothing earlier in its cluster is offered to the model with the 8 closest earlier decisions: those sharing a subject word or a named system, or also the topic when extraction already marked it as revising, reversing, questioning, restating or settling something. The model names the one it changes, questions or restates, or none, and the two are joined. Extraction reads a few conversations at a time and can't know an earlier decision exists, so it calls most revisits new: then the model's answer gives the stance. Without this step, "switching back to Redis" and "use SQS for jobs" share no words, and "are we still sure about Postgres?" stays an open question; neither reopening is seen. A separate decision that only builds on an earlier one, like a caching layer for a service built before, is left apart (at most 300 new questions a run; the rest are asked on the next run);
- within a cluster, candidates are ordered by time.

**One cluster is one decision.** "Decisions made" counts clusters, never candidates.

## 5. Reopenings

Within a cluster, a later candidate counts as a **reopening** when it revisits, revises, reverses or questions the earlier decision, or decides it again. It must also come either:
- at least `--reopen-gap` days (default 14) after the decision as it last stood: when it was first made, last reopened, or last settled; or
- after a message that treated the matter as settled ("final call: …", or a restatement like "as we decided").

A question joined to a decision this way, one that doubts it still holds, counts as questioning it.

After a reopening, a restatement or a new decision on the subject settles it again; a question doesn't.

A restatement shortly after a decision, like "as we said yesterday", is not a reopening.

Each cluster records how many times it was reopened, and when. Two clusters in the same scope whose statements appear to contradict each other are flagged as a **potential conflict**. They are never merged, and you decide in review.

## 6. Execution evidence

For each decision and commitment, Sovittu looks for signs that it was carried out, in messages after the decision within a horizon (default 180 days). Code finds the candidates; the model judges each one; code counts.

**Candidates**, found by code:

- **In the same conversation:** later messages with a link to a pull request, merge request or issue (GitHub, GitLab, Bitbucket, Linear, Jira), a reply such as "shipped", "done" or "merged" ("not done yet" doesn't count), a contrary word such as "reverted", "rolled back" or "abandoned", or, on a commitment, a ✅ reaction.
- **Elsewhere:** the messages, pull requests and issues that best share the decision's rare words, ranked by BM25. A word that appears in more than 1% of all messages ("Slack", "dev", "prod") never counts, and in a long message the matching words must sit close together, so a long pull request that names the same tool once is not a candidate. A tool or system named in the decision counts when its full name appears.

**Verdicts**, by the model: it reads each decision with its candidates (the first line and the matching part of each, pseudonymized like everything else) and answers, for each, *done* (it shows the decision carried out), *reversed* (it says the decision was undone, abandoned or replaced, or the promised work won't happen) or *unrelated*, with a few words on why. Only *done* and *reversed* count. Answers are saved in `.sovittu/cache/evidence.json`, so a re-run asks only about new pairs. A candidate the model hasn't judged yet (after a merge in review, say) counts as nothing until the next audit.

Two signs need no model: a ✅ or ❌ reaction on a commitment's own message, and a later mention that the extraction step already read as reversing the decision.

From Slack alone Sovittu can't tell whether a linked pull request was merged; with `sovittu fetch`, the merge itself is a message the model can judge.

**Labels**, by the model from fixed lists, once per item and cached:

- **area**: engineering, product, design, research, marketing, sales, finance, people, legal-compliance or operations;
- **kind**: *change* (build, alter, remove or configure something), *plan* (a one-off or dated action, or a hold), *rule* (a standing rule from now on) or *choice* (direction, scope, priority, ownership, "won't do", "keep as is": nothing to carry out). A commitment is always a change or a plan;
- **proof**: where proof would show: GitHub, Linear, Notion or Slack when they were read, *elsewhere* with the tool named (a cloud console, an HR or payroll tool, a CRM, a CMS, a meeting), or *nowhere*;
- **real**: whether it is really a decision or commitment.
- **title** and **line**: the item said again in at most 4 words and 28 characters, and in at most 10 words and 64 characters, in its own words, for the small boxes of the story and explorer. An answer that doesn't fit is asked again with the reason, up to three times; after that the statement is shown. A reopening's own words get a line the same way, cached in `lines.json` by their text.

**Status**, by code, exactly one per item, in this order:

| Status | When |
|---|---|
| done | The model confirmed proof it was carried out |
| reversed | The model confirmed proof it was undone, dropped or replaced |
| not_decision | Labelled not really a decision or commitment |
| no_action | A decision that is a choice or a rule: nothing to carry out |
| outside | Proof would be elsewhere, or nowhere |
| too_early | Made less than 14 days before the end of the period, or due after it |
| not_found | Otherwise: proof was expected in what was read, and none was found |

Every share of follow-through is of the **checkable** items (done, reversed, not_found), never of all of them, and "no evidence" is never said of an item that couldn't have any. An item not labelled yet (a failed call) is counted from what was seen only.

## 7. Metrics

All numbers in the report are computed by plain code over the confirmed clusters, commitments and evidence states. The model finds and describes things; it never produces a number you see. See [The report](report.md) for each definition.

## 8. Review

`sovittu review` opens a local page (on `localhost`, never on the internet) listing every decision. For each one you can:
- **Confirm** it;
- **Merge** it with another cluster that's really the same decision;
- **Split** a cluster that mixes two decisions;
- **Reject** it as a non-decision.

The final report is built only from what you confirmed. Your choices are saved in `.sovittu/`, so a re-run keeps them.

## 9. Report and sharing

- **The private report** (`sovittu-report/index.html`, the explorer, and `story.html`) shows everything, with sources and names.
- **Shared images** come from the story's share box: pick the cards, and each is drawn as a PNG from a safe copy of the report, with no names, pseudonyms, channels or quotes.
