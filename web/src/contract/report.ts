// The data the backend hands to the frontend: one report.
//
// Today this file is written by hand. Once the Python side exists, its Pydantic models
// become the source: they export a JSON Schema, and this file is generated from it
// (see web/README.md). Keep the names and meanings in step with docs/report.md.
//
// Rules from the docs that this shape enforces:
// - Every number the UI shows comes from `metrics`, computed by plain code on the backend.
//   The frontend formats numbers; it never invents them.
// - There is no per-person count, score or ranking anywhere in this shape.
// - "No evidence found" is its own state, never folded into a failure.

export const SCHEMA_VERSION = 1;

/** ISO date, YYYY-MM-DD. */
export type IsoDate = string;

/** A pointer back to the message a finding came from. */
export interface SourceRef {
  channel: string;
  /** Slack message timestamp. */
  ts: string;
  /** Short quote, shown in the private report only. Never on share cards. */
  excerpt?: string;
}

/** What proof was seen: some that it happened, some that it was undone, or none. */
export type EvidenceState = "found" | "contrary" | "none";

/**
 * The one state of a decision or commitment, set by code from the evidence and its labels.
 * Only `done`, `reversed` and `not_found` are "checkable": every follow-through share is of those.
 * - done: proof it was carried out
 * - reversed: proof it was undone, dropped or replaced
 * - not_found: proof was expected in what was read, and none was found
 * - outside: proof would be in a tool that wasn't read (`outsideTool` names it)
 * - too_early: made or due too close to the end of the period to expect proof
 * - no_action: a choice or a standing rule: nothing to carry out
 * - not_decision: not really a decision or commitment
 * - not_checked: not labelled yet (a failed call, or changed in review)
 */
export type ProofStatus = "done" | "reversed" | "not_found" | "outside" | "too_early" | "no_action" | "not_decision" | "not_checked";
export const CHECKABLE: readonly ProofStatus[] = ["done", "reversed", "not_found"];

/** The part of the company an item belongs to. */
export type Area = "engineering" | "product" | "design" | "research" | "marketing" | "sales" | "finance" | "people"
  | "legal-compliance" | "operations";
/** Limits of the short forms the model writes (sovittu/pipeline/classify.py holds the same numbers; a test checks). */
export const TITLE = { words: 4, chars: 28 } as const;
export const LINE = { words: 10, chars: 64 } as const;

/** What carrying it out means: change and plan leave proof; rule and choice have nothing to carry out. */
export type Kind = "change" | "plan" | "rule" | "choice";

export interface Evidence {
  state: EvidenceState;
  /** Absent only in reports written before statuses existed. */
  status?: ProofStatus;
  /** For status "outside": the tool the proof would be in, e.g. "AWS console". */
  outsideTool?: string;
  /** First date evidence was seen. Only when state is "found". */
  date?: IsoDate;
  /** What the evidence was, e.g. a merged PR or a "shipped" reply. */
  kind?: "pull_request" | "issue" | "deploy" | "reply";
  /** Human label, e.g. "PR #1204 merged" or "Reply: shipped". */
  label?: string;
  /** Why the first source counts, in the model's words, e.g. "merges the Postgres billing migration".
   *  Private report only: never on share cards. */
  why?: string;
  sources: SourceRef[];
}

export interface Reopening {
  date: IsoDate;
  /** What the later message did to the decision. */
  kind: "revisit" | "revise" | "reverse" | "question";
  summary: string;
  /** The summary in at most 10 words and 64 characters, when it runs longer. */
  line?: string;
  channel: string;
  sources: SourceRef[];
}

export type DecisionState = "settled" | "open";

export interface Decision {
  id: string;
  /** What it's about, e.g. "Pricing for startups". */
  subject: string;
  /** What was chosen, e.g. "Annual plans only from April". */
  statement: string;
  /** The team, system or area it applies to. */
  scope: string;
  /** Date the decision was first made. */
  firstDate: IsoDate;
  /** Channels the decision appeared in (its breadth). */
  channels: string[];
  state: DecisionState;
  /** Why it's open, when it is. */
  openReason?: "reopened" | "conflict" | "unsettled";
  reopenings: Reopening[];
  evidence: Evidence;
  sources: SourceRef[];
  /** False while it's counted but not yet confirmed in review. */
  reviewed?: boolean;
  area?: Area;
  kind?: Kind;
  /** The decision in at most 4 words and 28 characters, written to fit tickets, tabs and chips. */
  title?: string;
  /** The decision in at most 10 words and 64 characters, written to fit cards and boxes. */
  line?: string;
}

export interface Commitment {
  id: string;
  /** What is owed, e.g. "Draft the startup pricing FAQ". */
  what: string;
  firstDate: IsoDate;
  dueDate?: IsoDate;
  evidence: Evidence;
  /** Past due with no evidence: a prompt to check, never a finding that it was missed. */
  overdueNoEvidence: boolean;
  sources: SourceRef[];
  /** False while it's counted but not yet confirmed in review. */
  reviewed?: boolean;
  area?: Area;
  kind?: Kind;
  /** At most 4 words and 28 characters. */
  title?: string;
  /** At most 10 words and 64 characters. */
  line?: string;
}

/** A question raised in the period. Open: no decision answered it. */
export interface Question {
  id: string;
  subject: string;
  statement: string;
  firstDate: IsoDate;
  lastDate: IsoDate;
  /** How many times it was asked. */
  raised: number;
  channels: string[];
  open: boolean;
  sources: SourceRef[];
  reviewed?: boolean;
  area?: Area;
  kind?: Kind;
  /** At most 4 words and 28 characters. */
  title?: string;
  /** At most 10 words and 64 characters. */
  line?: string;
}

/** What merged in the period, grouped into features by the model. */
export interface Shipped {
  prsMerged: number;
  repositories: number;
  features: { id: string; title: string; summary: string; kind: string; date: IsoDate; prs: number }[];
}

/** Two decisions in the same scope that appear to contradict each other. Never merged automatically. */
export interface PotentialConflict {
  id: string;
  a: string;
  b: string;
  scope: string;
  resolved: boolean;
}

export interface EvidenceBreakdown {
  /** Every item. */
  total: number;
  /** Items whose proof could be checked (status done, reversed or not_found): the base of every share. */
  checkable?: number;
  /** Of the checkable: status done. */
  found: number;
  /** Of the checkable: status reversed. */
  contrary: number;
  /** Of the checkable: status not_found. */
  none: number;
  /** Every item in exactly one status. */
  byStatus?: Partial<Record<ProofStatus, number>>;
  /** Median days from decision to first evidence, over items with evidence found. */
  medianDaysToEvidence: number | null;
}

export interface Metrics {
  /** View 1: confirmed decision clusters. */
  decisionsMade: number;
  /** Decisions by the month they were first made, January first. */
  decisionsByMonth: number[];
  /** Decisions by the day they were first made. Days with none are left out. */
  decisionsByDay: Record<IsoDate, number>;
  /** Decisions by scope, largest first. */
  decisionsByScope: { scope: string; count: number }[];
  /** Decisions by channel, largest first. */
  decisionsByChannel: { channel: string; count: number }[];
  /** View 2. */
  reopened: { decisions: number; reopenings: number; ranking: string[] };
  /** View 3: decision id, or null when nothing is open. */
  oldestOpen: string | null;
  /** View 4. */
  commitments: { made: number; withEvidence: number; checkable?: number; overdueNoEvidence: number };
  /** View 5. These shares are never added together into a score. */
  evidence: { decisions: EvidenceBreakdown; commitments: EvidenceBreakdown };
  /** View 6: up to three open decision ids, ranked by reopenings, then age, then breadth. */
  threeToSettle: string[];
  /** The single line under the views. */
  decisionDebt: { open: number; conflicts: number; overdueCommitments: number; total: number };
  potentialConflicts: { flagged: number; unresolved: number };
}

export interface Report {
  schemaVersion: typeof SCHEMA_VERSION;
  generatedAt: string;
  workspace: {
    name: string;
    /** True for the bundled made-up company. */
    sample: boolean;
  };
  period: { since: IsoDate; until: IsoDate };
  input: {
    source: "slack_export";
    channels: string[];
    excludedChannels: string[];
    messages: number;
    /** People replaced with pseudonyms before any model saw the text. */
    pseudonymized: number;
    candidates: number;
  };
  /** Counted items you confirmed, and counted items not reviewed yet (what the model found). */
  review?: { confirmed: number; notReviewed: number };
  decisions: Decision[];
  commitments: Commitment[];
  /** Questions raised (the explorer); older reports have none. */
  questions?: Question[];
  conflicts: PotentialConflict[];
  metrics: Metrics;
  /** What merged (the explorer); absent when no code was read. */
  shipped?: Shipped;
}
