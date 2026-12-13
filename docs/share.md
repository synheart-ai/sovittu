# share.json and the report's data

Sovittu writes the year as data for anyone building a page, a deck or a story on top of it: `share.json` to post, and for the team, the report inside the explorer and story pages (and the agent export's `items.jsonl`).

| File | Written by | Who it's for | Holds |
|---|---|---|---|
| `sovittu-share/share.json` | `sovittu share` | Anyone: safe to post | Numbers, and the shipped features you approved one by one |
| `sovittu-report/index.html` | `sovittu audit`, `sovittu review` | Your team only (owner-only file) | The explorer: the same bundle and report as the story, plus every open question and everything shipped. Opens offline; it makes no network requests |
| `sovittu-report/story.html` | `sovittu audit`, `sovittu review` | Your team only (owner-only file) | The year-in-decisions story from `web/`, with the report inside it in the shape of `web/src/contract/report.ts`. Opens offline; it makes no network requests. Like the explorer, it counts items not reviewed yet (marked `reviewed: false`) until you've reviewed them |

`share.json` never holds a person's name or pseudonym, a quote, the wording of a decision, a channel, a repository or a link. Its only free text is the title and one-line summary of each feature you approved. From those, Sovittu takes out every part of every known person's name, the names in `.sovittu/names.txt` (list customers and partners there), links, emails, repository labels, the organization's and repositories' names, and ticket and pull request numbers. You see the result before you approve it, and an approval covers that exact wording.

Day-by-day numbers (`by_day`, `busiest_day`, `busiest_week`) are left out (`null`) when fewer than 3 people are behind them, so a small team's file can't be read as one person's activity log.

Every number is counted by code from what audit found; the model only finds decisions and groups pull requests into features. Decision numbers count only what you confirmed in `sovittu review`: before that, `decisions` is `null` and `not_reviewed` says how many are waiting.

## share.json

```jsonc
{
  "schema": "sovittu.share/2",
  "period": {"since": "2026-01-01", "until": "2026-12-08"},
  "not_reviewed": 0,                     // found items not yet confirmed or rejected
  "decisions": {                         // null until something is confirmed
    "total": 246,
    "by_source": {"slack": 201, "github": 45, "linear": 12, "notion": 3},
    "by_day": {"2026-03-10": 23, ...},   // decisions first made each day
    "by_month": {"2026-03": 41, ...},
    "busiest_day": {"date": "2026-03-10", "count": 23},  // null under 3 people
    "busiest_month": "2026-03",
    "quietest_full_month": "2026-08",    // only months wholly inside the period
    "most_active_weekday": "Tuesday",
    "acted_on": {"count": 172, "checkable": 230, "share": 0.748},  // carried out, of the decisions whose
                                         // proof could be checked (status done, reversed or not_found);
                                         // share is null when none could be
    "median_days_to_first_move": 6.0,    // null when no dated evidence
    "reopened": 16, "reopenings": 31, "still_open": 12,
    "commitments": 113, "commitments_kept": 64, "commitments_checkable": 90,
    "topics": [{"name": "pricing", "count": 41}, {"name": null, "count": 30}],  // top 5; null: name not approved
    "top_topic_share": 0.167,           // the biggest topic's share of decisions
    "top_topic_by_quarter": {"2026-Q1": "pricing", "2026-Q2": null},  // in time order; null under 3 people
    "on_repeat": {"topic": "pricing", "plays": 7, "tracks": 9},  // the topic reopened most
    "clashes": {"total": 23, "topics": 5, "three_way": 3, "open": 16, "settled": 7},
    "style": {"line": "Ships first, argues later.",
              "scores": {"pace": 9, "follow_through": 7, "revisits": 8, "breadth": 6, "open_questions": 3}}
  },
  "questions": {"open": 38, "raised": 112, "answered": 9},  // null when none confirmed
  "shipped": {                           // null when no repository was read
    "prs_merged": 3015,
    "repositories": 3,
    "features": 142,                     // everything the model grouped, shared or not
    "by_kind": {"feature": 61, "improvement": 44, "fix": 22, "infrastructure": 15},
    "by_day": {"2026-03-03": 14, ...},   // pull requests merged each day
    "by_month": {"2026-03": 301, ...},
    "features_by_month": {"2026-03": 17, ...},
    "busiest_month": "2026-03",
    "busiest_week": {"start": "2026-03-02", "prs": 88},  // Mondays; null under 3 people
    "longest_streak_weeks": 41,          // weeks in a row with at least one merge
    "projects_completed": 12,            // Linear projects completed in the period
    "issues_completed": 940,             // Linear issues completed in the period
    "highlights": [                      // only the features you approved, newest first
      {"title": "Dark mode", "summary": "Dark colours in the API docs and the app.",
       "kind": "feature", "month": "2026-04", "prs": 7}
    ]
  }
}
```

A completed Linear project is a feature by itself (no model needed); the model may join it with the pull requests that built it. Kinds: `feature` (new capability), `improvement` (an existing one made better), `fix` (a notable problem fixed), `infrastructure` (platform, operations, performance, security hardening). Routine work such as dependency bumps, CI and refactors counts in `prs_merged` but is never a feature.

Topic names are generic areas ("pricing", "hiring"), but a name says what the team worked on, so each one is shared only if you tick it in `sovittu share` (or pass `--features topic:pricing`). Otherwise the count is there and the name is `null`.

## How the story is counted

All from confirmed items, by code ([insights.py](../src/sovittu/analysis/insights.py)):

- **Topics.** Extraction labels each item with a short topic; one model call folds the labels into at most 8 themes, and labels it leaves out go under "other". A decision's topic is the one most of its mentions carry.
- **On repeat.** The topic whose decisions were reopened most. Plays are reopenings; tracks are each decision and each reopening in that topic, in time order.
- **Clashes.** Confirmed decisions that may contradict each other (the model is asked about borderline pairs during audit), joined into groups. Three or more decisions make a three-way clash. A clash is settled when every side is marked settled in review.
- **Open questions.** Confirmed questions about direction with no confirmed decision on the same subject since they were last asked. Marking one answered or still open in review overrides that. `raised` counts each time one was asked.
- **Decision of the year.** Among decisions with evidence they were carried out, the highest score of 2 × places it was discussed + reopenings + ½ × mentions, + 1 if a pull request or issue was linked; earliest wins a tie (the story only). Its first move is its first sign of being carried out, never a revert.
- **Style.** Five scores from 1 to 10 on fixed scales, so two teams' scores mean the same: pace (decisions a week; 10 a week or more is 10), follow-through (share of decisions with evidence), revisits (share reopened; a fifth is 10), breadth (themes covered, out of 8), open questions (one per four decisions is 10). Halves round up. The line is picked by fixed rules from the scores.
- **Three calls.** The open questions, open clashes and open decisions most worth settling first: asked most, bigger, reopened more, older first (the explorer and story only).

## The team's data

For the team, with names: the report inside `index.html` and `story.html`, in the shape of `web/src/contract/report.ts` (every decision, commitment, question, clash and shipped feature, with sources), or `sovittu export`'s `items.jsonl` for agents and scripts.

Feature IDs (`F-…`) stay the same between runs as long as the same pull requests make the feature. The wording can change when the model is asked again; an approval is for the wording you saw, so `sovittu share --features approved` leaves out a feature whose wording changed until you approve it again.

## Which file feeds what

| A story about… | From |
|---|---|
| How many decisions, and where they were made | `decisions.total`, `decisions.by_source` |
| The year's rhythm: a heatmap, the busiest day, weekday and month | `decisions.by_day` and the `busiest_*` keys; `shipped.by_day` for merges |
| Talk turned into action | `decisions.acted_on`, `decisions.median_days_to_first_move` |
| What came back | `decisions.reopened`, `decisions.reopenings`, `decisions.still_open` |
| What the team shipped | `shipped.features`, `shipped.by_kind`, `shipped.highlights` |
| How hard the team shipped | `shipped.prs_merged`, `shipped.busiest_week`, `shipped.longest_streak_weeks` |
| What filled the year, what came back | `decisions.topics`, `top_topic_by_quarter`, `on_repeat` (names only if approved) |
| Clashes and open questions, as numbers | `decisions.clashes`, `questions` |
| How the team decides | `decisions.style` |
| Named decisions, people, the decision of the year, clashes and questions by name, three calls | The explorer and story only: never in a public post |
