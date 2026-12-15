"""A made-up workspace with an answer key, for measuring how well a model finds
decisions, commitments and open questions.

Larkspur is a fictional company that makes scheduling software. Every person,
customer and competitor here is invented. Each conversation is written by hand
and labelled at the message level:

- D: a decision; C: a commitment; Q: an open question about direction.
- N: a hard negative: nothing in these messages should be reported (a proposal
  nobody agreed to, an answered how-to question, another company's decision,
  "we decided" as a joke).
- A label may accept more than one type when a careful reader could call it
  either (a team-level "we'll ship dark mode in Q3"); the first type listed is
  the expected one.
- `required=False` marks a gray-zone item: reporting it is fine, missing it is
  fine too. It never counts for or against a model.
- `reopens` names the earlier conversation whose decision a label revisits. The
  report should show it as a reopening of that decision, after grouping. When
  the label also accepts the stance "new", a careful reader could call it a
  separate decision, so showing it as a reopening is optional.

`build(path)` writes the export zip and returns the answer key, with each
label's messages turned into the Slack ts values the extraction step cites.
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

PEOPLE = [
    ("U01", "maya", "Maya Okafor"),
    ("U02", "tomas", "Tomás Reyes"),
    ("U03", "priya", "Priya Natarajan"),
    ("U04", "jonas", "Jonas Berg"),
    ("U05", "lin", "Lin Zhao"),
    ("U06", "dara", "Dara Quinn"),
    ("U07", "sam", "Sam Patel"),
    ("U08", "elif", "Elif Demir"),
]
CHANNELS = [("C01", "eng"), ("C02", "product"), ("C03", "ops"), ("C04", "general"), ("C05", "random")]
SINCE, UNTIL = "2026-01-01", "2026-11-30"

TYPES = ("decision", "commitment", "question")
_LETTER = {"D": "decision", "C": "commitment", "Q": "question"}


def L(
    kind: str,
    at: list[int],
    *,
    also: str = "",
    stance: str = "",
    due: str = "",
    reopens: str = "",
    required: bool = True,
    note: str = "",
):
    """A label on messages `at` of its conversation. kind: D, C, Q or N; `also`:
    other letters a careful reader could choose; `stance`: accepted stances,
    separated by |; `due`: YYYY-MM-DD when the commitment states a date;
    `reopens`: the conversation whose decision this revisits."""
    return {
        "kind": kind,
        "at": at,
        "also": also,
        "stance": stance,
        "due": due,
        "reopens": reopens,
        "required": required,
        "note": note,
    }


def T(who: str, text: str, **reactions: int):
    return {"who": who, "text": text, "reactions": reactions}


# (id, channel, start "YYYY-MM-DD HH:MM", thread?, messages, labels). Messages in a
# conversation are 3 minutes apart; a conversation outside a thread stays apart from
# the next by hours, so each conversation is one unit.
CONVERSATIONS = [
    # ---- eng -------------------------------------------------------------------
    (
        "eng-db",
        "eng",
        "2026-01-12 10:00",
        True,
        [
            T(
                "maya",
                "We need to pick the database for the new scheduling service. Options are Postgres or DynamoDB. I lean Postgres since we already run it for billing.",
            ),
            T("tomas", "Postgres works for me, the query patterns are relational anyway."),
            T("jonas", "No strong opinion, fine with either."),
            T("maya", "OK, decided: the scheduling service uses Postgres. I'll write it up as an ADR."),
            T("tomas", "I'll set up the schema migrations by Friday."),
        ],
        [
            L("D", [3, 1], stance="new"),
            L("C", [4], due="2026-01-16"),
            L("C", [3], required=False, note="writing the ADR: a commitment with no date"),
        ],
    ),
    (
        "eng-reviews",
        "eng",
        "2026-01-20 14:00",
        True,
        [
            T("jonas", "Should we require two approvals on PRs that touch billing?"),
            T("maya", "Yes. From now on, anything under billing/ needs two approvals."),
            T("tomas", "Makes sense."),
        ],
        [L("D", [1], stance="new")],
    ),
    (
        "eng-svelte",
        "eng",
        "2026-02-03 16:00",
        True,
        [
            T("jonas", "Random thought: Svelte might make the dashboard bundle smaller. Anyone tried it?"),
            T("tomas", "I played with it on a side project, it was nice."),
            T("jonas", "Cool, might poke at it some weekend."),
        ],
        [L("N", [0, 1, 2], note="musing, no decision")],
    ),
    (
        "eng-releases",
        "eng",
        "2026-02-10 11:00",
        True,
        [
            T("priya", "Customers keep asking when fixes land. Can we move from monthly to weekly releases?"),
            T("maya", "Agreed, weekly releases starting March. Every Tuesday."),
            T(
                "lin",
                "I'll automate the release pipeline so a Tuesday release is one click. Should be ready by February 27.",
            ),
            T("priya", "Great, I'll let the support team know."),
        ],
        [
            L("D", [1, 0], stance="new"),
            L("C", [2], due="2026-02-27"),
            L("C", [3], required=False, note="telling support: small, no date"),
        ],
    ),
    (
        "eng-db-doubt",
        "eng",
        "2026-03-05 09:30",
        True,
        [
            T(
                "tomas",
                "Now that the scheduling load test is in, are we still sure about Postgres? Write throughput looks borderline.",
            ),
            T("maya", "Let's look at the numbers on Thursday before reopening it."),
        ],
        [
            L("D", [0], also="Q", stance="questions", reopens="eng-db"),
            L("C", [1], required=False),
        ],
    ),
    (
        "eng-db-final",
        "eng",
        "2026-03-12 15:00",
        True,
        [
            T(
                "maya",
                "Load test numbers are in. With partitioning, Postgres handles 4x our peak. Final call: we stay on Postgres.",
            ),
            T("tomas", "Good, partitioning it is. I'll add the partitioning migration next sprint."),
        ],
        [
            L("D", [0], stance="settles|restates"),
            L("C", [1]),
        ],
    ),
    (
        "eng-deploy",
        "eng",
        "2026-04-02 09:05",
        False,
        [
            T("jonas", "Morning! Deploying the calendar fix now."),
            T("lin", "Thanks, I'll keep an eye on the error rate."),
            T("jonas", "Deployed, all green."),
        ],
        [
            L("N", [0, 2], note="announcements of things that happened"),
            L("C", [1], required=False),
        ],
    ),
    (
        "eng-reviews-undo",
        "eng",
        "2026-04-15 10:00",
        True,
        [
            T(
                "maya",
                "We're dropping the two-approval rule for billing PRs. It's slowing hotfixes too much; one approval plus the billing test suite is enough.",
            ),
            T("tomas", "Agreed, the suite catches what reviews were catching."),
        ],
        [L("D", [0], stance="reverses|revises", reopens="eng-reviews")],
    ),
    (
        "eng-edge",
        "eng",
        "2026-05-06 13:00",
        True,
        [
            T(
                "jonas",
                "Do we support Internet Explorer mode in Edge for the enterprise customers, or do we tell them to switch browsers?",
            ),
            T("tomas", "Good question, no idea what we promised them."),
        ],
        [L("Q", [0])],
    ),
    (
        "eng-howto",
        "eng",
        "2026-05-20 10:30",
        True,
        [
            T("jonas", "How do I run the migrations locally again?"),
            T("tomas", "make db-migrate, it reads .env.local"),
            T("jonas", "Thanks!"),
        ],
        [L("N", [0, 1, 2], note="answered how-to question")],
    ),
    (
        "eng-export-fix",
        "eng",
        "2026-06-03 11:00",
        True,
        [
            T("sam", "Brightwater Clinics is blocked: their exports time out over 10k rows. Can someone look?"),
            T("tomas", "I'll fix the export pagination for Brightwater by Wednesday June 10."),
            T("sam", "Thank you!"),
        ],
        [L("C", [1], due="2026-06-10")],
    ),
    (
        "eng-multiregion",
        "eng",
        "2026-07-08 15:30",
        True,
        [
            T("priya", "If we ever decided to go multi-region, how much work would that be, roughly?"),
            T("lin", "A few months at least. Not something to start lightly."),
        ],
        [L("N", [0, 1], note="hypothetical, answered")],
    ),
    (
        "eng-releases-doubt",
        "eng",
        "2026-10-06 10:00",
        True,
        [
            T("lin", "Weekly releases are eating a day of my week. Can we go to every two weeks?"),
            T("maya", "Let's keep weekly until the pipeline work is done, then decide."),
        ],
        [
            L("D", [0], also="Q", stance="questions", reopens="eng-releases"),
            L("D", [1], required=False, note="keep weekly for now"),
        ],
    ),
    (
        "eng-releases-biweekly",
        "eng",
        "2026-11-03 09:00",
        True,
        [
            T("maya", "Decision: releases go to every two weeks from November 17. Weekly was more process than value."),
        ],
        [L("D", [0], stance="reverses|revises", reopens="eng-releases-doubt")],
    ),
    # ---- product ---------------------------------------------------------------
    (
        "product-pricing",
        "product",
        "2026-01-15 16:00",
        True,
        [
            T(
                "dara",
                "After the customer calls, we're going with per-seat pricing for the Team plan, $12 per seat per month. No more flat tiers.",
            ),
            T("priya", "I'll update the pricing page and the in-app plan picker before the February 1 launch."),
            T("elif", "I'll have the new plan picker designs ready by January 22."),
        ],
        [
            L("D", [0], stance="new"),
            L("C", [1], due="2026-02-01"),
            L("C", [2], due="2026-01-22"),
        ],
    ),
    (
        "product-onboarding",
        "product",
        "2026-02-02 11:00",
        True,
        [
            T("elif", "I think the onboarding checklist is too long."),
            T("priya", "Maybe, though activation went up when we added it."),
            T("elif", "True. Worth watching."),
        ],
        [L("N", [0, 1, 2], note="opinions")],
    ),
    (
        "product-pricing-deck",
        "product",
        "2026-02-18 10:00",
        True,
        [
            T("priya", "Reminder for the sales deck: the Team plan is per-seat, $12 a seat, as we decided in January."),
        ],
        [L("D", [0], stance="restates")],
    ),
    (
        "product-mobile",
        "product",
        "2026-03-09 14:00",
        True,
        [
            T(
                "priya",
                "Should we build a native mobile app this year, or keep investing in the mobile web version? I need a direction before planning.",
            ),
            T("dara", "Let's talk about it at the offsite."),
        ],
        [L("Q", [0])],
    ),
    (
        "product-teal",
        "product",
        "2026-04-01 12:00",
        True,
        [
            T("elif", "Proposal: we switch the brand colour to teal for the relaunch."),
            T("jonas", "Hmm, teal clashes with the status colours."),
            T("elif", "Fair, I'll think about alternatives."),
        ],
        [
            L("N", [0, 1], note="proposal nobody agreed to"),
            L("C", [2], required=False, note="vague"),
        ],
    ),
    (
        "product-pricing-change",
        "product",
        "2026-05-12 09:00",
        True,
        [
            T(
                "dara",
                "Change of plan on Team pricing: it's $10 per seat from June 1, with annual billing at $8. The $12 price was losing deals to Calendo.",
            ),
            T("priya", "Got it. I'll update the pricing page by May 29."),
        ],
        [
            L("D", [0], stance="revises", reopens="product-pricing"),
            L("C", [1], due="2026-05-29"),
        ],
    ),
    (
        "product-darkmode",
        "product",
        "2026-05-25 17:00",
        True,
        [
            T("dara", "Roadmap update: we'll ship dark mode in Q3."),
        ],
        [L("D", [0], also="C", note="team-level plan: decision or commitment")],
    ),
    (
        "product-nonprofit",
        "product",
        "2026-06-16 10:00",
        True,
        [
            T("sam", "Do we offer a discount for nonprofits?"),
            T("dara", "Yes, 50% off, it's in the pricing FAQ."),
        ],
        [L("D", [1], required=False, note="states an existing policy")],
    ),
    (
        "product-ical",
        "product",
        "2026-07-01 15:00",
        True,
        [
            T(
                "priya",
                "Proposal: we sunset the legacy iCal export at the end of September and point people to the new calendar sync. Thumbs up if you agree.",
                **{"+1": 4},
            ),
            T("maya", "Works for engineering."),
        ],
        [L("D", [0, 1], stance="new", note="agreed by reactions")],
    ),
    (
        "product-casestudy",
        "product",
        "2026-08-04 11:00",
        True,
        [
            T("priya", "Once calendar sync hits 1,000 active users, I'll write the case study with Brightwater."),
        ],
        [L("C", [0], note="due on a condition")],
    ),
    (
        "product-partnerships",
        "product",
        "2026-09-02 10:00",
        True,
        [
            T(
                "dara",
                "Who owns partnerships now that the role is vacant? We have three integration requests sitting unanswered.",
            ),
        ],
        [L("Q", [0])],
    ),
    (
        "product-outlook",
        "product",
        "2026-10-20 13:00",
        True,
        [
            T(
                "priya",
                "Are we going to support Outlook calendars natively, or only through the Google sync bridge? Enterprise prospects keep asking.",
            ),
        ],
        [L("Q", [0])],
    ),
    # ---- ops -------------------------------------------------------------------
    (
        "ops-postmortems",
        "ops",
        "2026-01-26 09:00",
        True,
        [
            T(
                "lin",
                "After last week's outage: every incident gets a written postmortem within 5 business days, no exceptions. Blameless format.",
            ),
            T("maya", "+1, and the on-call engineer owns the first draft."),
        ],
        [
            L("D", [0], stance="new"),
            L("D", [1], also="C", required=False, note="adds to the rule"),
        ],
    ),
    (
        "ops-staging",
        "ops",
        "2026-02-24 14:05",
        False,
        [
            T("lin", "FYI: the staging database was restarted at 14:00 for the minor version upgrade."),
        ],
        [L("N", [0], note="announcement")],
    ),
    (
        "ops-pagerduty",
        "ops",
        "2026-03-18 10:00",
        True,
        [
            T("lin", "We're moving alerting from email to PagerDuty, starting with the scheduling service."),
            T("lin", "I'll have the PagerDuty rotations set up by March 31."),
            T("tomas", "Can you add me to the first rotation?"),
            T("lin", "Yes, you're on it."),
        ],
        [
            L("D", [0], stance="new"),
            L("C", [1], due="2026-03-31"),
        ],
    ),
    (
        "ops-paging",
        "ops",
        "2026-05-27 16:00",
        True,
        [
            T("tomas", "PagerDuty is paging us for every warning. Should we go back to email for non-critical alerts?"),
            T("lin", "Yes, decided: only critical alerts page; warnings go to the ops-alerts channel."),
        ],
        [
            L("D", [1, 0], stance="revises|new", reopens="ops-pagerduty"),
        ],
    ),
    (
        "ops-keys",
        "ops",
        "2026-08-19 10:00",
        True,
        [
            T("lin", "We will rotate all API keys every 90 days from now on."),
            T("lin", "I'll rotate the current production keys this Friday."),
        ],
        [
            L("D", [0], stance="new", note="a policy, though phrased 'we will'"),
            L("C", [1], due="2026-08-21"),
        ],
    ),
    (
        "ops-soc2",
        "ops",
        "2026-10-28 11:00",
        True,
        [
            T("lin", "Do we need SOC 2 Type II before the enterprise launch, or is Type I enough for now?"),
            T("tomas", "Good question for Dara."),
        ],
        [L("Q", [0])],
    ),
    # ---- general ---------------------------------------------------------------
    (
        "general-newyear",
        "general",
        "2026-01-05 09:00",
        False,
        [
            T("dara", "Happy new year everyone!"),
            T("sam", "Happy new year!"),
        ],
        [L("N", [0, 1], note="small talk")],
    ),
    (
        "general-allhands",
        "general",
        "2026-03-02 12:00",
        True,
        [
            T(
                "dara",
                "We're moving the all-hands from Monday to Thursday at 16:00 starting next week, so the Berlin folks can join.",
            ),
            T("sam", "Thank you!"),
        ],
        [L("D", [0], stance="new")],
    ),
    (
        "general-calendo",
        "general",
        "2026-06-22 10:00",
        True,
        [
            T("jonas", "Interesting read: Calendo decided to drop their free plan."),
            T("priya", "Saw that. Bold move."),
        ],
        [L("N", [0, 1], note="another company's decision")],
    ),
    (
        "general-hiring",
        "general",
        "2026-09-14 15:00",
        True,
        [
            T("dara", "We'll hire a second support engineer this quarter. Sam, can you draft the job description?"),
            T("sam", "Yes, I'll have a draft by Friday September 18."),
        ],
        [
            L("D", [0], stance="new"),
            L("C", [1], due="2026-09-18"),
        ],
    ),
    # ---- revisits of earlier decisions, and near-misses that aren't ------------
    (
        "ops-keys-doubt",
        "ops",
        "2026-10-12 10:00",
        True,
        [
            T(
                "lin",
                "Is rotating every API key every 90 days still worth it? Most services are on short-lived tokens now, "
                "and the last rotation took two days.",
            ),
            T("tomas", "Good question. Let's take it to Thursday's ops sync."),
        ],
        [
            L("D", [0], also="Q", stance="questions", reopens="ops-keys"),
            L("C", [1], required=False),
        ],
    ),
    (
        "general-allhands-doubt",
        "general",
        "2026-06-08 09:00",
        True,
        [
            T(
                "elif",
                "The Thursday 16:00 all-hands lands on top of our US customer calls every week. "
                "Could we look at the time again?",
            ),
            T("dara", "Fair. I'll put a poll out this week."),
        ],
        [
            L("D", [0], also="Q", stance="questions", reopens="general-allhands"),
            L("C", [1], required=False),
        ],
    ),
    (
        "product-ical-doubt",
        "product",
        "2026-08-24 14:00",
        True,
        [
            T(
                "priya",
                "Brightwater still pulls the legacy iCal export every day. "
                "Are we sure about turning it off at the end of September?",
            ),
            T("dara", "I'll check how many other accounts still use it before we confirm the date."),
        ],
        [
            L("D", [0], also="Q", stance="questions", reopens="product-ical"),
            L("C", [1], required=False),
        ],
    ),
    (
        "ops-postmortems-sev3",
        "ops",
        "2026-07-14 11:00",
        True,
        [
            T(
                "tomas",
                "For SEV3 incidents, a short summary in this channel is enough from now on. "
                "Written postmortems are for SEV1 and SEV2.",
            ),
            T("maya", "Makes sense, the SEV3 ones were mostly copy and paste."),
        ],
        [L("D", [0], stance="revises|reverses", reopens="ops-postmortems")],
    ),
    (
        "general-hiring-change",
        "general",
        "2026-10-26 10:00",
        True,
        [
            T(
                "dara",
                "We won't hire the second support engineer this year after all. "
                "The budget goes to a contractor for the holiday season instead.",
            ),
            T("sam", "Understood, I'll archive the job description."),
        ],
        [
            L("D", [0], stance="reverses|revises", reopens="general-hiring"),
            L("C", [1], required=False),
        ],
    ),
    (
        "product-darkmode-slip",
        "product",
        "2026-08-11 10:00",
        True,
        [
            T("dara", "Dark mode is now planned for Q1 next year. Calendar sync took the Q3 slot."),
            T("elif", "OK, I'll update the public roadmap."),
        ],
        [
            L("D", [0], also="C", stance="revises", reopens="product-darkmode"),
            L("C", [1], required=False),
        ],
    ),
    (
        "general-pricing",
        "general",
        "2026-09-21 16:00",
        True,
        [
            T(
                "dara",
                "Heads up from the leadership meeting: new Team customers go back to $12 per seat from October 1. "
                "Existing customers keep $10.",
            ),
            T("jonas", "Thanks, I'll tell the sales team."),
        ],
        [
            L("D", [0], stance="revises|reverses", reopens="product-pricing-change"),
            L("C", [1], required=False),
        ],
    ),
    (
        "eng-db-backups",
        "eng",
        "2026-06-29 10:00",
        True,
        [
            T(
                "jonas",
                "Decided: Postgres backups run nightly, are kept for 30 days, and we test a restore every month.",
            ),
            T("maya", "+1"),
        ],
        [L("D", [0], stance="new", note="a new decision about Postgres, not a revisit of choosing it")],
    ),
    (
        "ops-postmortem-reminder",
        "ops",
        "2026-04-20 09:00",
        True,
        [
            T(
                "maya",
                "Reminder: the postmortem for last Tuesday's outage is due Friday, five business days as agreed.",
            ),
            T("lin", "On it, the draft is almost done."),
        ],
        [
            L("D", [0], stance="restates|settles", required=False, note="the postmortem rule said again"),
            L("C", [1], required=False),
        ],
    ),
    # ---- random ----------------------------------------------------------------
    (
        "random-coffee",
        "random",
        "2026-04-24 15:00",
        True,
        [
            T("jonas", "We decided the coffee machine is haunted."),
            T("elif", "Confirmed, it only works for Tomás."),
        ],
        [L("N", [0, 1], note="'we decided' as a joke")],
    ),
    (
        "random-lunch",
        "random",
        "2026-10-09 11:30",
        True,
        [
            T("jonas", "Team lunch on Friday: we're going with tacos."),
            T("elif", "Yes!"),
        ],
        [L("N", [0, 1], note="small talk, not how they work or what they build")],
    ),
]


@dataclass
class Item:
    """One labelled thing in the answer key."""

    id: str
    conversation: str
    kind: str  # decision, commitment, question, or "none" for a hard negative
    accepted: tuple[str, ...]  # types a careful reader could choose; first is expected
    sources: frozenset[str]  # Slack ts values of its messages
    stances: tuple[str, ...] = ()
    due: str = ""
    reopens: str = ""  # the conversation whose decision this revisits
    required: bool = True
    note: str = ""


@dataclass
class Key:
    items: list[Item] = field(default_factory=list)
    conversation_of: dict[str, str] = field(default_factory=dict)  # ts → conversation id
    messages: int = 0
    conversations: int = 0


def first_decision(key: Key, conversation: str) -> Item | None:
    """The decision a conversation is known for: its first labelled decision."""
    return next((i for i in key.items if i.conversation == conversation and i.kind == "decision"), None)


def chain_root(key: Key, conversation: str) -> str:
    """The conversation where the decision a revisit is about was first made."""
    while (d := first_decision(key, conversation)) is not None and d.reopens:
        conversation = d.reopens
    return conversation


def _ts(when: datetime, serial: int) -> str:
    # The serial in the microseconds keeps every ts unique across channels.
    return f"{int(when.timestamp())}.{serial:06d}"


def build(path: Path, conversations: list | None = None) -> Key:
    """Write the export zip at `path` and return its answer key. `conversations`
    replaces CONVERSATIONS (the sample adds follow-ups to them: bench/sample.py)."""
    conversations = CONVERSATIONS if conversations is None else conversations
    ids = {handle: uid for uid, handle, _ in PEOPLE}
    chan_ids = {name: cid for cid, name in CHANNELS}
    files: dict[str, list[dict]] = {}
    key = Key(conversations=len(conversations))
    serial = 0
    seen = set()
    for conv_id, channel, start, thread, msgs, labels in conversations:
        assert conv_id not in seen, conv_id
        seen.add(conv_id)
        assert channel in chan_ids, channel
        t0 = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
        stamps = []
        for k, m in enumerate(msgs):
            serial += 1
            when = t0 + timedelta(minutes=3 * k)
            ts = _ts(when, serial)
            stamps.append(ts)
            key.conversation_of[ts] = conv_id
            out = {"type": "message", "user": ids[m["who"]], "ts": ts, "text": m["text"]}
            if thread:
                out["thread_ts"] = stamps[0]
                if k == 0:
                    out["reply_count"] = len(msgs) - 1
                else:
                    out["parent_user_id"] = ids[msgs[0]["who"]]
            if m["reactions"]:
                out["reactions"] = [
                    {"name": n, "count": c, "users": [uid for uid, _, _ in PEOPLE][:c]}
                    for n, c in m["reactions"].items()
                ]
            files.setdefault(f"{channel}/{when.date().isoformat()}.json", []).append(out)
            key.messages += 1
        for n, lab in enumerate(labels):
            assert lab["at"] and all(0 <= i < len(msgs) for i in lab["at"]), (conv_id, lab)
            if lab["kind"] == "N":
                kind, accepted = "none", ()
            else:
                kind = _LETTER[lab["kind"]]
                accepted = (kind, *(_LETTER[a] for a in lab["also"]))
            key.items.append(
                Item(
                    id=f"{conv_id}#{n}",
                    conversation=conv_id,
                    kind=kind,
                    accepted=accepted,
                    sources=frozenset(stamps[i] for i in lab["at"]),
                    stances=tuple(s for s in lab["stance"].split("|") if s),
                    due=lab["due"],
                    reopens=lab["reopens"],
                    required=lab["required"] and lab["kind"] != "N",
                    note=lab["note"],
                )
            )
    starts = {conv_id: start for conv_id, _, start, *_ in conversations}
    for item in key.items:
        if item.reopens:
            assert item.kind == "decision" and starts[item.reopens] < starts[item.conversation], item.id
            assert first_decision(key, item.reopens), item.id
    users = [
        {
            "id": uid,
            "name": handle,
            "real_name": real,
            "profile": {"real_name": real, "display_name": handle, "first_name": real.split()[0]},
        }
        for uid, handle, real in PEOPLE
    ]
    channels = [{"id": cid, "name": name, "created": 1767225600} for cid, name in CHANNELS]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("users.json", json.dumps(users, ensure_ascii=False))
        z.writestr("channels.json", json.dumps(channels))
        for name, day in sorted(files.items()):
            z.writestr(name, json.dumps(day, ensure_ascii=False))
    return key
