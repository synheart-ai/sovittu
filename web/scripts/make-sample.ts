// Builds fixtures/sample-report.json: a made-up workspace for demos and development,
// with every metric computed the way docs/report.md defines it.
// Run: node scripts/make-sample.ts

import { writeFileSync } from "node:fs";
import type {
  Commitment,
  Decision,
  Evidence,
  EvidenceBreakdown,
  IsoDate,
  Metrics,
  PotentialConflict,
  Reopening,
  Report,
} from "../src/contract/report.ts";

const YEAR = 2026;
const SINCE = "2026-01-01";
const UNTIL = "2026-12-04";
const CHANNELS = ["eng", "product", "general", "leadership"];

// Deterministic random numbers, so the file is the same on every run.
let seed = 20261204;
const rnd = () => {
  seed = (seed * 1664525 + 1013904223) % 4294967296;
  return seed / 4294967296;
};
const pick = <T>(xs: readonly T[]) => xs[Math.floor(rnd() * xs.length)];

const iso = (d: Date): IsoDate => d.toISOString().slice(0, 10);
const day = (s: IsoDate) => new Date(s + "T12:00:00Z");
const addDays = (s: IsoDate, n: number) => iso(new Date(day(s).getTime() + n * 86400000));
const daysBetween = (a: IsoDate, b: IsoDate) => Math.round((day(b).getTime() - day(a).getTime()) / 86400000);
const isWeekday = (s: IsoDate) => {
  const wd = day(s).getUTCDay();
  return wd !== 0 && wd !== 6;
};
let tsN = 0;
const ts = (s: IsoDate) => `${Math.floor(day(s).getTime() / 1000)}.${String(++tsN).padStart(6, "0")}`;
const src = (channel: string, date: IsoDate, excerpt?: string) => ({ channel, ts: ts(date), ...(excerpt ? { excerpt } : {}) });

// ---------------------------------------------------------------- messages

// Made-up people and words, written the way an audit saves them: "Name: message".
// People are picked in turn, not with `rnd`, so the messages change no date or number.
const PEOPLE = ["Maya Chen", "Jonas Weber", "Priya Raman", "Tom Okafor", "Lea Novak", "Sam Ortiz", "Nadia Haddad", "Erik Lund"];
let turn = 0;
const said = (text: string) => `${PEOPLE[(turn++ * 3) % PEOPLE.length]}: ${text}`;
const OPENERS = ["Let’s go with this:", "Decided:", "Final call:", "From now on:", "We agreed:"];
const REPLIES = ["Agreed.", "Works for me :+1:", "Sounds good.", "I’ll write it up.", "Yes, let’s do it."];
const ASKED: Record<string, string> = { Revisited: "Can we look at this again?", Changed: "I think this needs a change.", Questioned: "Does this still hold?", Reversed: "I’d turn this around." };
/** A short answer from someone else, a few minutes later. */
const reply = (to: { channel: string; ts: string }, text: string) => ({ channel: to.channel, ts: (Number(to.ts) + 240).toFixed(6), excerpt: said(text) });
/** How the proof showed up: GitHub's own post, or a person saying so. */
const proof = (kind: string, label: string, what: string) => {
  const num = label.match(/#(\d+)/)?.[1];
  if (kind === "pull_request") return `GitHub: Merged pull request #${num}: ${what}`;
  if (kind === "issue") return `GitHub: Closed issue #${num} as completed: ${what}`;
  return said(kind === "deploy" ? "Deployed to production :rocket:" : label.includes("done") ? "Done :white_check_mark:" : "Shipped :white_check_mark:");
};

// ---------------------------------------------------------------- decisions

// Scope -> [main channel, decisions]. 141 in all.
const POOL: Record<string, [string, string[]]> = {
  Pricing: ["leadership", [
    "Freeze the pricing page until Q2", "Seat price stays flat for teams under 50", "Drop the free trial to 14 days",
    "Show yearly prices first on the site", "No custom discounts above 20%", "Price the API add-on per call",
    "Move the Team plan to $12 a seat", "Keep the free tier for open-source projects", "Charge for extra workspaces", "Raise the Enterprise floor to $30k", "Grandfather 2025 customers for a year",
    "Publish a pricing FAQ for sales", "Annual invoices only for Enterprise", "No usage caps on the Team plan",
    "Add a nonprofit discount", "Price reviews happen twice a year", "Remove the Starter plan",
    "Startup credits through partners only", "Show prices in EUR and GBP", "One price page for all regions",
    "Sales can extend trials by 7 days", "No lifetime deals", "Volume discount starts at 200 seats",
    "Bill seats monthly, true-up yearly", "Charge for premium support",
  ]],
  Platform: ["eng", [
    "Postgres over Mongo for events", "Kill feature flags older than 90 days", "Move CI to self-hosted runners",
    "One logging library across services", "Deploy on Tuesdays and Thursdays only", "Rewrite the sync worker in Go",
    "Drop Node 18 support", "Adopt OpenTelemetry for tracing", "Use Terraform for all new infra",
    "Cap API payloads at 5 MB", "Cache search results for 60 seconds", "Shard the events table by month",
    "Retire the v1 API in Q3", "Run load tests before each release", "Pin dependency versions in all repos",
    "Move secrets to the vault", "Nightly backups kept for 35 days", "Use feature branches, no long-lived forks",
    "Blue-green deploys for the API", "Separate read replica for reports", "Error budget of 99.9% for the API",
    "Daily dependency updates", "Kill the cron server",
  ]],
  Roadmap: ["product", [
    "Sunset the Android beta", "Rewrite the onboarding flow", "Ship the Slack app before Teams",
    "No new integrations in Q3", "Dark mode in the August release", "Search before AI summaries",
    "Public changelog every two weeks", "Pause the desktop app", "Templates gallery in Q2",
    "Usage dashboard for admins", "Bulk import from CSV", "Mobile offline mode is out of scope",
    "Comments before reactions", "Weekly digest email", "Ship audit logs for Enterprise",
    "Roadmap reviews every six weeks", "Beta program capped at 30 teams", "Kill the legacy editor",
    "Calendar sync in Q4", "API rate limits shown in the UI", "Read-only share links",
  ]],
  Hiring: ["leadership", [
    "Hire 2 SREs in Q2", "Freeze hiring for support until July", "Paid take-home tasks only",
    "Every loop has a cross-team interviewer", "Hire the first designer in Montréal", "Contractors for the mobile app",
    "Two-week offer deadline", "Publish salary bands in job posts", "Interns start in May",
    "No hiring for roles without a written brief", "Head of Sales search in Q3", "Referral bonus to $3k",
    "Remote within two hours of Eastern time", "Onboarding buddy for every hire", "One week of support shifts for new engineers",
    "Hiring panel trains every quarter", "Backfill before new roles", "Hire a data engineer before a data scientist",
  ]],
  Customers: ["product", [
    "Weekly demo for new customers", "Shared Slack channels for Enterprise only", "Respond to tickets within 4 hours",
    "Quarterly business reviews for top 20 accounts", "Customer advisory board starts in June", "Status page for all incidents",
    "No custom builds for single customers", "Health score reviewed monthly", "Migration help for teams over 100 seats",
    "Case studies need written approval", "Office hours every Thursday", "Churn calls within a week",
    "Feature requests tracked in one board", "Renewal reminders 60 days ahead", "EU data region first",
  ]],
  "Ways of working": ["general", [
    "No-meeting Wednesdays", "Move standup to async", "Friday demos", "Write a doc before any big change",
    "Decisions get written in the thread", "Two-day response time for reviews", "Quarterly planning in one week",
    "Office days on Tuesdays", "Incident reviews are blameless", "Slack for chat, Notion for decisions",
    "Pairing hours on Mondays", "Summer hours in July and August", "Retro every sprint",
  ]],
  Security: ["eng", [
    "Ship SSO before SOC 2", "Hardware keys for all admins", "Rotate keys every 90 days",
    "Pen test twice a year", "No customer data in staging", "Least-privilege roles for support",
    "Bug bounty through a platform", "Security training at onboarding", "Encrypt backups at rest",
    "Vendor reviews before any new tool", "Lock down production access to on-call",
  ]],
  Billing: ["eng", [
    "Stripe for all new invoices", "Retry failed payments 3 times", "Proration on seat changes",
    "Tax handled by the billing provider", "Invoices in the customer's currency", "Card required for trials over 30 days",
    "Self-serve plan downgrades", "Refunds within 14 days, no questions", "Dunning emails from the product, not sales",
  ]],
};

// Decisions per month, by first date. Sums to 141; March is busiest.
const PER_MONTH = [10, 11, 19, 14, 12, 12, 11, 6, 13, 14, 12, 7];

// Spread decisions over weekdays, month by month.
function datesForMonth(m: number, n: number): IsoDate[] {
  const out: IsoDate[] = [];
  const last = m === 11 ? 4 : new Date(Date.UTC(YEAR, m + 1, 0)).getUTCDate();
  const days: IsoDate[] = [];
  for (let d = 1; d <= last; d++) {
    const s = iso(new Date(Date.UTC(YEAR, m, d, 12)));
    if (isWeekday(s)) days.push(s);
  }
  for (let i = 0; i < n; i++) out.push(days[Math.floor(rnd() * days.length)]);
  return out.sort();
}
const allDates = PER_MONTH.flatMap((n, m) => datesForMonth(m, n));

// The featured decisions get fixed dates and histories, so the story reads well.
const FEATURED = {
  startupPricing: "Annual plans only from April",
  monthlyStartups: "Keep monthly plans for startups",
  onPrem: "Support on-prem installs",
  partners: "Partners team owns the partner program",
  sso: "Ship SSO before SOC 2",
  officeDays: "Office days on Tuesdays",
  remoteFirst: "Remote-first, no office days",
  postgres: "Postgres over Mongo for events",
  dynamo: "Move events to DynamoDB",
};

const decisions: Decision[] = [];
let k = 0;
const scopeOrder = Object.keys(POOL);
const flat: { scope: string; channel: string; statement: string }[] = [];
for (const scope of scopeOrder) {
  const [channel, statements] = POOL[scope];
  for (const statement of statements) flat.push({ scope, channel, statement });
}
// Add the featured ones that are not already in the pool.
flat.push({ scope: "Pricing", channel: "leadership", statement: FEATURED.startupPricing });
flat.push({ scope: "Pricing", channel: "product", statement: FEATURED.monthlyStartups });
flat.push({ scope: "Customers", channel: "general", statement: FEATURED.onPrem });
flat.push({ scope: "Customers", channel: "leadership", statement: FEATURED.partners });
flat.push({ scope: "Ways of working", channel: "general", statement: FEATURED.remoteFirst });
flat.push({ scope: "Platform", channel: "eng", statement: FEATURED.dynamo });
if (flat.length !== 141) throw new Error(`expected 141 decisions, got ${flat.length}`);

// Shuffle so scopes mix across the year, then hand out dates.
for (let i = flat.length - 1; i > 0; i--) {
  const j = Math.floor(rnd() * (i + 1));
  [flat[i], flat[j]] = [flat[j], flat[i]];
}

const SUBJECTS: Record<string, string> = {
  [FEATURED.startupPricing]: "Pricing for startups",
  [FEATURED.monthlyStartups]: "Pricing for startups",
  [FEATURED.onPrem]: "On-prem support",
  [FEATURED.partners]: "Partner program owner",
  [FEATURED.sso]: "SSO and SOC 2 order",
  [FEATURED.officeDays]: "Office days",
  [FEATURED.remoteFirst]: "Office days",
  [FEATURED.postgres]: "Events database",
  [FEATURED.dynamo]: "Events database",
};
// Short subjects ("what it's about"), as the extractor returns them. Every statement
// longer than 22 characters needs one, so dense cards can show the short form.
const SHORT_SUBJECTS: Record<string, string> = {
  // Pricing
  "Freeze the pricing page until Q2": "Pricing page", "Seat price stays flat for teams under 50": "Seat price",
  "Drop the free trial to 14 days": "Trial length", "Show yearly prices first on the site": "Price display",
  "No custom discounts above 20%": "Discount cap", "Price the API add-on per call": "API add-on price",
  "Move the Team plan to $12 a seat": "Team plan price", "Keep the free tier for open-source projects": "Free tier",
  "Charge for extra workspaces": "Extra workspaces", "Raise the Enterprise floor to $30k": "Enterprise floor",
  "Grandfather 2025 customers for a year": "Grandfathering", "Publish a pricing FAQ for sales": "Pricing FAQ",
  "Annual invoices only for Enterprise": "Enterprise invoicing", "No usage caps on the Team plan": "Usage caps",
  "Add a nonprofit discount": "Nonprofit discount", "Price reviews happen twice a year": "Price reviews",
  "Remove the Starter plan": "Starter plan", "Startup credits through partners only": "Startup credits",
  "Show prices in EUR and GBP": "Currencies", "One price page for all regions": "Regional pricing",
  "Sales can extend trials by 7 days": "Trial extensions", "Volume discount starts at 200 seats": "Volume discount",
  "Bill seats monthly, true-up yearly": "Seat billing", "Charge for premium support": "Premium support",
  // Platform
  "Kill feature flags older than 90 days": "Feature flags", "Move CI to self-hosted runners": "CI runners",
  "One logging library across services": "Logging", "Deploy on Tuesdays and Thursdays only": "Deploy days",
  "Rewrite the sync worker in Go": "Sync worker", "Adopt OpenTelemetry for tracing": "Tracing",
  "Use Terraform for all new infra": "Infra as code", "Cap API payloads at 5 MB": "API payload size",
  "Cache search results for 60 seconds": "Search caching", "Shard the events table by month": "Events table",
  "Retire the v1 API in Q3": "v1 API", "Run load tests before each release": "Load testing",
  "Pin dependency versions in all repos": "Dependency pinning", "Move secrets to the vault": "Secrets",
  "Nightly backups kept for 35 days": "Backup retention", "Use feature branches, no long-lived forks": "Branching",
  "Blue-green deploys for the API": "API deploys", "Separate read replica for reports": "Read replica",
  "Error budget of 99.9% for the API": "API error budget", "Daily dependency updates": "Dependency updates",
  // Roadmap
  "Sunset the Android beta": "Android beta", "Rewrite the onboarding flow": "Onboarding flow",
  "Ship the Slack app before Teams": "Chat app order", "No new integrations in Q3": "Q3 integrations",
  "Dark mode in the August release": "Dark mode", "Search before AI summaries": "Search priority",
  "Public changelog every two weeks": "Changelog", "Templates gallery in Q2": "Templates gallery",
  "Usage dashboard for admins": "Admin dashboard", "Mobile offline mode is out of scope": "Mobile offline mode",
  "Comments before reactions": "Comments", "Ship audit logs for Enterprise": "Audit logs",
  "Roadmap reviews every six weeks": "Roadmap reviews", "Beta program capped at 30 teams": "Beta program",
  "API rate limits shown in the UI": "Rate limit display",
  // Hiring
  "Freeze hiring for support until July": "Support hiring", "Paid take-home tasks only": "Take-home tasks",
  "Every loop has a cross-team interviewer": "Interview loops", "Hire the first designer in Montréal": "First designer",
  "Contractors for the mobile app": "Mobile contractors", "Two-week offer deadline": "Offer deadline",
  "Publish salary bands in job posts": "Salary bands", "No hiring for roles without a written brief": "Role briefs",
  "Head of Sales search in Q3": "Head of Sales", "Remote within two hours of Eastern time": "Remote time zones",
  "Onboarding buddy for every hire": "Onboarding buddies", "One week of support shifts for new engineers": "Support shifts",
  "Hiring panel trains every quarter": "Panel training", "Backfill before new roles": "Backfills",
  "Hire a data engineer before a data scientist": "Data hiring",
  // Customers
  "Weekly demo for new customers": "Customer demos", "Shared Slack channels for Enterprise only": "Shared channels",
  "Respond to tickets within 4 hours": "Ticket response time", "Quarterly business reviews for top 20 accounts": "Business reviews",
  "Customer advisory board starts in June": "Advisory board", "Status page for all incidents": "Status page",
  "No custom builds for single customers": "Custom builds", "Health score reviewed monthly": "Health score",
  "Migration help for teams over 100 seats": "Migration help", "Case studies need written approval": "Case studies",
  "Office hours every Thursday": "Office hours", "Churn calls within a week": "Churn calls",
  "Feature requests tracked in one board": "Feature requests", "Renewal reminders 60 days ahead": "Renewal reminders",
  // Ways of working
  "Write a doc before any big change": "Design docs", "Decisions get written in the thread": "Decision notes",
  "Two-day response time for reviews": "Review turnaround", "Quarterly planning in one week": "Quarterly planning",
  "Incident reviews are blameless": "Incident reviews", "Slack for chat, Notion for decisions": "Where decisions live",
  "Pairing hours on Mondays": "Pairing hours", "Summer hours in July and August": "Summer hours",
  // Security
  "Hardware keys for all admins": "Admin hardware keys", "Rotate keys every 90 days": "Key rotation",
  "No customer data in staging": "Staging data", "Least-privilege roles for support": "Support access",
  "Bug bounty through a platform": "Bug bounty", "Security training at onboarding": "Security training",
  "Encrypt backups at rest": "Backup encryption", "Vendor reviews before any new tool": "Vendor reviews",
  "Lock down production access to on-call": "Production access",
  // Billing
  "Stripe for all new invoices": "Invoicing provider", "Retry failed payments 3 times": "Payment retries",
  "Proration on seat changes": "Proration", "Tax handled by the billing provider": "Sales tax",
  "Invoices in the customer's currency": "Invoice currency", "Card required for trials over 30 days": "Trial card rule",
  "Self-serve plan downgrades": "Plan downgrades", "Refunds within 14 days, no questions": "Refunds",
  "Dunning emails from the product, not sales": "Dunning emails",
};
const subjectOf = (statement: string) => {
  const s = SUBJECTS[statement] ?? SHORT_SUBJECTS[statement];
  if (s) return s;
  if (statement.length > 22) throw new Error(`no short subject for: ${statement}`);
  return statement;
};

const FIXED_DATE: Record<string, IsoDate> = {
  [FEATURED.startupPricing]: "2026-03-12",
  [FEATURED.monthlyStartups]: "2026-06-18",
  [FEATURED.onPrem]: "2026-02-03",
  [FEATURED.partners]: "2026-05-07",
  [FEATURED.sso]: "2026-03-10",
  [FEATURED.officeDays]: "2026-01-20",
  [FEATURED.remoteFirst]: "2026-09-22",
  [FEATURED.postgres]: "2026-02-10",
  [FEATURED.dynamo]: "2026-10-06",
};

const usedFixed = new Set(Object.values(FIXED_DATE));
const freeDates = allDates.slice();
// Remove one date per fixed decision from the free pool, keeping the month totals.
for (const d of usedFixed) {
  const m = d.slice(0, 7);
  const idx = freeDates.findIndex((x) => x.startsWith(m));
  if (idx >= 0) freeDates.splice(idx, 1);
}

for (const f of flat) {
  const id = `D-${String(++k).padStart(3, "0")}`;
  const firstDate = FIXED_DATE[f.statement] ?? freeDates.shift()!;
  const extra = rnd() < 0.22 ? pick(CHANNELS.filter((c) => c !== f.channel)) : null;
  const opening = src(f.channel, firstDate, said(`${OPENERS[k % OPENERS.length]} ${f.statement}.`));
  decisions.push({
    id,
    subject: subjectOf(f.statement),
    statement: f.statement,
    scope: f.scope,
    firstDate,
    channels: extra ? [f.channel, extra] : [f.channel],
    state: "settled",
    reopenings: [],
    evidence: { state: "none", sources: [] },
    // The "Clearest trail" card counts this one's messages, so it keeps just the first.
    sources: f.statement === FEATURED.sso ? [opening] : [opening, reply(opening, REPLIES[(k * 3) % REPLIES.length])],
  });
}
decisions.sort((a, b) => a.firstDate.localeCompare(b.firstDate) || a.id.localeCompare(b.id));
decisions.forEach((d, i) => (d.id = `D-${String(i + 1).padStart(3, "0")}`));
const byStatement = (s: string) => decisions.find((d) => d.statement === s)!;

// ---------------------------------------------------------------- reopenings

const reopen = (d: Decision, list: [IsoDate, Reopening["kind"], string, string][], open: boolean) => {
  d.reopenings = list.map(([date, kind, summary, channel]) => {
    const [, word = "", first = "", rest = ""] = summary.match(/^(\w+): (.)(.*)$/) ?? [];
    const words = ASKED[word] ? `${ASKED[word]} ${first.toUpperCase()}${rest}.` : summary;
    return { date, kind, summary, channel, sources: [src(channel, date, said(words))] };
  });
  for (const r of d.reopenings) if (!d.channels.includes(r.channel)) d.channels.push(r.channel);
  if (open) {
    d.state = "open";
    d.openReason = "reopened";
  }
};

reopen(byStatement(FEATURED.startupPricing), [
  ["2026-04-21", "question", "Do startups have to go annual?", "product"],
  ["2026-05-26", "revise", "Monthly allowed for teams under 10", "eng"],
  ["2026-06-18", "reverse", "Keep monthly for startups", "product"],
  ["2026-07-23", "revisit", "Startup discount, take two", "leadership"],
  ["2026-09-15", "question", "Annual plan, again", "product"],
  ["2026-11-10", "revisit", "Fold it into the 2027 price review", "leadership"],
], true);
reopen(byStatement(FEATURED.onPrem), [
  ["2026-03-17", "question", "A bank is asking for on-prem", "general"],
  ["2026-05-12", "revisit", "Maybe a private cloud instead?", "eng"],
  ["2026-08-04", "question", "Two prospects need on-prem", "leadership"],
  ["2026-10-27", "revisit", "On-prem, yes or no?", "general"],
], true);
reopen(byStatement(FEATURED.partners), [
  ["2026-06-30", "question", "Who runs partner deals?", "general"],
  ["2026-08-25", "revise", "Sales owns partners for now", "leadership"],
  ["2026-11-03", "question", "Partner owner still unclear", "product"],
], true);
reopen(byStatement(FEATURED.officeDays), [
  ["2026-04-07", "question", "Are Tuesdays still office days?", "general"],
  ["2026-09-22", "reverse", "Remote-first, no office days", "general"],
], false);
reopen(byStatement(FEATURED.postgres), [
  ["2026-10-06", "question", "Should events move to DynamoDB?", "eng"],
], false);

// 14 more reopened decisions with one or two reopenings each; 8 of them still open.
const KINDS: Reopening["kind"][] = ["revisit", "revise", "question", "reverse"];
const others = decisions.filter(
  (d) => d.reopenings.length === 0 && !Object.values(FEATURED).includes(d.statement) && d.firstDate > "2026-02-15" && d.firstDate < "2026-09-01",
);
const chosen: Decision[] = [];
while (chosen.length < 14) {
  const d = pick(others);
  if (!chosen.includes(d)) chosen.push(d);
}
chosen.forEach((d, i) => {
  const n = 1 + Math.floor(rnd() * 2);
  const list: [IsoDate, Reopening["kind"], string, string][] = [];
  let date = d.firstDate;
  for (let j = 0; j < n; j++) {
    date = addDays(date, 15 + Math.floor(rnd() * 50));
    while (!isWeekday(date)) date = addDays(date, 1);
    if (date > UNTIL) break;
    const kind = pick(KINDS);
    const word = { revisit: "Revisited", revise: "Changed", question: "Questioned", reverse: "Reversed" }[kind];
    list.push([date, kind, `${word}: ${d.statement.toLowerCase()}`, pick(CHANNELS)]);
  }
  if (list.length === 0) list.push([addDays(d.firstDate, 21), "question", `Questioned: ${d.statement.toLowerCase()}`, d.channels[0]]);
  reopen(d, list, i < 8);
});

// ---------------------------------------------------------------- conflicts

const conflicts: PotentialConflict[] = [];
const conflict = (a: string, b: string, resolved: boolean) => {
  const da = byStatement(a), db = byStatement(b);
  conflicts.push({ id: `C-${conflicts.length + 1}`, a: da.id, b: db.id, scope: da.scope, resolved });
  if (!resolved) for (const d of [da, db]) if (d.state !== "open") { d.state = "open"; d.openReason = "conflict"; }
};
conflict(FEATURED.startupPricing, FEATURED.monthlyStartups, false);
conflict(FEATURED.officeDays, FEATURED.remoteFirst, true);
conflict(FEATURED.postgres, FEATURED.dynamo, false);
conflict("No custom discounts above 20%", "Startup credits through partners only", true);
conflict("Ship the Slack app before Teams", "No new integrations in Q3", true);

// ---------------------------------------------------------------- evidence

const LABELS = (n: number) => [
  ["pull_request", `PR #${n} merged`],
  ["issue", `Issue #${n} closed`],
  ["deploy", "Deployed to production"],
  ["reply", "Reply: “shipped”"],
  ["reply", "Reply: “done”"],
] as const;

function evidenceFor(first: IsoDate, channel: string, what: string, pFound: number, pContrary: number): Evidence {
  const r = rnd();
  if (r < pFound) {
    const delay = 1 + Math.floor(Math.pow(rnd(), 2) * 40);
    let date = addDays(first, delay);
    if (date > UNTIL) date = UNTIL;
    const [kind, label] = pick(LABELS(200 + Math.floor(rnd() * 1400)));
    return { state: "found", date, kind, label, sources: [src(channel, date, proof(kind, label, what))] };
  }
  if (r < pFound + pContrary) {
    const date = addDays(first, 20 + Math.floor(rnd() * 60));
    return { state: "contrary", label: "Later message says it was dropped", sources: [src(channel, date > UNTIL ? UNTIL : date, said("We’re dropping this one."))] };
  }
  return { state: "none", sources: [] };
}
for (const d of decisions) d.evidence = evidenceFor(d.firstDate, d.channels[0], d.statement, 0.58, 0.05);
// Fixed evidence for the decision with the clearest trail.
const sso = byStatement(FEATURED.sso);
sso.channels = ["leadership", "eng"];
sso.evidence = { state: "found", date: "2026-03-24", kind: "pull_request", label: "PR #1204 merged", sources: [src("eng", "2026-03-24", "GitHub: Merged pull request #1204: SAML SSO")] };
byStatement(FEATURED.startupPricing).evidence = { state: "found", date: "2026-04-01", kind: "deploy", label: "Annual-only checkout live", sources: [src("eng", "2026-04-01", said("annual-only checkout is live"))] };
byStatement(FEATURED.onPrem).evidence = { state: "none", sources: [] };

// ---------------------------------------------------------------- commitments

const OWED = [
  "Draft the startup pricing FAQ", "Share the on-prem cost estimate", "Write the SSO rollout plan", "Send the Q2 hiring plan",
  "Update the security questionnaire", "Book the customer advisory board", "Clean up stale feature flags", "Write the onboarding brief",
  "Publish the incident review", "Set up the status page", "Draft the partner agreement", "Move CI secrets to the vault",
  "Run the load test before launch", "Send renewal reminders for Q3", "Write the API deprecation notice", "Fix the invoice currency bug",
  "Prepare the board pricing slide", "Interview plan for SRE roles", "Review the EU data region contract", "Ship the bulk import beta",
  "Document the deploy schedule", "Finish the churn call notes", "Draft the remote-first policy", "Update the pricing page copy",
  "Set up the nonprofit discount", "Write the beta program rules", "Send the backup restore test results", "Plan the pen test",
  "Share the analytics tool comparison", "Write the 2027 price review memo", "Set up hardware keys for admins", "Publish salary bands",
  "Move the cron jobs", "Write the template gallery brief", "Draft the partner program FAQ", "Fix the retry logic for payments",
  "Prepare the Q4 roadmap review",
];
const commitments: Commitment[] = OWED.map((what, i) => {
  const firstDate = allDates[Math.floor((i / OWED.length) * allDates.length)];
  const dueDate = addDays(firstDate, 4 + Math.floor(rnd() * 20));
  const channel = pick(CHANNELS);
  const evidence = evidenceFor(firstDate, channel, what, 0.66, 0.03);
  return {
    id: `K-${String(i + 1).padStart(3, "0")}`,
    what,
    firstDate,
    dueDate,
    evidence,
    overdueNoEvidence: evidence.state === "none" && dueDate < UNTIL,
    sources: [src(channel, firstDate, said(`I’ll take this: ${what}.`))],
  };
});
// Keep the overdue list short and honest: only the five most recent count as overdue prompts.
const overdue = commitments.filter((c) => c.overdueNoEvidence);
overdue.slice(0, Math.max(0, overdue.length - 5)).forEach((c) => {
  c.overdueNoEvidence = false;
  c.dueDate = undefined;
});

// ---------------------------------------------------------------- metrics (docs/report.md)

function breakdown(items: { evidence: Evidence; firstDate: IsoDate }[]): EvidenceBreakdown {
  const found = items.filter((x) => x.evidence.state === "found");
  const delays = found.map((x) => daysBetween(x.firstDate, x.evidence.date!)).sort((a, b) => a - b);
  const mid = delays.length >> 1;
  const median = delays.length === 0 ? null : delays.length % 2 ? delays[mid] : Math.round((delays[mid - 1] + delays[mid]) / 2);
  return {
    total: items.length,
    found: found.length,
    contrary: items.filter((x) => x.evidence.state === "contrary").length,
    none: items.filter((x) => x.evidence.state === "none").length,
    medianDaysToEvidence: median,
  };
}

const countBy = <T>(xs: T[], key: (x: T) => string) => {
  const m = new Map<string, number>();
  for (const x of xs) m.set(key(x), (m.get(key(x)) ?? 0) + 1);
  return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
};

const open = decisions.filter((d) => d.state === "open");
const reopened = decisions.filter((d) => d.reopenings.length > 0);
const lastTouch = (d: Decision) => (d.reopenings.at(-1)?.date ?? d.firstDate);
const ranking = reopened
  .slice()
  .sort((a, b) => b.reopenings.length - a.reopenings.length || daysBetween(b.firstDate, lastTouch(b)) - daysBetween(a.firstDate, lastTouch(a)))
  .map((d) => d.id);
const threeToSettle = open
  .slice()
  .sort((a, b) => b.reopenings.length - a.reopenings.length || a.firstDate.localeCompare(b.firstDate) || b.channels.length - a.channels.length)
  .slice(0, 3)
  .map((d) => d.id);
const unresolved = conflicts.filter((c) => !c.resolved).length;
const overdueCount = commitments.filter((c) => c.overdueNoEvidence).length;

const decisionsByMonth = Array.from({ length: 12 }, (_, m) => decisions.filter((d) => Number(d.firstDate.slice(5, 7)) === m + 1).length);
const decisionsByDay: Record<IsoDate, number> = {};
for (const d of decisions) decisionsByDay[d.firstDate] = (decisionsByDay[d.firstDate] ?? 0) + 1;

const metrics: Metrics = {
  decisionsMade: decisions.length,
  decisionsByMonth,
  decisionsByDay,
  decisionsByScope: countBy(decisions, (d) => d.scope).map(([scope, count]) => ({ scope, count })),
  decisionsByChannel: countBy(decisions, (d) => d.channels[0]).map(([channel, count]) => ({ channel, count })),
  reopened: { decisions: reopened.length, reopenings: reopened.reduce((n, d) => n + d.reopenings.length, 0), ranking },
  oldestOpen: open.slice().sort((a, b) => a.firstDate.localeCompare(b.firstDate))[0]?.id ?? null,
  commitments: {
    made: commitments.length,
    withEvidence: commitments.filter((c) => c.evidence.state === "found").length,
    overdueNoEvidence: overdueCount,
  },
  evidence: { decisions: breakdown(decisions), commitments: breakdown(commitments) },
  threeToSettle,
  decisionDebt: { open: open.length, conflicts: unresolved, overdueCommitments: overdueCount, total: open.length + unresolved + overdueCount },
  potentialConflicts: { flagged: conflicts.length, unresolved },
};

const report: Report = {
  schemaVersion: 1,
  generatedAt: "2026-12-04T17:00:00Z",
  workspace: { name: "Northwind", sample: true },
  period: { since: SINCE, until: UNTIL },
  input: { source: "slack_export", channels: CHANNELS, excludedChannels: ["hr", "finance"], messages: 6210, pseudonymized: 23, candidates: 318 },
  decisions,
  commitments,
  conflicts,
  metrics,
};

const out = new URL("../fixtures/sample-report.json", import.meta.url);
writeFileSync(out, JSON.stringify(report, null, 2) + "\n");
console.log(
  `wrote ${out.pathname}\n` +
    `  ${metrics.decisionsMade} decisions · ${metrics.reopened.decisions} reopened (${metrics.reopened.reopenings} reopenings) · ${metrics.commitments.made} commitments\n` +
    `  evidence ${metrics.evidence.decisions.found}/${metrics.evidence.decisions.contrary}/${metrics.evidence.decisions.none}, median ${metrics.evidence.decisions.medianDaysToEvidence} days\n` +
    `  open ${open.length}, conflicts ${conflicts.length} (${unresolved} unresolved), debt ${metrics.decisionDebt.total}\n` +
    `  three to settle: ${threeToSettle.map((id) => decisions.find((d) => d.id === id)!.statement).join(" | ")}\n` +
    `  oldest open: ${decisions.find((d) => d.id === metrics.oldestOpen)!.statement}\n` +
    `  by month: ${decisionsByMonth.join(",")}  busiest day: ${Object.entries(decisionsByDay).sort((a, b) => b[1] - a[1])[0].join(" ")}`,
);
