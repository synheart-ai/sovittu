/** What was said about one decision or commitment, in the order it happened. */
import type { Reopening, Report, SourceRef } from "../../contract/report";
import { isPromise, longDay, type Entry } from "./facts";
import { readQuote, type Quote } from "./quote";

export type Tag = "proof" | "against" | "back";
export interface Said {
  ref: SourceRef;
  quote: Quote;
  tag?: Tag;
}

export type Line =
  | { kind: "day"; label: string }
  | { kind: "change"; index: number; reopening: Reopening }
  | { kind: "message"; said: Said; more: boolean }
  | { kind: "events"; said: Said[] };

/** Within this many seconds, the same person's next message needs no name again. */
const RUN = 5 * 60;
export const APPS = new Set(["GitHub", "Linear"]);

/** Everyone who wrote one of the saved messages. Names only: nothing is counted. */
export function authorNames(r: Report): Set<string> {
  const refs = [
    ...r.decisions.flatMap((d) => [...d.sources, ...d.evidence.sources, ...d.reopenings.flatMap((o) => o.sources)]),
    ...r.commitments.flatMap((c) => [...c.sources, ...c.evidence.sources]),
  ];
  return new Set(refs.map((s) => readQuote(s.excerpt).author).filter(Boolean));
}

export function said(x: Entry): { lines: Line[]; people: string[]; count: number } {
  const refs = new Map<string, { ref: SourceRef; tag?: Tag }>();
  const add = (ref: SourceRef, tag?: Tag) => {
    const key = `${ref.channel}|${ref.ts}`;
    const had = refs.get(key);
    if (!had) refs.set(key, { ref, tag });
    else if (tag === "back" || !had.tag) had.tag = tag;
  };
  const reopenings = isPromise(x) ? [] : x.reopenings;
  x.sources.forEach((r) => add(r));
  x.evidence.sources.forEach((r) => add(r, x.evidence.state === "contrary" ? "against" : "proof"));
  reopenings.forEach((o) => o.sources.forEach((r) => add(r, "back")));

  const messages: Said[] = [...refs.values()].map(({ ref, tag }) => ({ ref, tag, quote: readQuote(ref.excerpt) })).sort((a, b) => Number(a.ref.ts) - Number(b.ref.ts));

  // What changed sits where it happened, just before the message that changed it.
  const changes = reopenings.map((reopening, index) => ({
    at: reopening.sources.length ? Math.min(...reopening.sources.map((r) => Number(r.ts))) : Date.parse(`${reopening.date}T00:00:00Z`) / 1000,
    line: { kind: "change", index, reopening } as const,
  }));
  const inOrder = [...changes, ...messages.map((m) => ({ at: Number(m.ref.ts), message: m }))].sort((a, b) => a.at - b.at);

  const lines: Line[] = [];
  let day = "";
  let last: Said | null = null;
  let events: Said[] | null = null;
  const onDay = (at: number) => {
    const label = longDay(at);
    if (label === day) return;
    day = label;
    last = null;
    lines.push({ kind: "day", label });
  };
  for (const item of inOrder) {
    const m: Said | null = "message" in item ? item.message : null;
    if (m?.quote.kind === "event") {
      // A run of events from one app reads as one post.
      if (events && events[0].quote.author === m.quote.author) {
        events.push(m);
        continue;
      }
      onDay(item.at);
      events = [m];
      last = null;
      lines.push({ kind: "events", said: events });
      continue;
    }
    events = null;
    onDay(item.at);
    if ("line" in item) {
      lines.push(item.line);
      last = null;
      continue;
    }
    const next = item.message;
    const before: Said | null = last;
    // Like Slack: when the same person keeps typing, their name is not repeated.
    const more =
      !!before && !next.tag && next.quote.kind === "chat" && before.quote.kind === "chat" && next.quote.author !== "" && before.quote.author === next.quote.author && before.ref.channel === next.ref.channel && item.at - Number(before.ref.ts) < RUN;
    lines.push({ kind: "message", said: next, more });
    last = next;
  }

  const people = [...new Set(messages.map((m) => (m.quote.kind === "event" ? "" : m.quote.author)).filter((a) => a && !APPS.has(a)))];
  return { lines, people, count: messages.length };
}
