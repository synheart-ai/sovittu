/** What the detail box says about a decision or commitment, worked out from the report. */
import type { Commitment, Decision, IsoDate, Report } from "../../contract/report";
import { ch } from "../model";
import type { SourceGroup } from "../sources";
import { statusOf } from "../status";

export type Entry = Decision | Commitment;
export const isPromise = (x: Entry): x is Commitment => "what" in x;
export const textOf = (x: Entry) => (isPromise(x) ? x.what : x.statement);

// Days and times are in UTC, as the story's dates are.
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const atDay = (iso: IsoDate) => new Date(iso + "T00:00:00Z");
const atTs = (ts: string | number) => new Date(Number(ts) * 1000);
const short = (d: Date) => `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()].slice(0, 3)}`;
const two = (k: number) => String(k).padStart(2, "0");
const count = (k: number, one: string) => `${k.toLocaleString("en-US")} ${one}${k === 1 ? "" : "s"}`;

export const shortDate = (iso: IsoDate) => short(atDay(iso));
export const shortDay = (ts: string | number) => short(atTs(ts));
export const clock = (ts: string | number) => `${two(atTs(ts).getUTCHours())}:${two(atTs(ts).getUTCMinutes())}`;
export const longDay = (ts: string | number) => {
  const d = atTs(ts);
  return `${DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
};

export type Tone = "ok" | "warn" | "";

/** Words for a status with no proof either way: what it means, never just "none". */
const NO_PROOF: Record<string, { value: string; sub: string; label: string }> = {
  not_found: { value: "None", sub: "nothing found", label: "No proof" },
  outside: { value: "Elsewhere", sub: "in a tool not read", label: "Proof elsewhere" },
  too_early: { value: "Too early", sub: "made near the end", label: "Too early" },
  no_action: { value: "None needed", sub: "nothing to carry out", label: "Nothing to do" },
  not_decision: { value: "—", sub: "not a decision", label: "Not a decision" },
  not_checked: { value: "—", sub: "not checked yet", label: "Not checked" },
};
const noProof = (x: Entry) => {
  const w = NO_PROOF[statusOf(x)] ?? NO_PROOF.not_found;
  return statusOf(x) === "outside" && x.evidence.outsideTool ? { ...w, sub: `in ${x.evidence.outsideTool}` } : w;
};

export function status(x: Entry): { label: string; tone: Tone } {
  const st = statusOf(x);
  if (isPromise(x)) {
    if (x.overdueNoEvidence) return { label: "Past due", tone: "warn" };
    if (st === "done") return { label: "Done", tone: "ok" };
    return st === "reversed" ? { label: "Dropped", tone: "warn" } : { label: noProof(x).label, tone: "" };
  }
  if (x.state === "open") return { label: "Open", tone: "warn" };
  if (st === "done") return { label: "Done", tone: "ok" };
  return st === "reversed" ? { label: "Reversed", tone: "warn" } : { label: noProof(x).label, tone: "" };
}

const OPEN_REASON = { reopened: "Reopened and not settled since.", conflict: "In a possible clash.", unsettled: "Marked unsettled in review." };

/** Why an open decision is open. A clash is not repeated when it has its own line. */
export function openLine(x: Entry, hasClashLine: boolean): string {
  if (isPromise(x) || x.state !== "open" || !x.openReason) return "";
  return x.openReason === "conflict" && hasClashLine ? "" : OPEN_REASON[x.openReason];
}

export function clashes(x: Entry, r: Report): { other: Decision; resolved: boolean }[] {
  return r.conflicts.flatMap((c) => {
    if (c.a !== x.id && c.b !== x.id) return [];
    const other = r.decisions.find((d) => d.id === (c.a === x.id ? c.b : c.a));
    return other ? [{ other, resolved: c.resolved }] : [];
  });
}

/** Where a field jumps to in the messages. */
export type Jump = "said" | "proof" | "against" | { change: number };
export interface Field {
  label: string;
  value: string;
  sub: string;
  tone: Tone;
  jump?: Jump;
}

const CAME_BACK = { revisit: "revisited", revise: "revised", reverse: "reversed", question: "questioned" };

function proof(x: Entry): Field {
  const ev = x.evidence;
  if (ev.state === "found") {
    const label = ev.label ?? "Found";
    const pr = label.match(/^PR (#\d+)/);
    const value = pr ? `PR ${pr[1]}` : (label.match(/^Issue (\S+) linked/)?.[1] ?? label.replace(/:.*$/, ""));
    const days = ev.date ? Math.round((atDay(ev.date).getTime() - atDay(x.firstDate).getTime()) / 86_400_000) : null;
    const sub = days === null ? "" : days <= 0 ? "same day" : `${count(days, "day")} later`;
    return { label: "Proof", value, sub, tone: "ok", jump: "proof" };
  }
  if (ev.state === "contrary") {
    const first = ev.sources[0];
    return { label: "Proof", value: isPromise(x) ? "Dropped" : "Reversed", sub: first ? `on ${shortDay(first.ts)}` : "", tone: "warn", jump: first ? "against" : undefined };
  }
  const w = noProof(x);
  return { label: "Proof", value: w.value, sub: w.sub, tone: "" };
}

/** The three stops that sum up a decision or a commitment. */
export function fields(x: Entry): Field[] {
  const first = shortDate(x.firstDate);
  if (isPromise(x)) {
    const channel = x.sources[0] ? ch(x.sources[0].channel) : "";
    return [
      { label: "Promised", value: first, sub: channel, tone: "", jump: "said" },
      { label: "Due", value: x.dueDate ? shortDate(x.dueDate) : "No date", sub: x.overdueNoEvidence ? "past due" : "", tone: x.overdueNoEvidence ? "warn" : "" },
      proof(x),
    ];
  }
  const more = x.channels.length - 1;
  const channel = x.channels[0] ? ch(x.channels[0]) + (more > 0 ? ` +${more}` : "") : "";
  const back = x.reopenings.length;
  const last = x.reopenings[back - 1];
  return [
    { label: "Decided", value: first, sub: channel, tone: "", jump: "said" },
    proof(x),
    last
      ? { label: "Came back", value: shortDate(last.date), sub: CAME_BACK[last.kind] + (back > 1 ? `, ${back} times` : ""), tone: "warn", jump: { change: back - 1 } }
      : { label: "Came back", value: "No", sub: "not reopened", tone: "" },
  ];
}

export interface ListGroup {
  title: string;
  items: Entry[];
}

/** The list's groups. One long list in date order reads better split by month. */
export function listGroups(groups: SourceGroup[]): ListGroup[] {
  const out = groups.map((g) => ({ title: g.title, items: g.items.flatMap((i) => (i.entry ? [i.entry] : [])) })).filter((g) => g.items.length > 0);
  if (out.length !== 1 || out[0].items.length <= 12) return out;
  const all = out[0].items;
  // A list sorted some other way, such as by how often it came back, keeps its order.
  if (all.some((x, i) => i > 0 && x.firstDate < all[i - 1].firstDate)) return out;
  const years = new Set(all.map((x) => x.firstDate.slice(0, 4))).size > 1;
  const months = new Map<string, Entry[]>();
  for (const x of all) {
    const key = x.firstDate.slice(0, 7);
    months.set(key, [...(months.get(key) ?? []), x]);
  }
  return [...months].map(([key, items]) => ({ title: MONTHS[Number(key.slice(5)) - 1] + (years ? ` ${key.slice(0, 4)}` : ""), items }));
}
