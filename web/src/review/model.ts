// The review page's data and the pure rules it follows: what is listed, in what
// order, which item comes next, and how each choice is undone.

import type { Area, ProofStatus } from "../contract/report";

export type ItemType = "decision" | "commitment" | "question";
export type Status = "pending" | "confirmed" | "rejected";
export type Show = "pending" | "confirmed" | "rejected" | "all";

export interface Mention {
  id: string;
  stance: string;
  date: string;
  channel: string;
  statement: string;
  by: string;
  quotes: string[];
}

export interface Item {
  id: string;
  type: ItemType;
  status: Status;
  settled: boolean | null;
  open: boolean;
  statement: string;
  subject: string;
  date: string;
  channels: string[];
  reopenings: number;
  evidence: string;
  proof: ProofStatus | "";
  title: string;
  line: string;
  area: Area | "";
  kind: string;
  conflicts: string[];
  who: string;
  due: string;
  mentions: Mention[];
}

export const TYPES: ItemType[] = ["decision", "commitment", "question"];
export const TYPE_WORD: Record<ItemType, { one: string; many: string }> = {
  decision: { one: "decision", many: "Decisions" },
  commitment: { one: "commitment", many: "Commitments" },
  question: { one: "question", many: "Questions" },
};
export const STATUS_WORD: Record<Status, string> = { pending: "To review", confirmed: "Confirmed", rejected: "Rejected" };
export const SHOW_WORD: Record<Show, string> = { pending: "To review", confirmed: "Confirmed", rejected: "Rejected", all: "All" };

/** What a later mention did, in words. */
export const STANCE_WORD: Record<string, string> = {
  new: "Decided",
  restates: "Said again",
  revises: "Changed",
  reverses: "Reversed",
  questions: "Questioned",
  settles: "Settled",
};

/** The settled control: what each choice means for each type. Commitments have none. */
export function settleWords(t: ItemType): { yes: string; no: string } | null {
  if (t === "decision") return { yes: "Settled", no: "Still open" };
  if (t === "question") return { yes: "Answered", no: "Still open" };
  return null;
}

/** Where an item was said, in the words the explorer uses. */
export function place(c: string): string {
  if (c.startsWith("gh.")) return c.slice(3).replace(".", "/");
  if (c === "linear.projects") return "Linear projects";
  if (c.startsWith("linear.")) return `Linear ${c.slice(7).toUpperCase()}`;
  if (c.startsWith("notion.")) return "Notion";
  return `#${c.replace(/^#/, "")}`;
}

export const nameOf = (i: Item) => i.title || i.subject || i.statement;

/**
 * The items listed: of one type, in one review state, matching every search word.
 * Items you acted on this session (`kept`) stay where they were until you change
 * the view, so a choice never makes the list jump.
 */
export function listed(items: Item[], type: ItemType, show: Show, q: string, kept: ReadonlySet<string>): Item[] {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return items.filter(
    (i) =>
      i.type === type &&
      (show === "all" || i.status === show || kept.has(i.id)) &&
      words.every((w) => [i.title, i.line, i.statement, i.subject, ...i.channels, ...i.mentions.map((m) => m.statement)].join(" ").toLowerCase().includes(w)),
  );
}

/**
 * Where to go after `id`: the next item still to review, wrapping round to the top;
 * when every item is reviewed, simply the next one (or the one before, at the end).
 */
export function nextAfter(list: Item[], id: string | null): string | null {
  const at = list.findIndex((i) => i.id === id);
  const order = [...list.slice(at + 1), ...list.slice(0, Math.max(0, at))];
  const pending = order.find((i) => i.status === "pending" && i.id !== id);
  return (pending ?? list[at + 1] ?? list[at - 1] ?? null)?.id ?? null;
}

export function counts(items: Item[]): Record<ItemType, Record<Status, number>> {
  const out = Object.fromEntries(TYPES.map((t) => [t, { pending: 0, confirmed: 0, rejected: 0 }])) as Record<ItemType, Record<Status, number>>;
  for (const i of items) out[i.type][i.status]++;
  return out;
}

export type Action = Record<string, unknown> & { action: string };

/** The action that puts items back as they were. */
export function restoreOf(before: Item[]): Action[] {
  const groups = new Map<string, string[]>();
  for (const i of before) {
    const k = JSON.stringify([i.status, i.settled]);
    groups.set(k, [...(groups.get(k) ?? []), i.id]);
  }
  return [...groups].map(([k, ids]) => {
    const [status, settled] = JSON.parse(k) as [Status, boolean | null];
    return { action: "restore", ids, status, settled };
  });
}

/** The review ops a merge adds (the server adds the same), so it can be taken back. */
export const mergeOps = (ids: string[]) => ids.slice(1).map((gone) => ["merge", ids[0], gone]);
