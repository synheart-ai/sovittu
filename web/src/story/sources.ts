import type { Commitment, Decision, Report } from "../contract/report";
import { STATUS_ORDER, STATUS_TITLE, statusOf } from "./status";
import { ch, POSTER_CARDS, type StoryModel } from "./model";


/**
 * "Every number has a source": what each card counted, as lists of
 * decisions and commitments. The detail box shows each with its messages.
 */

export interface SourceItem {
  key: string;
  title: string;
  /** The decision or commitment this item is. */
  entry?: Decision | Commitment;
  /** A line under the title, for channels and poster numbers. */
  meta?: string;
  /** Why it is one of the "Three to settle". */
  note?: string;
  /** For the poster: the card that explains this number. */
  goTo?: number;
}
export interface SourceGroup {
  title: string;
  items: SourceItem[];
}
export interface CardSources {
  title: string;
  intro: string;
  groups: SourceGroup[];
  /** Which reopening of the decision was opened. */
  jump?: number;
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const n = (k: number) => k.toLocaleString("en-US");
const day = (iso: string) => {
  const d = new Date(iso + "T00:00:00Z");
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;
};
const byDate = (a: { firstDate: string }, b: { firstDate: string }) => a.firstDate.localeCompare(b.firstDate);

const REOPEN: Record<string, string> = { revisit: "Revisited", revise: "Revised", reverse: "Reversed", question: "Questioned" };

const decisionItem = (d: Decision, note?: string): SourceItem => ({ key: d.id, title: d.statement, entry: d, note });
const commitmentItem = (c: Commitment): SourceItem => ({ key: c.id, title: c.what, entry: c });

const group = (title: string, ds: Decision[]): SourceGroup => ({ title, items: ds.map((d) => decisionItem(d)) });

/** Sources for one card, or null when the card has no numbers. */
export function cardSources(card: number, r: Report, m: StoryModel): CardSources | null {
  const M = r.metrics;
  const ds = [...r.decisions].sort(byDate);
  const get = (id: string | null) => (id ? r.decisions.find((d) => d.id === id) : undefined);
  // Months as "YYYY-MM", so a report that crosses a year keeps its Januaries apart.
  const inMonth = (k: string) => ds.filter((d) => d.firstDate.startsWith(k));
  const yms = [...new Set(ds.map((d) => d.firstDate.slice(0, 7)))];
  const years = new Set(yms.map((k) => k.slice(0, 4))).size > 1;
  const monthTitle = (k: string) => MONTHS[Number(k.slice(5, 7)) - 1] + (years ? ` ${k.slice(0, 4)}` : "");

  switch (card) {
    case 0: {
      const count = new Map(M.decisionsByChannel.map((c) => [c.channel, c.count]));
      return {
        title: "How the year was read",
        intro: `${n(r.input.messages)} messages from ${n(r.input.channels.length)} channels, ${day(r.period.since)} to ${day(r.period.until)}. Names were replaced before any model saw them. The model found ${n(r.input.candidates)} candidates. ${r.review?.notReviewed ? `${n(M.decisionsMade)} decisions are counted; ${n(r.review.notReviewed)} items are not reviewed yet.` : `${n(M.decisionsMade)} were kept after review.`}`,
        groups: [
          {
            title: "Channels read",
            items: r.input.channels.map((c) => ({ key: c, title: ch(c), meta: `${n(count.get(c) ?? 0)} ${count.get(c) === 1 ? "decision" : "decisions"}` })),
          },
          {
            title: "Channels left out",
            items: r.input.excludedChannels.map((c) => ({ key: c, title: ch(c), meta: "Not read" })),
          },
        ],
      };
    }
    case 1:
      return {
        title: `All ${n(M.decisionsMade)} decisions`,
        intro: "Every decision kept after review, oldest first.",
        groups: yms.map((k) => group(monthTitle(k), inMonth(k))),
      };
    case 2: {
      const p = m.picks;
      const groups: SourceGroup[] = [];
      if (p.peakMonth) groups.push(group(`Decided in ${monthTitle(p.peakMonth)}`, inMonth(p.peakMonth)));
      if (p.peakDay) groups.push(group(`Busiest day, ${day(p.peakDay)}`, ds.filter((d) => d.firstDate === p.peakDay)));
      if (p.quietMonth) groups.push(group(`Quietest full month, ${monthTitle(p.quietMonth)}`, inMonth(p.quietMonth)));
      return { title: "Your rhythm", intro: "A decision counts on the day it was first made.", groups };
    }
    case 3:
      return {
        title: "Top scopes",
        intro: "A scope is what a decision is about. Each decision has one.",
        groups: m.picks.scopes.map((s) => group(s, ds.filter((d) => d.scope === s))),
      };
    case 4:
      return {
        title: "Evidence",
        intro: "Evidence is a pull request, issue, deploy or reply that shows a decision happened. Every decision has one status; the share counts only those whose proof could be checked.",
        groups: STATUS_ORDER.map((st) => group(STATUS_TITLE[st], ds.filter((d) => statusOf(d) === st))).filter((g) => g.items.length > 0),
      };
    case 5: {
      const d = get(m.picks.trail);
      if (!d) return null;
      return { title: "The clearest trail", intro: "Evidence found, never reopened, and seen in the most channels.", groups: [group(d.scope, [d])] };
    }
    case 6: {
      const d = get(m.picks.repeat);
      if (!d) return null;
      const rest = M.reopened.ranking.slice(1).map((id) => get(id)).filter((x): x is Decision => !!x);
      return {
        title: "Reopened most",
        intro: "A decision is reopened when someone revisits, revises, reverses or questions it after it was made.",
        groups: [group("Most reopened", [d]), group("Also reopened", rest)].filter((g) => g.items.length > 0),
      };
    }
    case 7: {
      const c = r.conflicts.find((x) => x.id === m.picks.clash);
      const a = get(c?.a ?? null);
      const b = get(c?.b ?? null);
      if (!c || !a || !b) return null;
      return {
        title: "The biggest clash",
        intro: "Two decisions in one scope that may not both be true. A person checks each one.",
        groups: [group(`${c.scope} · ${c.resolved ? "settled" : "open"}`, [a, b])],
      };
    }
    case 8:
      return {
        title: "Possible clashes",
        intro: "Pairs of decisions in one scope that may not both be true.",
        groups: r.conflicts.map((c) => group(`${c.scope} · ${c.resolved ? "settled" : "open"}`, [get(c.a), get(c.b)].filter((x): x is Decision => !!x))),
      };
    case 9:
      return {
        title: "Still open",
        intro: "Open means reopened or in a possible clash, and not settled since.",
        groups: [group("Open", ds.filter((d) => d.state === "open").sort((a, b) => b.reopenings.length - a.reopenings.length || byDate(a, b)))],
      };
    case 10: {
      const cs = [...r.commitments].sort(byDate);
      const mk = (title: string, xs: Commitment[]): SourceGroup => ({ title, items: xs.map(commitmentItem) });
      return {
        title: "Commitments",
        intro: "A commitment is a promise to do something, made in a message.",
        groups: [
          mk("Past due, no proof found", cs.filter((c) => c.overdueNoEvidence)),
          ...STATUS_ORDER.map((st) => mk(STATUS_TITLE[st], cs.filter((c) => statusOf(c) === st && !c.overdueNoEvidence))),
        ].filter((g) => g.items.length > 0),
      };
    }
    case 11: {
      return {
        title: "Three to settle",
        intro: m.settleNote,
        groups: [
          {
            title: "Settle these first",
            // The same decisions as the boxes on the card.
            items: m.settle
              .map((s) => {
                const d = get(s.id);
                // A clash gets its own line in the box, so only the other reason is repeated.
                return d ? decisionItem(d, s.clash ? undefined : s.why) : null;
              })
              .filter((x): x is SourceItem => !!x),
          },
        ],
      };
    }
    case 13:
      return {
        title: "Where these numbers come from",
        intro: "Each number is explained on one card. Open it to see the decisions behind it.",
        groups: [{ title: "The poster", items: m.poster.map((s, i) => ({ key: s.label, title: s.value, meta: s.label, goTo: POSTER_CARDS[i] })) }],
      };
    default:
      return null;
  }
}


/**
 * Details for one item clicked on a card, from the key the model gave it
 * (see Open in model.ts). Null when the key matches nothing in the report.
 */
export function detailSources(key: string, r: Report): CardSources | null {
  const cut = key.indexOf(":");
  const kind = key.slice(0, cut);
  const arg = key.slice(cut + 1);
  const ds = [...r.decisions].sort(byDate);
  const get = (id: string) => r.decisions.find((d) => d.id === id);
  const at = (iso: string) => new Date(iso + "T00:00:00Z");
  const list = (title: string, intro: string, xs: Decision[], name: string): CardSources | null =>
    xs.length ? { title, intro, groups: [group(name, xs)] } : null;

  switch (kind) {
    case "d": {
      const d = get(arg);
      if (!d) return null;
      return { title: d.subject, intro: "The decision, its evidence and the Slack messages it came from.", groups: [group(d.scope, [d])] };
    }
    case "r": {
      const end = arg.lastIndexOf(":");
      const d = get(arg.slice(0, end));
      const i = Number(arg.slice(end + 1));
      const re = d?.reopenings[i];
      if (!d || !re) return null;
      return { title: `${REOPEN[re.kind] ?? "Reopened"} ${day(re.date)}`, intro: "A later message came back to this decision.", groups: [group(d.scope, [d])], jump: i };
    }
    case "scope":
      return list(arg, "A scope is what a decision is about. Each decision has one.", ds.filter((d) => d.scope === arg), "Decisions");
    case "q": {
      // "YYYY-MM:scope", the quarter's first month and its top scope.
      const start = arg.slice(0, 7);
      const scope = arg.slice(8);
      const first = Number(start.slice(0, 4)) * 12 + Number(start.slice(5, 7)) - 1;
      const no = (iso: string) => Number(iso.slice(0, 4)) * 12 + Number(iso.slice(5, 7)) - 1;
      const xs = ds.filter((d) => d.scope === scope && no(d.firstDate) >= first && no(d.firstDate) <= first + 2);
      const span = `${MONTHS[first % 12]} to ${MONTHS[(first + 2) % 12]}`;
      return list(`${scope}, ${span}`, `The top scope from ${span}.`, xs, "Decisions");
    }
    case "ch":
      return list(ch(arg), `Decisions first seen in ${ch(arg)}.`, ds.filter((d) => d.channels[0] === arg), "Decisions");
    case "month": {
      const name = MONTHS[Number(arg.slice(5, 7)) - 1] ?? arg;
      return list(name, "A decision counts in the month it was first made.", ds.filter((d) => d.firstDate.startsWith(arg)), `Decided in ${name}`);
    }
    case "day":
      return list(day(arg), "Decisions first made on this day.", ds.filter((d) => d.firstDate === arg), "Decisions");
    case "wd": {
      const k = Number(arg);
      return list(`${DAYS[k]}s`, `Decisions first made on a ${DAYS[k]}.`, ds.filter((d) => at(d.firstDate).getUTCDay() === k), "Decisions");
    }
    case "c": {
      const cs = [...r.commitments].sort(byDate);
      const pick: Record<string, [string, Commitment[]]> = {
        all: ["All commitments", cs],
        found: ["Carried out", cs.filter((c) => statusOf(c) === "done")],
        none: ["No proof found", cs.filter((c) => statusOf(c) === "not_found")],
        contrary: ["Said to be dropped", cs.filter((c) => statusOf(c) === "reversed")],
        other: ["Can’t be checked here", cs.filter((c) => !["done", "reversed", "not_found"].includes(statusOf(c)))],
        overdue: ["Past due, no proof found", cs.filter((c) => c.overdueNoEvidence)],
      };
      const hit = pick[arg];
      if (!hit || hit[1].length === 0) return null;
      const intro =
        arg === "overdue"
          ? "Past the due date with no evidence. This is a prompt to check, not a finding that it was missed."
          : "A commitment is a promise to do something, made in a message.";
      return { title: hit[0], intro, groups: [{ title: "Commitments", items: hit[1].map(commitmentItem) }] };
    }
    default:
      return null;
  }
}
