# The report

The report is two offline pages. `index.html`, the explorer, lists every decision, commitment, open question and shipped feature: search, filter by area, proof status, month or state (open, reopened, in a possible clash, past due, not reviewed), sort, and page through 20 at a time; each item opens with its messages. The filters are kept in the page's address. `story.html` tells the year in cards. The numbers below are the same in both; the explorer leads with the ones you act on, and each opens the items behind it.

Every number is computed by deterministic code. Until you've reviewed everything, it counts what the model found plus what you confirmed, never what you rejected; a banner says how many items aren't reviewed yet, and each of them is tagged *not reviewed*. Once nothing is left to review, it counts only what you confirmed. (`share.json` always counts only what you confirmed.) Click any number to see the decisions behind it, and any decision to see its messages.

Your review choices follow a decision across runs by the messages it was found in, not its wording, so a re-run that words it differently keeps your choice. A choice whose messages nothing in a new run matches is set aside in `review.json` (`orphaned`), counted nowhere, and `audit` says how many; it comes back if a later run finds those messages again.

All definitions apply to the period and channels you chose.

## 1. Decisions made

**The number of distinct decisions:** confirmed clusters of type decision.

A decision restated in several channels or several times counts once. The view also shows decisions per month, by the date each was first made.

## 2. Reopened most

**Reopened decisions:** decisions with at least one reopening.

**Reopenings:** the total number of reopenings across all decisions.

The list ranks subjects by number of reopenings, then by the time between the first decision and the last reopening. Each entry shows the timeline: first decided, each reopening, and the current state.

## 3. Oldest open decision

The decision with the earliest first date whose latest state is **open**. Open means one of:
- reopened, with no later message treating it as settled;
- flagged as a potential conflict and not resolved in review;
- marked as unsettled in review.

## 4. Commitments made

**The number of confirmed commitments**, with the share that has evidence of being fulfilled.

Commitments past their due date with no evidence are listed as **overdue, no evidence**. This is a prompt to check, never a finding that something was missed.

Debtors and creditors appear as names in the private report only. No view counts commitments by person.

## 5. Execution evidence

Every decision and commitment has exactly one status. It is set by code, from the evidence the model confirmed and three labels the model chose from fixed lists (see [How it works](how-it-works.md#6-execution-evidence)):

| Status | Meaning |
|---|---|
| Carried out | Proof it was carried out |
| Reversed or dropped | Proof it was undone, dropped or replaced |
| No proof found | Proof was expected in what was read, and none was found |
| Proof is outside what was read | Proof would be in a tool that wasn't read; the tool is named |
| Too early to tell | Made, or due, too close to the end of the period |
| Nothing to carry out | A choice (direction, scope, "won't do", "keep as is", ownership) or a standing rule |
| Not a decision | Not really a decision or commitment: reject it in review |

Only the first three are **checkable**. For decisions and commitments separately:

| Measure | Definition |
|---|---|
| Carried out | Count, and share of the checkable |
| Reversed or dropped | Count, and share of the checkable |
| No proof found | Count, and share of the checkable |
| The rest | Count of each other status, listed apart, never counted as "no evidence" |
| Median time to evidence | Median days from decision to first evidence, over items carried out |

These shares are never added together into a score.

## 6. Three to settle

The three **open** decisions most worth settling, ranked by:
1. number of reopenings (more first);
2. age since first decided (older first);
3. breadth: the number of channels it appeared in (more first).

Ties go in time order. Each entry shows the decision's full history so the team can settle it in one conversation.

## Decision debt

Decision debt (the story's card 10, and the explorer's *Still open*, *In a possible clash* and *Promises past due* numbers) counts decisions that are open or in potential conflict, plus commitments that are overdue with no evidence. Each is linked.

## What the report never contains

- Any count, score or ranking of people.
- Activity measures such as messages per person or response times.
- Any number produced by the model.
