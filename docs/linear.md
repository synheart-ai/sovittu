# Linear issues and projects

Decisions are often made in an issue's description and comments, and a completed issue or project is a sign a decision was carried out. `sovittu fetch --linear` reads both into the same zip as your Slack channels and GitHub repositories, so `audit` finds decisions in any of them.

## A key

Create a personal API key at *Linear → Settings → Account → Security & access → Personal API keys*, with **Read** permission only, and export it:

```bash
read -rs LINEAR_API_KEY && export LINEAR_API_KEY   # paste and press Enter; nothing is shown or saved in history
```

The key goes only to `https://api.linear.app`, in an `Authorization` header (an OAuth token, `lin_oauth_…`, as `Bearer <token>`; a personal API key bare, as Linear expects). It's never printed or stored. A redirect to any other host is refused. It sees what you see: the teams you belong to (and any private team you're in).

## Choosing teams

```bash
sovittu fetch                                   # pick channels, repositories, teams and pages with the arrow keys
sovittu fetch --linear ENG,SEC                  # by team key
sovittu fetch --linear 'E*'                     # a glob (archived teams included)
sovittu fetch --linear all                      # every team that isn't archived (archived teams are listed, and can be chosen by key)
sovittu fetch --channels all --linear all       # Slack and Linear into one zip
sovittu fetch --list                            # what the tokens can see
```

Team keys are not case sensitive.

## What is read

For each team, the issues updated in the period:

| Linear | Becomes |
|---|---|
| A team | A channel, shown as `Linear ENG` (named `linear.eng` in the zip); private if the team is |
| An issue | A conversation. Its opening post, by the issue's creator, is "Issue ENG-12: *title*" and the description |
| Comments | Replies, by their authors |
| Completed | A reply from Linear: "Completed issue ENG-12: *title* *link*" when the issue was completed in the period |
| Canceled | "Canceled issue ENG-12: *title*" when it was canceled in the period |
| Projects | One channel, `Linear projects` (`linear.projects`). Each project is a conversation: "Project: *name*" and its description, by its creator (or else its lead), and "Completed project: *name* *link*" when it was completed in the period |

Only the projects of the teams you chose (or of no team) are read. The projects channel is private if any project in it belongs to a private team.

Left out:

- **Integrations and apps.** Comments and projects made by an integration (a GitHub or Slack sync, a bot) are skipped. An issue with no human creator (imported, or made by an integration) loses only its opening post: its human comments and its Completed/Canceled events stay, each carrying the issue's title as subject.
- **Trashed issues.**
- **Images.** They become notes such as `[image: login error]` and aren't downloaded. Template comments (`<!-- … -->`) are dropped, and text over 4,000 characters is cut, as for GitHub.
- **Anything outside the period.** An issue opened before the period but discussed in it is shown through its title, so the comments still have their subject, also when `audit` reads a shorter period than you fetched. A message counts only inside the period, from the start of `--since` to the end of `--until`.
- **Everything else:** labels, estimates, cycles, documents, attachments and activity history.

## People

Every person in the workspace's directory (not apps) is written to the export's users.json, also when they wrote nothing, so their names are replaced wherever they are typed in the text. A person is matched to a Slack member by full name (two words or more, and only when exactly one Slack member has it), and by email first when the Slack data includes emails (a Slack export does; the API fetch with Sovittu's app doesn't request them); then they keep one pseudonym across Slack and Linear, and their Linear name and display name are recorded as handles of that member, so "Jon Smythe" is replaced even when Slack calls him "Jonathan Smith". Anyone else becomes a Linear-only person with their name and email known to Sovittu. `@mentions` of workspace members become ID markup when fetched, also inside code spans, so each is replaced by the person's pseudonym wherever it appears. If the workspace's user list can't be read, fetch goes on, says so, and mentions of people who wrote nothing aren't replaced: check `sovittu leaks --words` after the dry run.

## Rate limits

Linear limits requests and the complexity of each query. Issues and projects are read 50 at a time with cursors, oldest created first, so an issue edited while fetching isn't skipped (an issue seen twice is counted once). Each issue comes with its first 10 comments (50 issues cost about 2,300 of Linear's 10,000 complexity points), and an issue with more is asked again, 50 at a time, for the rest. If Linear says the limit was reached (HTTP 429, or `RATELIMITED` in its answer), Sovittu waits until the later of the request-limit and complexity-limit resets, up to 15 minutes; past that it stops without writing a zip and tells you when to run fetch again. Any other error in an answer stops that team rather than leaving out what failed; if one team of several fails, the others are still written, the failure is printed, and fetch exits with 1. It also exits with 1 when part of Linear was left out (a team or the projects).
