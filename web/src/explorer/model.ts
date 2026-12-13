// The explorer's data: every item as one row, and the query (tab, search, filters,
// sort, page) that picks the rows shown. Pure, so it is tested without a page.

import type { Area, Commitment, Decision, ProofStatus, Question, Report } from "../contract/report";
import { STATUS_ORDER, statusOf } from "../story/status";

export type Tab = "decisions" | "commitments" | "questions" | "shipped";
export const TABS: Tab[] = ["decisions", "commitments", "questions", "shipped"];

/** Ways to narrow a tab beyond area and status. Each applies to the tabs that have it. */
export type Flag = "open" | "reopened" | "clash" | "overdue" | "unreviewed";
export const FLAG_TITLE: Record<Flag, string> = {
  open: "Still open",
  reopened: "Reopened",
  clash: "In a possible clash",
  overdue: "Past due, no proof",
  unreviewed: "Not reviewed yet",
};

export type Sort = "new" | "old" | "reopened";
export const PAGE = 20;

export interface Row {
  id: string;
  tab: Tab;
  /** At most 4 words: the bold name of the row. */
  title: string;
  /** At most 10 words: what was chosen. Empty when the title says it all. */
  line: string;
  date: string;
  area?: Area;
  status?: ProofStatus;
  channel?: string;
  reopened: number;
  flags: Flag[];
  /** Lower-cased text the search box looks in. */
  hay: string;
}

export interface Query {
  tab: Tab;
  q: string;
  area: Area | "";
  status: ProofStatus | "";
  flag: Flag | "";
  /** "YYYY-MM", or "" for the whole period. */
  month: string;
  sort: Sort;
  page: number;
}

export const EMPTY: Query = { tab: "decisions", q: "", area: "", status: "", flag: "", month: "", sort: "new", page: 1 };

// --- rows ---------------------------------------------------------------------------

const cut = (s: string, max: number) => (s.length <= max ? s : `${s.slice(0, s.lastIndexOf(" ", max - 1) > 0 ? s.lastIndexOf(" ", max - 1) : max - 1)}…`);

/** The short forms, or the statement cut at a word when an older report has none. */
function names(x: { title?: string; line?: string }, text: string): { title: string; line: string } {
  if (x.title) return { title: x.title, line: x.line && x.line !== x.title ? x.line : "" };
  return { title: cut(text, 60), line: "" };
}

function decisionRow(d: Decision, clash: Set<string>): Row {
  const flags: Flag[] = [];
  if (d.state === "open") flags.push("open");
  if (d.reopenings.length) flags.push("reopened");
  if (clash.has(d.id)) flags.push("clash");
  if (d.reviewed === false) flags.push("unreviewed");
  const n = names(d, d.statement);
  return {
    id: d.id, tab: "decisions", ...n, date: d.firstDate, area: d.area, status: statusOf(d), channel: d.channels[0],
    reopened: d.reopenings.length, flags,
    hay: [d.statement, d.subject, d.scope, n.title, n.line, ...d.channels, ...d.reopenings.map((r) => r.summary)].join(" ").toLowerCase(),
  };
}

function commitmentRow(c: Commitment): Row {
  const flags: Flag[] = [];
  if (c.overdueNoEvidence) flags.push("overdue");
  if (c.reviewed === false) flags.push("unreviewed");
  const n = names(c, c.what);
  return {
    id: c.id, tab: "commitments", ...n, date: c.firstDate, area: c.area, status: statusOf(c), channel: c.sources[0]?.channel,
    reopened: 0, flags, hay: [c.what, n.title, n.line, ...c.sources.map((s) => s.channel)].join(" ").toLowerCase(),
  };
}

function questionRow(q: Question): Row {
  const flags: Flag[] = [];
  if (q.open) flags.push("open");
  if (q.reviewed === false) flags.push("unreviewed");
  const n = names(q, q.statement);
  return {
    id: q.id, tab: "questions", ...n, date: q.firstDate, area: q.area, channel: q.channels[0], reopened: q.raised - 1,
    flags, hay: [q.statement, q.subject, n.title, n.line, ...q.channels].join(" ").toLowerCase(),
  };
}

export function rowsOf(r: Report): Record<Tab, Row[]> {
  const clash = new Set(r.conflicts.filter((c) => !c.resolved).flatMap((c) => [c.a, c.b]));
  return {
    decisions: r.decisions.map((d) => decisionRow(d, clash)),
    commitments: r.commitments.map(commitmentRow),
    questions: (r.questions ?? []).map(questionRow),
    shipped: (r.shipped?.features ?? []).map((f) => ({
      id: f.id, tab: "shipped" as const, title: f.title, line: f.summary, date: f.date, reopened: 0, flags: [],
      channel: `${f.prs} ${f.prs === 1 ? "pull request" : "pull requests"} · ${f.kind}`,
      hay: [f.title, f.summary, f.kind].join(" ").toLowerCase(),
    })),
  };
}

// --- picking ------------------------------------------------------------------------

type Facet = "area" | "status" | "flag" | "month";

/** Rows that pass every part of the query except `skip`, so a facet counts what choosing it would give. */
function pass(rows: Row[], q: Query, skip?: Facet): Row[] {
  const words = q.q.toLowerCase().split(/\s+/).filter(Boolean);
  return rows.filter(
    (r) =>
      (skip === "area" || !q.area || r.area === q.area) &&
      (skip === "status" || !q.status || r.status === q.status) &&
      (skip === "flag" || !q.flag || r.flags.includes(q.flag)) &&
      (skip === "month" || !q.month || r.date.startsWith(q.month)) &&
      words.every((w) => r.hay.includes(w)),
  );
}

const ORDER: Record<Sort, (a: Row, b: Row) => number> = {
  new: (a, b) => b.date.localeCompare(a.date) || a.id.localeCompare(b.id),
  old: (a, b) => a.date.localeCompare(b.date) || a.id.localeCompare(b.id),
  reopened: (a, b) => b.reopened - a.reopened || b.date.localeCompare(a.date) || a.id.localeCompare(b.id),
};

export interface Picked {
  rows: Row[];
  total: number;
  page: number;
  pages: number;
  areas: [Area, number][];
  statuses: [ProofStatus, number][];
  flags: [Flag, number][];
  /** Rows per month of the period, for the bar chart, with the other filters applied. */
  months: [string, number][];
}

export function pick(all: Row[], q: Query, period: { since: string; until: string }): Picked {
  const hits = pass(all, q).sort(ORDER[q.sort]);
  const pages = Math.max(1, Math.ceil(hits.length / PAGE));
  const page = Math.min(Math.max(1, q.page), pages);
  const count = <K extends string>(rows: Row[], key: (r: Row) => K[]): Map<K, number> => {
    const m = new Map<K, number>();
    for (const r of rows) for (const k of key(r)) m.set(k, (m.get(k) ?? 0) + 1);
    return m;
  };
  const areas = count(pass(all, q, "area"), (r) => (r.area ? [r.area] : []));
  const statuses = count(pass(all, q, "status"), (r) => (r.status ? [r.status] : []));
  const flags = count(pass(all, q, "flag"), (r) => r.flags);
  const byMonth = count(pass(all, q, "month"), (r) => [r.date.slice(0, 7)]);
  return {
    rows: hits.slice((page - 1) * PAGE, page * PAGE),
    total: hits.length,
    page,
    pages,
    areas: [...areas].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])),
    statuses: STATUS_ORDER.filter((s) => statuses.has(s)).map((s) => [s, statuses.get(s)!]),
    flags: (Object.keys(FLAG_TITLE) as Flag[]).filter((f) => flags.has(f)).map((f) => [f, flags.get(f)!]),
    months: monthsOf(period).map((m) => [m, byMonth.get(m) ?? 0]),
  };
}

export function monthsOf({ since, until }: { since: string; until: string }): string[] {
  const out: string[] = [];
  let y = Number(since.slice(0, 4));
  let m = Number(since.slice(5, 7));
  const end = until.slice(0, 7);
  for (let i = 0; i < 120; i++) {
    const key = `${y}-${String(m).padStart(2, "0")}`;
    if (key > end) break;
    out.push(key);
    m = m === 12 ? 1 : m + 1;
    y = m === 1 ? y + 1 : y;
  }
  return out;
}

// --- the address bar ----------------------------------------------------------------

/** The query as a hash, so a filtered view can be bookmarked or sent. Defaults are left out. */
export function toHash(q: Query): string {
  const p = new URLSearchParams();
  for (const k of Object.keys(EMPTY) as (keyof Query)[]) if (q[k] !== EMPTY[k]) p.set(k, String(q[k]));
  const s = p.toString();
  return s ? `#${s}` : "";
}

export function fromHash(hash: string): Query {
  const p = new URLSearchParams(hash.replace(/^#/, ""));
  const one = <T extends string>(k: string, ok: readonly T[], d: T): T => {
    const v = p.get(k) as T | null;
    return v !== null && ok.includes(v) ? v : d;
  };
  const AREAS: Area[] = ["engineering", "product", "design", "research", "marketing", "sales", "finance", "people", "legal-compliance", "operations"];
  const page = Number(p.get("page"));
  const month = p.get("month") ?? "";
  return {
    tab: one("tab", TABS, "decisions"),
    q: (p.get("q") ?? "").slice(0, 200),
    area: one<Area | "">("area", AREAS, ""),
    status: one<ProofStatus | "">("status", STATUS_ORDER, ""),
    flag: one<Flag | "">("flag", Object.keys(FLAG_TITLE) as Flag[], ""),
    month: /^\d{4}-(0[1-9]|1[0-2])$/.test(month) ? month : "",
    sort: one<Sort>("sort", ["new", "old", "reopened"], "new"),
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}
