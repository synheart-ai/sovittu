// Turns a Report into what the story cards show.
//
// Every number here is read from report.metrics or counted from report lists.
// Nothing is scored, and no person is named: the report has no people in it.

import type { Decision, Evidence, IsoDate, Report } from "../contract/report";
import { odo } from "./odo";
import type { OdoCell } from "./types";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

const n = (x: number) => x.toLocaleString("en-US");
const date = (s: IsoDate) => new Date(s + "T12:00:00Z");
const mon = (s: IsoDate) => MONTHS[date(s).getUTCMonth()].slice(0, 3);
const dayMonth = (s: IsoDate) => `${date(s).getUTCDate()} ${MONTHS[date(s).getUTCMonth()]}`;
const dayMon = (s: IsoDate) => `${date(s).getUTCDate()} ${mon(s)}`;
const daysBetween = (a: IsoDate, b: IsoDate) => Math.round((date(b).getTime() - date(a).getTime()) / 86400000);
const times = (k: number) => (k === 1 ? "once" : k === 2 ? "twice" : `${k} times`);
export const plural = (k: number, one: string, many = one + "s") => `${n(k)} ${k === 1 ? one : many}`;

/** A channel as people know it: "#eng" for Slack; a repository, Linear team or Notion as named. */
/** `s` cut to `k` characters with "…", for names with no spaces to break at. */
const cut = (s: string, k: number) => (s.length > k ? s.slice(0, k - 1).trimEnd() + "…" : s);
export const ch = (c: string) => (c.includes("/") ? c.slice(c.lastIndexOf("/") + 1) : /^(Linear|Notion) /.test(c) ? c : "#" + c);

/** Where a decision was first seen, as a three-letter code and a name. */
const origin = (c: string) =>
  c.includes("/") ? { code: "GH", name: `GitHub ${ch(c)}` } : c.startsWith("Linear ") ? { code: "LIN", name: c } : c.startsWith("Notion ") ? { code: "NOT", name: c } : { code: "SLK", name: `Slack ${ch(c)}` };

/** A time span in days, readable: "5 hours", "1.2 days", "12 days". */
export function span(days: number): string {
  if (days < 1 / 24) return "under an hour";
  if (days < 1) return plural(Math.round(days * 24), "hour");
  return `${days < 10 ? (Math.round(days * 10) / 10).toString() : n(Math.round(days))} ${days === 1 ? "day" : "days"}`;
}

/** A statement cut at a word to `max` characters, for quotes. */
export function clip(text: string, max: number): string {
  const s = text.replace(/[.!?\s]+$/, "");
  if (s.length <= max) return s;
  const cut = s.slice(0, max);
  return cut.slice(0, Math.max(cut.lastIndexOf(" "), max * 0.6)).replace(/[,;:\s]+$/, "") + "…";
}

/** What a decision says, short enough for a headline: the statement, or its subject when the statement runs long. */
export function headline(d: Decision, max: number): string {
  const s = d.statement.replace(/[.!?\s]+$/, "");
  if (s.length <= max) return s;
  const t = d.subject.trim();
  return t ? capFirst(t) : s.slice(0, max - 1).trimEnd() + "…";
}

/** Font size that fits `text` in `width` px for the wide display face, capped at `max`. */
export function fit(text: string, width: number, max: number): number {
  return Math.min(max, Math.floor(width / (text.length * 0.8)));
}

/** Type for a scope name in a band `width` wide and `height` tall. One line when
 *  it fits at 60% of `max` or more; otherwise two lines split at the space nearest
 *  the middle, when that is bigger. Never under `min`: past that the card cuts the
 *  line with "…". */
export function bandType(word: string, width: number, max: number, height: number, min = 18): { size: number; lines: string[] } {
  const one = Math.min(fit(word, width, max), Math.floor(height / 1.1));
  const spaces = [...word.matchAll(/ /g)].map((x) => x.index ?? 0);
  if (one >= max * 0.6 || spaces.length === 0) return { size: Math.max(min, one), lines: [word] };
  const at = spaces.reduce((b, i) => (Math.abs(i - word.length / 2) < Math.abs(b - word.length / 2) ? i : b));
  const lines = [word.slice(0, at), word.slice(at + 1)];
  const two = Math.min(fit(lines[0].length > lines[1].length ? lines[0] : lines[1], width, max), Math.floor(height / 1.95));
  return two > one ? { size: Math.max(min, two), lines } : { size: Math.max(min, one), lines: [word] };
}

/** Type for a headline `text` followed by `suffix`, set in `width` with a short
 *  tail line under it (card 06's "on repeat."). `room` is the height for all of
 *  it. One line when that is big enough, else two lines split at the space nearest
 *  the middle. Text too long for two lines at `min` is cut at a word first. */
export function headType(text: string, suffix: string, width: number, max: number, room: number, min: number): { size: number; lines: string[] } {
  const PER = 0.48; // average glyph width of the display face, in em
  const fitW = (s: string) => Math.min(max, Math.floor(width / (Math.max(1, s.length) * PER)));
  const cap = Math.floor((2 * width) / (min * PER)) - suffix.length - 4;
  const full = (text.length > cap ? clip(text, cap) : text) + suffix;
  const one = Math.min(fitW(full), Math.floor(room / (2 * 0.92)));
  const spaces = [...full.matchAll(/ /g)].map((x) => x.index ?? 0);
  if (one >= max * 0.75 || spaces.length === 0) return { size: Math.max(min, one), lines: [full] };
  const at = spaces.reduce((b, i) => (Math.abs(i - full.length / 2) < Math.abs(b - full.length / 2) ? i : b));
  const lines = [full.slice(0, at), full.slice(at + 1)];
  const two = Math.min(fitW(lines[0].length > lines[1].length ? lines[0] : lines[1]), Math.floor(room / (3 * 0.92)));
  // Two lines only when that is clearly bigger: one line reads better.
  return two > one * 1.15 ? { size: Math.max(min, two), lines } : { size: Math.max(min, one), lines: [full] };
}

/** "1 in 5" for a share, rounded to a simple fraction. */
function oneIn(part: number, whole: number): string {
  if (part <= 0) return "none";
  if (part >= whole) return "all";
  const k = Math.round(whole / part);
  return k <= 1 ? "most" : `1 in ${k}`;
}

const EVIDENCE_CODE: Record<NonNullable<Evidence["kind"]>, string> = { pull_request: "PR", issue: "ISS", deploy: "DEP", reply: "MSG" };

/** Opens one decision: what it says, its evidence and its messages. */
const openDecision = (d: Decision, label = d.statement): Open => ({ key: `d:${d.id}`, label });
/** The short forms the model wrote to fit (contract TITLE and LINE). Older reports have neither:
 *  `title` falls back to the decision's subject (a short topic, "Sprint and standup rhythm"), which
 *  reads whole where half a statement does not; `line` to the statement, cut at a word.
 *  Small boxes use `title`, cards and boxes `line`. */
const title = (d: { title?: string; subject?: string; statement: string }) => {
  if (d.title) return d.title;
  const s = d.statement.replace(/[.!?\s]+$/, "");
  if (s.length <= 28) return s;
  const t = d.subject?.trim();
  return t ? topic(capFirst(t), 28) : clip(d.statement, 28);
};
/** Capital first letter when the first word is a plain lowercase word; "iOS", "gRPC" and "v0.1.45" stay as written. */
const capFirst = (s: string) => (/^[a-z]+(?![\w.])/.test(s) ? s[0].toUpperCase() + s.slice(1) : s);
/** A topic cut at a word, without a dangling "and…" or "for…" at the cut. */
const topic = (s: string, max: number) => {
  const c = clip(s, max);
  return c.endsWith("…") ? c.slice(0, -1).replace(/\s+(and|or|for|of|to|the|a|an|in|on|at|with|from|by|via)$/i, "") + "…" : c;
};
const line = (d: { line?: string; statement: string }) => d.line ?? clip(d.statement, 64);
/** The line when it fits a slot of `max` characters, else the title: each slot states its room once. */
const fitIn = (d: { title?: string; line?: string; statement: string }, max: number) =>
  line(d).length <= max ? line(d) : title(d);

/**
 * What a click on a card item opens. The player reads `key` (see detailSources),
 * and `label` names the item for screen readers.
 */
export interface Open {
  key: string;
  label: string;
}

export interface Ticket {
  tag: string;
  text: string;
  open: Open;
}
export interface Chip {
  text: string;
  open: Open;
}
export interface CalMonth {
  name: string;
  lc: string;
  cells: { cls: string; bg: string; d: string }[];
  open: Open;
}
export interface ScopeRow {
  no: string;
  label: string;
  word: string;
  open: Open;
}
export interface EvidenceTicket {
  id: string;
  text: string;
  found: boolean;
  open: Open;
}
export interface Track {
  no: string;
  text: string;
  mon: string;
  open: Open;
}
export interface ClashSide {
  meta: string;
  text: string;
  /** Font size that keeps the statement to two lines. */
  size: number;
  /** Shown instead when `text` doesn't fit the box at this screen size. */
  short: string;
  note: string;
  open: Open;
}
export interface Bout {
  head: string;
  scope: string;
  state: string;
  a: string;
  b: string;
  aOpen: Open;
  bOpen: Open;
  open: boolean;
}
export interface OpenRow {
  text: string;
  count: string;
  open: Open;
}
export interface Part {
  /** other: promises whose proof couldn't be checked (proof elsewhere, too early, not labelled). */
  kind: "found" | "contrary" | "none" | "other";
  label: string;
  value: string;
  /** Its share of the split bar. */
  width: string;
  colour: string;
  open: Open;
}

export interface Bar {
  label: string;
  value: string;
  width: string;
  open?: Open;
}
export interface ToSettle {
  id: string;
  /** True when the reason shown is a clash with another decision. */
  clash: boolean;
  text: string;
  /** The model's short title, shown when `text` doesn't fit its lines (see Fit). */
  short?: string;
  why: string;
  open: Open;
}
export interface Stat {
  label: string;
  value: string;
  open?: Open;
}

/** The card that explains each poster number, in poster order. */
export const POSTER_CARDS = [1, 4, 3, 2, 9, 10, 8, 4];

export interface StoryModel {
  /** Which decisions each card talks about, so the sources panel can list them. */
  picks: {
    /** "YYYY-MM", or null when nothing was decided. */
    peakMonth: string | null;
    /** "YYYY-MM", or null when the report has no full month. */
    quietMonth: string | null;
    peakDay: string | null;
    scopes: string[];
    trail: string | null;
    repeat: string | null;
    clash: string | null;
  };
  /** No decision was found: the story is one screen instead of the cards. */
  empty: boolean;
  /** Cards left out because they would have nothing to show. */
  skip: number[];
  name: string;
  year: string;
  sample: boolean;
  until: string;
  /** 00: the dates the report covers, e.g. "1 Jan – 4 Dec". */
  period: string;
  mq: string;
  /** 00: messages read, with the right word, e.g. "1 message". */
  read: string;
  /** 01: decisions made. */
  total: string;
  o1: OdoCell[];
  chips: Chip[];
  /** Short decisions spread through the year. Cards place them with fitTickets(). */
  ticketPool: Ticket[];
  /** 02: rhythm. */
  cal: CalMonth[];
  peakIntro: string;
  peakMonth: string;
  peakSize: number;
  peakOpen: Open | null;
  busiest: { n: string; text: string; open: Open | null };
  weekday: { n: string; text: string; open: Open | null };
  quiet: { n: string; text: string; open: Open | null };
  calNote: string;
  /** 03: scopes. */
  scopes: ScopeRow[];
  /** Scopes past the five on the card. */
  moreScopes: number;
  topShare: { lead: string; mid: string; tail: string };
  /** `text` is the top scope, or "Quiet" for a quarter with no decisions (`quiet`). */
  quarters: { q: string; scope: string; text: string; quiet: boolean; open: Open | null }[];
  /** 04: evidence. */
  o4: OdoCell[];
  evidenceLine: string;
  evidenceNote: string;
  evidenceTickets: EvidenceTicket[];
  median: { n: string; text: string };
  /** 05: clearest trail. */
  trail: {
    quote: string;
    /** The desktop quote: four lines have room for more of the statement. */
    quoteLong: string;
    byline: string;
    fromCode: string;
    fromName: string;
    fromDate: string;
    toCode: string;
    toName: string;
    toDate: string;
    via: string;
    grid: Stat[];
    footer: string;
    days: string;
    daysText: string;
    bars: Bar[];
    open: Open;
  } | null;
  /** 06: on repeat. */
  repeat: { subject: string; side: string; word: string; plays: string; tracks: Track[]; count: string; note: string } | null;
  /** 07: biggest clash. */
  clash: { a: ClashSide; b: ClashSide; scope: string; state: string } | null;
  /** 08: all potential conflicts. */
  o8: OdoCell[];
  clashLine: string;
  clashSub: string;
  bouts: Bout[];
  clashFoot: string;
  /** 08, desktop: the scoreboard under the heading. */
  clashBoard: { label: string; value: string }[];
  /** 08, desktop: "+ N more" for the clashes with no room on the card, or "" when all fit. */
  clashMore: string;
  /** 09: still open. */
  o9: OdoCell[];
  openRows: OpenRow[];
  openMore: string;
  /** 09, desktop: the oldest open decision, shown as a ticket. Null when nothing is open. */
  oldest: { title: string; since: string } | null;
  oldestOpen: Open | null;
  /** 10: commitments. */
  commitments: {
    made: string;
    title: string;
    sub: string;
    /** What happened to the promises: three parts that add up to all of them. */
    split: Part[];
    /** One entry per dot, in order, naming the part it belongs to. */
    dots: Part["kind"][];
    dotNote: string;
    about: string;
    /** The past-due line, and what it opens. */
    check: string;
    checkOpen: Open | null;
    marqueeA: string;
    marqueeB: string;
    from: string;
  };
  /** 11: three to settle. */
  settle: ToSettle[];
  settleNote: string;
  /** 11: "Three calls to", or "Two" or "One" when the list is shorter. */
  settleTitle: string;
  /** 13: poster. */
  poster: Stat[];
  debt: string;
  counted: string;
}

// ------------------------------------------------------------------ calendar

const CAL = ["var(--c-cal-0)", "var(--c-cal-1)", "var(--c-cal-2)", "var(--c-cal-3)", "var(--c-cal-4)", "var(--c-cal-5)"];

/** Shade for a day with `k` decisions. Small teams count one shade per decision;
 *  bigger ones shade against their own busiest day, so only that day is brightest. */
const level = (k: number, max: number) => CAL[k === 0 ? 0 : max <= 5 ? Math.min(k, 5) : Math.max(1, Math.ceil((k / max) * 5))];

/** Month number counted from year 0, for "YYYY-MM…" dates. */
const monthNo = (iso: string) => Number(iso.slice(0, 4)) * 12 + Number(iso.slice(5, 7)) - 1;
const ym = (k: number) => `${Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, "0")}`;
/** Last day of a "YYYY-MM" month, as an ISO date. */
const lastDay = (k: string) => new Date(Date.UTC(Number(k.slice(0, 4)), Number(k.slice(5, 7)), 0)).toISOString().slice(0, 10);
export const monthName = (ymd: string) => MONTHS[Number(ymd.slice(5, 7)) - 1];

/** The 12 months the calendar shows, as "YYYY-MM": from the report's first month.
 *  When the report runs longer than a year (a run on 10 January covering the year
 *  before), the 12 months that hold the most decisions. */
function calMonths(r: Report): string[] {
  const first = monthNo(r.period.since);
  const last = Math.max(first, monthNo(r.period.until) - 11);
  const days = Object.entries(r.metrics.decisionsByDay);
  let best = first;
  let most = -1;
  for (let start = first; start <= last; start++) {
    const k = days.reduce((t, [d, c]) => (monthNo(d) >= start && monthNo(d) <= start + 11 ? t + c : t), 0);
    if (k > most) [best, most] = [start, k];
  }
  return Array.from({ length: 12 }, (_, i) => ym(best + i));
}

function buildCal(r: Report, months: string[], monthly: number[], peakDay: IsoDate | null, peak: string | null, max: number): CalMonth[] {
  const { since, until } = r.period;
  return months.map((key, i) => {
    const year = Number(key.slice(0, 4));
    const m = Number(key.slice(5, 7)) - 1;
    const days = new Date(Date.UTC(year, m + 1, 0)).getUTCDate();
    const first = (new Date(Date.UTC(year, m, 1)).getUTCDay() + 6) % 7;
    const cells = [];
    for (let j = 0; j < 42; j++) {
      const d = j - first + 1;
      if (d < 1 || d > days) {
        cells.push({ cls: "cell", bg: "transparent", d: "0s" });
        continue;
      }
      const day = `${key}-${String(d).padStart(2, "0")}`;
      cells.push({
        cls: day === peakDay ? "cell hot" : "cell",
        bg: day > until || day < since ? "rgba(255,255,255,.05)" : level(r.metrics.decisionsByDay[day] ?? 0, max),
        d: (0.7 + i * 0.06 + j * 0.006).toFixed(3) + "s",
      });
    }
    return {
      name: MONTHS[m].slice(0, 3).toUpperCase(),
      cells,
      lc: key === peak ? "var(--c-light)" : "var(--c-ink-42)",
      open: { key: `month:${key}`, label: `${MONTHS[m]}: ${plural(monthly[i], "decision")}` },
    };
  });
}

// ------------------------------------------------------------------ model

export function buildModel(r: Report): StoryModel {
  const M = r.metrics;
  const byId = new Map(r.decisions.map((d) => [d.id, d]));
  const get = (id: string | null | undefined) => (id ? byId.get(id) : undefined);
  const year = r.period.until.slice(0, 4);
  const untilLabel = `${date(r.period.until).getUTCDate()} ${MONTHS[date(r.period.until).getUTCMonth()]}`;

  // 02: rhythm
  // Counted from the days, not decisionsByMonth, so a report that crosses a year
  // puts each decision in the right month.
  const months = calMonths(r);
  const dayEntries = Object.entries(M.decisionsByDay).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const monthly = months.map((k) => dayEntries.reduce((t, [d, c]) => (d.startsWith(k) ? t + c : t), 0));
  const most = Math.max(...monthly);
  const peakAt = most > 0 ? monthly.indexOf(most) : -1;
  const peakMonth = peakAt >= 0 ? months[peakAt] : null;
  // A full month starts on or after the report's first day and ends by its last.
  const full = months.map((k, i) => [k, i] as const).filter(([k]) => `${k}-01` >= r.period.since && lastDay(k) <= r.period.until);
  const quietAt = full.length ? full.reduce((b, x) => (monthly[x[1]] < monthly[b[1]] ? x : b))[1] : -1;
  const quietMonth = quietAt >= 0 ? months[quietAt] : null;
  const peakDay = dayEntries[0]?.[0] ?? null;
  const busiestDay = dayEntries[0]?.[1] ?? 0;
  const byWeekday = [0, 0, 0, 0, 0, 0, 0];
  for (const [d, k] of dayEntries) byWeekday[date(d).getUTCDay()] += k;
  const topWeekday = byWeekday.indexOf(Math.max(...byWeekday));

  // 03: scopes
  const scopes = M.decisionsByScope.slice(0, 5);
  const top = scopes[0];
  // Quarters of the calendar's 12 months: Q1 to Q4 for a calendar year, month
  // names ("Nov–Jan") when the report starts in another month.
  const quarters = [0, 1, 2, 3].map((q) => {
    const start = months[q * 3];
    const inQ = r.decisions.filter((d) => monthNo(d.firstDate) >= monthNo(start) && monthNo(d.firstDate) <= monthNo(start) + 2);
    const counts = new Map<string, number>();
    for (const d of inQ) counts.set(d.scope, (counts.get(d.scope) ?? 0) + 1);
    const best = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0];
    const name = months[0].endsWith("-01") ? `Q${q + 1}` : `${monthName(start).slice(0, 3)}–${monthName(months[q * 3 + 2]).slice(0, 3)}`;
    return {
      q: name,
      scope: best?.[0] ?? "",
      text: best?.[0] ?? "Quiet",
      quiet: !best,
      open: best ? { key: `q:${start}:${best[0]}`, label: `${name}: ${best[0]}, ${plural(best[1], "decision")}` } : null,
    };
  });

  // 04: evidence
  const ev = M.evidence.decisions;
  // Shares are of the decisions whose proof could be checked; older reports had no statuses.
  const checkable = ev.checkable ?? ev.total;
  const pct = checkable ? Math.round((ev.found / checkable) * 100) : 0;
  const withEv = r.decisions.filter((d) => d.evidence.state === "found");
  const withoutEv = r.decisions.filter((d) => d.evidence.state === "none" && (d.evidence.status ?? "not_found") === "not_found");
  // Ten tickets, or one per decision when there are fewer. A ticket never repeats a decision.
  const slots = Math.min(10, withEv.length + withoutEv.length);
  const perTicket = slots < 10 ? 1 : Math.max(1, Math.round(checkable / 10));
  const foundTickets = Math.min(withEv.length, Math.max(slots - withoutEv.length, Math.round((ev.found / Math.max(1, checkable)) * slots)));
  // Tickets show two lines at most, so prefer titles that fit, and of those, ones not cut short.
  // Fall back to all when too few.
  const fits = (ds: Decision[]) => prefer(prefer(ds, (d) => title(d).length <= 34, 10), (d) => !title(d).endsWith("…"), 10);
  const evFound = fits(withEv);
  const evNone = fits(withoutEv);
  const evidenceTickets: EvidenceTicket[] = [];
  // Spread found and not-found evenly over 10 tickets, in date order.
  for (let i = 0, f = 0, x = 0; i < slots; i++) {
    const wantFound = Math.round(((i + 1) * foundTickets) / slots) > f;
    const d = wantFound ? evFound[Math.floor((f * evFound.length) / Math.max(1, foundTickets))] : evNone[Math.floor((x * evNone.length) / Math.max(1, slots - foundTickets))];
    if (!d) continue;
    if (wantFound) f++;
    else x++;
    evidenceTickets.push({ id: d.id, text: title(d), found: wantFound, open: openDecision(d, `${d.statement}: ${wantFound ? "carried out" : "no proof found"}`) });
  }

  // 05: clearest trail. Evidence found, never reopened, widest reach, then quickest.
  const trailD = withEv
    .filter((d) => d.reopenings.length === 0)
    .sort((a, b) => b.channels.length - a.channels.length || daysBetween(a.firstDate, a.evidence.date!) - daysBetween(b.firstDate, b.evidence.date!))[0];
  let trail: StoryModel["trail"] = null;
  if (trailD) {
    const days = daysBetween(trailD.firstDate, trailD.evidence.date!);
    const median = ev.medianDaysToEvidence ?? days;
    const max = Math.max(days, median, 1);
    const evChan = trailD.evidence.sources[0]?.channel;
    trail = {
      quote: `“${line(trailD).replace(/[.!?]$/, "")}.”`,
      quoteLong: trailD.statement.length <= 140 ? `“${trailD.statement.replace(/[.!?]$/, "")}.”` : `“${line(trailD).replace(/[.!?]$/, "")}.”`,
      byline: `${ch(trailD.channels[0])} · ${dayMon(trailD.firstDate)}`,
      fromCode: origin(trailD.channels[0]).code,
      fromName: origin(trailD.channels[0]).name,
      fromDate: dayMon(trailD.firstDate).toUpperCase(),
      toCode: EVIDENCE_CODE[trailD.evidence.kind ?? "reply"],
      toName: trailD.evidence.label ?? "Evidence",
      toDate: dayMon(trailD.evidence.date!).toUpperCase(),
      // One line in its box: the first channel and a count, never a list cut short.
      via: `Seen in ${ch(trailD.channels[0])}${trailD.channels.length > 1 ? ` +${trailD.channels.length - 1}` : ""}${evChan ? ` · proof in ${ch(evChan)}` : ""}`,
      grid: [
        { label: "Scope", value: trailD.scope },
        { label: "Channels", value: String(trailD.channels.length) },
        { label: "Sources", value: String(trailD.sources.length + trailD.evidence.sources.length) },
        { label: "Reopened", value: "Never" },
      ],
      footer: `${trailD.id} · ${trailD.scope.toUpperCase()} · ${year}`,
      days: days === 0 ? "Same day" : plural(days, "day"),
      daysText: "from decision to first evidence",
      bars: [
        { label: "This decision", value: days === 0 ? "same day" : plural(days, "day"), width: Math.max(8, Math.round((days / max) * 100)) + "%" },
        { label: "Your median", value: span(median), width: Math.max(8, Math.round((median / max) * 100)) + "%" },
      ],
      open: openDecision(trailD),
    };
  }

  // 06: on repeat
  const rd = get(M.reopened.ranking[0]);
  let repeat: StoryModel["repeat"] = null;
  if (rd) {
    const tracks: Track[] = [{ no: "01", text: line(rd), mon: mon(rd.firstDate).toUpperCase(), open: openDecision(rd) }].concat(
      rd.reopenings.map((x, i) => ({
        no: String(i + 2).padStart(2, "0"),
        text: x.line ?? x.summary,
        mon: mon(x.date).toUpperCase(),
        open: { key: `r:${rd.id}:${i}`, label: x.summary },
      })),
    );
    const word = rd.scope.toUpperCase();
    repeat = {
      subject: rd.subject,
      side: rd.title ?? rd.subject, // one line beside the track count
      word,
      plays: `${rd.reopenings.length + 1} PLAYS`,
      tracks: tracks.slice(0, 8),
      // The list shows eight at most; say so when there are more.
      count: tracks.length > 8 ? `8 of ${plural(tracks.length, "track")}` : plural(tracks.length, "track"),
      note: `Decided in ${MONTHS[date(rd.firstDate).getUTCMonth()]}, reopened ${times(rd.reopenings.length)}. Coming back isn’t bad: often the facts changed.`,
    };
  }

  // 07: biggest clash. Unresolved first, then the one whose decisions were reopened most.
  const conflicts = r.conflicts
    .map((c) => ({ c, a: get(c.a)!, b: get(c.b)! }))
    .filter((x) => x.a && x.b)
    .sort((x, y) => Number(x.c.resolved) - Number(y.c.resolved) || y.a.reopenings.length + y.b.reopenings.length - (x.a.reopenings.length + x.b.reopenings.length));
  const big = conflicts[0];
  // Two sides of a clash are usually about the same subject, so a long statement is
  // cut at a word, never swapped for the subject: that would read "X vs X".
  const side = (d: Decision, tag: string): ClashSide => ({
    meta: `${tag} · ${dayMon(d.firstDate)} · ${ch(d.channels[0])}`,
    text: line(d),
    size: Math.max(28, Math.min(41, Math.floor(1100 / line(d).length))),
    short: title(d),
    note: `${plural(d.channels.length, "channel")} · ${d.reopenings.length ? `reopened ${times(d.reopenings.length)}` : "never reopened"}`,
    open: openDecision(d),
  });
  const clash = big ? { a: side(big.a, "Decision A"), b: side(big.b, "Decision B"), scope: big.c.scope, state: big.c.resolved ? "Settled" : "Unresolved" } : null;

  // 08: all potential conflicts
  const pc = M.potentialConflicts;
  const clashScopes = new Set(r.conflicts.map((c) => c.scope)).size;
  // The same two decisions can clash in more than one thread. Show each pair of sentences once.
  const seen = new Set<string>();
  const distinct = conflicts.filter(({ a, b }) => {
    const key = [a.statement, b.statement].map((t) => t.trim().toLowerCase()).sort().join("\n");
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  const bouts: Bout[] = distinct.slice(0, 5).map(({ c, a, b }) => ({ head: `${c.scope}${c.resolved ? " · settled" : " · open"}`, scope: c.scope, state: c.resolved ? "Settled" : "Open", a: a.title ?? clip(a.statement, 48), b: b.title ?? clip(b.statement, 48), aOpen: openDecision(a), bOpen: openDecision(b), open: !c.resolved }));

  // 09: still open
  const open = r.decisions.filter((d) => d.state === "open").sort((a, b) => a.reopenings.length - b.reopenings.length || b.firstDate.localeCompare(a.firstDate));
  // Show each decision once: the same sentence can be open in more than one thread.
  // Walk from the most reopened down, so the copy that stays is the most reopened one.
  const seenOpen = new Set<string>();
  const openDistinct = [...open]
    .reverse()
    .filter((d) => {
      const key = d.statement.trim().toLowerCase();
      if (seenOpen.has(key)) return false;
      seenOpen.add(key);
      return true;
    })
    .reverse();
  const openShown = openDistinct.slice(-9);
  const subjectCount = new Map<string, number>();
  for (const d of openShown) subjectCount.set(d.subject, (subjectCount.get(d.subject) ?? 0) + 1);
  const tabText = (d: Decision) => (d.title ?? (subjectCount.get(d.subject) === 1 ? d.subject : d.statement));
  const oldest = get(M.oldestOpen);

  // 10: commitments
  const C = M.commitments;
  const ce = M.evidence.commitments;
  // Every promise is in one part: the checkable ones by what happened, the rest as "other".
  const otherC = Math.max(0, (ce.checkable === undefined ? ce.found + ce.contrary + ce.none : ce.total) - ce.found - ce.contrary - ce.none);
  const partsTotal = Math.max(1, ce.found + ce.contrary + ce.none + otherC);
  const part = (kind: Part["kind"], label: string, k: number, colour: string): Part => ({
    kind,
    label,
    value: n(k),
    width: `${(k / partsTotal) * 100}%`,
    colour,
    open: { key: `c:${kind}`, label: `${label}: ${plural(k, "commitment")}` },
  });
  const split = [
    part("found", "Carried out", ce.found, "var(--c-light)"),
    part("contrary", "Said to be dropped", ce.contrary, "var(--c-accent)"),
    part("none", "No proof found", ce.none, "var(--c-ink-30)"),
    ...(otherC > 0 ? [part("other", "Can’t be checked here", otherC, "var(--c-ink-10)")] : []),
  ];
  // One dot per promise, up to 200 dots. Past that, each dot stands for a few.
  const perDot = Math.max(1, Math.ceil(partsTotal / 200));
  const dots = split.flatMap((p) => {
    const k = { found: ce.found, contrary: ce.contrary, none: ce.none, other: otherC }[p.kind];
    return Array.from({ length: k > 0 ? Math.max(1, Math.round(k / perDot)) : 0 }, () => p.kind);
  });
  const overdue = C.overdueNoEvidence;

  // 11: three to settle
  // Each decision shows once: the same sentence can be picked from more than one thread.
  // Repeats that are dropped are filled in by the next open decisions, most reopened first,
  // so the card keeps as many as the report picked.
  const sameText = (a: Decision, b: Decision) => a.statement.trim().toLowerCase() === b.statement.trim().toLowerCase();
  const picked: Decision[] = [];
  const want = Math.min(3, M.threeToSettle.length);
  const mostReopened = [...openDistinct].reverse();
  for (const d of [...M.threeToSettle.map(get), ...mostReopened]) {
    if (picked.length === want) break;
    if (d && !picked.some((p) => sameText(p, d))) picked.push(d);
  }
  const settle: ToSettle[] = picked.map((d) => {
    // A clash with a decision of the same text is not a clash worth naming.
    const other = r.conflicts
      .filter((c) => !c.resolved && (c.a === d.id || c.b === d.id))
      .map((c) => get(c.a === d.id ? c.b : c.a))
      .find((o): o is Decision => !!o && !sameText(o, d));
    // Long sentences are shown by their subject. When both sides share it, name the other side by its own words.
    const otherText = other && (other.title ?? (headline(other, 60) === headline(d, 60) ? clip(other.statement, 60) : headline(other, 60)));
    const why = other
      ? `Clashes with “${otherText}”`
      : `Open since ${mon(d.firstDate)} · reopened ${times(d.reopenings.length)}`;
    return { id: d.id, text: d.line ?? headline(d, 60), short: d.title, why, clash: !!other, open: openDecision(d) };
  });

  const mq = [
    plural(M.decisionsMade, "decision"),
    plural(r.input.channels.length, "channel"),
    `${n(M.reopened.decisions)} reopened`,
    `${n(M.decisionDebt.open)} still open`,
    plural(C.made, "commitment"),
  ].join(" / ") + " / ";

  // A card with nothing to show is left out, not shown blank.
  const skip = [
    [5, !trail],
    [6, !repeat],
    [7, !big],
    [8, bouts.length === 0],
    [9, open.length === 0],
    [10, C.made === 0],
    [11, settle.length === 0],
  ].flatMap(([i, gone]) => (gone ? [i as number] : []));

  return {
    empty: M.decisionsMade === 0,
    skip,
    picks: {
      peakMonth,
      quietMonth,
      peakDay,
      scopes: M.decisionsByScope.map((x) => x.scope),
      trail: trailD?.id ?? null,
      repeat: rd?.id ?? null,
      clash: big?.c.id ?? null,
    },
    name: r.workspace.name,
    year,
    sample: r.workspace.sample,
    until: untilLabel,
    period: `${dayMon(r.period.since)} – ${dayMon(r.period.until)}`,
    mq,
    read: plural(r.input.messages, "message"),
    total: n(M.decisionsMade),
    o1: odo(n(M.decisionsMade), 0.7),
    chips: M.decisionsByChannel.slice(0, 4).map((c) => ({
      text: `${n(c.count)} ${ch(c.channel)}`,
      open: { key: `ch:${c.channel}`, label: `${ch(c.channel)}: ${plural(c.count, "decision")}` },
    })),
    ticketPool: ticketPool(r.decisions),
    cal: buildCal(r, months, monthly, peakDay, peakMonth, busiestDay),
    peakIntro: peakMonth ? "You decided the most in" : "No decisions found yet.",
    peakMonth: peakMonth ? monthName(peakMonth).toUpperCase() : "",
    peakSize: fit(peakMonth ? monthName(peakMonth) : "", 360, 83),
    peakOpen: peakMonth ? { key: `month:${peakMonth}`, label: `${monthName(peakMonth)}: ${plural(most, "decision")}` } : null,
    busiest: peakDay
      ? {
          n: String(busiestDay),
          text: `on ${DAYS[date(peakDay).getUTCDay()].slice(0, 3)} ${dayMon(peakDay)}, your busiest day`,
          open: { key: `day:${peakDay}`, label: `${dayMon(peakDay)}, your busiest day: ${plural(busiestDay, "decision")}` },
        }
      : { n: "—", text: "no busiest day yet", open: null },
    weekday: peakDay
      ? {
          n: DAYS[topWeekday].slice(0, 3),
          text: "the day of the week with the most decisions",
          open: { key: `wd:${topWeekday}`, label: `${DAYS[topWeekday]}s: ${plural(byWeekday[topWeekday], "decision")}` },
        }
      : { n: "—", text: "no busiest weekday yet", open: null },
    quiet: quietMonth
      ? {
          n: monthName(quietMonth).slice(0, 3),
          text: `quietest full month, with ${monthly[quietAt] ? plural(monthly[quietAt], "decision") : "no decisions"}`,
          open: { key: `month:${quietMonth}`, label: `${monthName(quietMonth)}, the quietest month: ${plural(monthly[quietAt], "decision")}` },
        }
      : { n: n(dayEntries.length), text: `${dayEntries.length === 1 ? "day" : "days"} with at least one decision`, open: null },
    calNote: `Each square is a day. Counted to ${dayMonth(lastDay(months[11]) < r.period.until ? lastDay(months[11]) : r.period.until)}.`,
    scopes: scopes.map((s, i) => {
      const word = s.scope.toUpperCase();
      return {
        no: String(i + 1).padStart(2, "0"),
        label: i === 0 ? plural(s.count, "decision") : n(s.count),
        word,
        open: { key: `scope:${s.scope}`, label: `${s.scope}: ${plural(s.count, "decision")}` },
      };
    }),
    moreScopes: Math.max(0, M.decisionsByScope.length - scopes.length),
    topShare: top ? { lead: `${clip(top.scope, 26)} alone took `, mid: oneIn(top.count, M.decisionsMade), tail: " of your decisions." } : { lead: "", mid: "", tail: "" },
    quarters,
    o4: odo(String(pct), 0.55),
    evidenceLine: ev.checkable === undefined ? "of your decisions had evidence they happened." : "of the decisions we could check were carried out.",
    evidenceNote: `${perTicket === 1 ? "Each ticket is one decision." : `Each ticket is about ${plural(perTicket, "decision")}.`} ${ev.checkable === undefined ? "No evidence found isn’t a failure: some work leaves no trace." : `${plural(Math.max(0, ev.total - checkable), "decision")} with nothing to check aren’t counted.`}`,
    evidenceTickets,
    median: ev.medianDaysToEvidence === null ? { n: "—", text: "no evidence found yet" } : { n: span(ev.medianDaysToEvidence), text: "median from a decision to its first evidence" },
    trail,
    repeat,
    clash,
    o8: odo(n(pc.flagged), 0.65),
    clashLine: `possible ${pc.flagged === 1 ? "clash" : "clashes"}.`,
    clashSub: r.review?.notReviewed ? `In ${plural(clashScopes, "scope")}; not all reviewed yet.` : `In ${plural(clashScopes, "scope")}, each one checked by a person.`,
    bouts,
    clashFoot: `${n(pc.unresolved)} still open, ${n(pc.flagged - pc.unresolved)} settled.`,
    clashMore: pc.flagged > bouts.length ? `+ ${n(pc.flagged - bouts.length)} more` : "",
    clashBoard: [
      { label: "Open", value: n(pc.unresolved) },
      { label: "Settled", value: n(pc.flagged - pc.unresolved) },
      { label: clashScopes === 1 ? "Scope" : "Scopes", value: n(clashScopes) },
    ],
    o9: odo(n(open.length), 0.55),
    openRows: openShown.map((d) => ({ text: tabText(d), count: d.reopenings.length ? `reopened ${d.reopenings.length}×` : "in a clash", open: openDecision(d) })),
    openMore: open.length > openShown.length ? `+ ${n(open.length - openShown.length)} more` : "",
    oldest: oldest ? { title: fitIn(oldest, 40), since: `Oldest · open since ${dayMon(oldest.firstDate)}` } : null,
    oldestOpen: oldest ? openDecision(oldest) : null,
    commitments: {
      made: n(C.made),
      title: `${plural(C.made, "promise")} made,`,
      sub: `${n(C.withEvidence)} carried out.`,
      split,
      dots,
      dotNote: perDot === 1 ? "Each dot is one promise." : `Each dot is about ${plural(perDot, "promise")}.`,
      about: "A promise is something someone said they would do, found in a message.",
      check: overdue > 0 ? `${n(overdue)} ${overdue === 1 ? "is" : "are"} past due with no proof found yet. Worth a quick check.` : "Nothing is past due without proof.",
      checkOpen: overdue > 0 ? { key: "c:overdue", label: `Past due, no proof found: ${plural(overdue, "commitment")}` } : null,
      marqueeA: `${n(C.made)} PROMISES / ${n(C.withEvidence)} CARRIED OUT / ${n(C.overdueNoEvidence)} TO CHECK / `,
      marqueeB: `${n(M.decisionDebt.total)} DECISION DEBT / ${n(M.decisionDebt.open)} OPEN / ${n(M.decisionDebt.conflicts)} IN A CLASH / `,
      from: `From ${plural(r.input.messages, "message")}`,
    },
    settle,
    settleTitle: `${["One", "Two", "Three"][Math.min(settle.length, 3) - 1] ?? "Three"} ${settle.length === 1 ? "call" : "calls"} to`,
    settleNote: "Ranked by times reopened, then age, then how many channels it touched.",
    poster: ([
      { label: "Decisions", value: n(M.decisionsMade) },
      { label: ev.checkable === undefined ? "Evidence found" : "Carried out", value: checkable ? `${pct}%` : "—" },
      { label: "Top scope", value: top?.scope ?? "—" },
      { label: "Busiest month", value: peakMonth ? monthName(peakMonth) : "—" },
      { label: "Still open", value: n(M.decisionDebt.open) },
      { label: "Commitments", value: `${n(C.made)} made, ${n(C.withEvidence)} carried out` },
      { label: "Possible clashes", value: n(pc.flagged) },
      { label: "To first evidence", value: ev.medianDaysToEvidence === null ? "—" : span(ev.medianDaysToEvidence) },
    ] as Stat[]).map((s, i) => ({ ...s, open: skip.includes(POSTER_CARDS[i]) ? undefined : { key: `card:${POSTER_CARDS[i]}`, label: `${s.label}: ${s.value}. Open the card that explains it.` } })),
    debt: `Decision debt: ${n(M.decisionDebt.total)} (${n(M.decisionDebt.open)} open, ${n(M.decisionDebt.conflicts)} in a clash, ${n(M.decisionDebt.overdueCommitments)} past-due promises)`,
    counted: `Read from a Slack export on this computer. Names were hidden before any model saw them.`,
  };
}

/**
 * Places tickets in slots that hold `caps[i]` characters on one line.
 * Narrow slots choose first, taking the longest ticket that still fits;
 * a slot nothing fits gets the shortest ticket left.
 */
export function fitTickets(pool: Ticket[], caps: number[]): Ticket[] {
  const left = pool.slice();
  const out: Ticket[] = new Array(caps.length);
  // With fewer tickets than slots, fill the first slots: cards list them in the
  // order they should fill, so a short pile still looks like a pile.
  const used = caps.slice(0, Math.min(caps.length, pool.length));
  const order = used.map((c, i) => [c, i] as const).sort((a, b) => a[0] - b[0]);
  for (const [cap, slot] of order) {
    if (left.length === 0) break;
    let best = -1;
    for (let j = 0; j < left.length; j++) {
      const len = left[j].text.length;
      if (len <= cap && (best < 0 || len > left[best].text.length)) best = j;
    }
    if (best < 0) best = left.reduce((b, t, j) => (t.text.length < left[b].text.length ? j : b), 0);
    out[slot] = left.splice(best, 1)[0];
  }
  return out;
}

/** Font size for a statement that may run to two or three lines: shorter text, bigger type. */
export function clashSize(text: string, k: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, Math.floor(k / Math.max(1, text.length))));
}

/** The items that pass `ok`, when there are at least `k` of them; else all. */
function prefer<T>(xs: T[], ok: (x: T) => boolean, k: number): T[] {
  const kept = xs.filter(ok);
  return kept.length >= k ? kept : xs;
}

/** Short decisions spread through the year, at least 13 when the report has them. Titles not cut short come first. */
function ticketPool(ds: Decision[]): Ticket[] {
  const short = prefer(
    ds.filter((d) => title(d).length <= 26),
    (d) => !title(d).endsWith("…"),
    13,
  );
  const pool =
    short.length >= 13
      ? short
      : [...ds].sort((a, b) => title(a).length - title(b).length).slice(0, 13).sort((a, b) => a.firstDate.localeCompare(b.firstDate));
  return pickSpread(pool, 28).map((d) => ({ tag: `${cut(ch(d.channels[0]), 22)} · ${dayMon(d.firstDate)}`, text: title(d), open: openDecision(d) }));
}

/** `k` decisions spread evenly through the year. */
function pickSpread(ds: Decision[], k: number): Decision[] {
  if (ds.length <= k) return ds;
  return Array.from({ length: k }, (_, i) => ds[Math.floor(((i + 0.5) * ds.length) / k)]);
}
