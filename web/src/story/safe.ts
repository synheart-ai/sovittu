// The safe copy of a report, for images that leave the browser.
//
// Every number stays, and so do the decisions and their scopes: that is what the
// images are about. Everything else that names something about the company is
// swapped for a plain stand-in: the workspace, promises, channels, repositories,
// evidence labels such as PR numbers, quotes and ids. The swap happens on the report,
// before the story is built, so every card and every sentence is made from the
// stand-ins. A test checks that no original text gets through.

import type { Evidence, Report, SourceRef } from "../contract/report";

/** a, b, … z, aa, ab, … */
function letters(i: number): string {
  let s = "";
  for (let k = i + 1; k > 0; k = Math.floor((k - 1) / 26)) s = String.fromCharCode(97 + ((k - 1) % 26)) + s;
  return s;
}

/** Gives each original value one stand-in, the same every time it is asked for. */
function namer(make: (i: number) => string) {
  const seen = new Map<string, string>();
  return (value: string) => {
    let out = seen.get(value);
    if (out === undefined) {
      out = make(seen.size);
      seen.set(value, out);
    }
    return out;
  };
}

const EVIDENCE_LABEL: Record<NonNullable<Evidence["kind"]>, string> = {
  pull_request: "A pull request merged",
  issue: "An issue closed",
  deploy: "A deploy",
  reply: "A reply",
};

export function safeReport(r: Report): Report {
  const channel = namer((i) => `channel-${letters(i)}`);
  const decisionId = namer((i) => `DEC${i + 1}`);
  const commitmentId = namer((i) => `PRM${i + 1}`);
  const conflictId = namer((i) => `CLS${i + 1}`);

  // Channels are lettered biggest first, so "channel-a" leads.
  for (const c of r.metrics.decisionsByChannel) channel(c.channel);
  r.decisions.forEach((d) => decisionId(d.id));

  const source = (s: SourceRef): SourceRef => ({ channel: channel(s.channel), ts: s.ts });
  const evidence = (e: Evidence): Evidence => ({
    state: e.state,
    ...(e.status ? { status: e.status } : {}), // a fixed word; the tool named for "outside" is dropped
    ...(e.date ? { date: e.date } : {}),
    ...(e.kind ? { kind: e.kind, label: EVIDENCE_LABEL[e.kind] } : {}),
    sources: e.sources.map(source),
  });

  // Questions and what shipped are for the private explorer, never a shared story.
  const { questions: _q, shipped: _s, ...rest } = r;
  return {
    ...rest,
    workspace: { name: "Your team", sample: r.workspace.sample },
    input: {
      ...r.input,
      channels: r.input.channels.map(channel),
      excludedChannels: r.input.excludedChannels.map(channel),
    },
    decisions: r.decisions.map((d) => ({
      ...d,
      id: decisionId(d.id),
      channels: d.channels.map(channel),
      reopenings: d.reopenings.map(({ line: _line, ...o }) => ({ ...o, summary: "A later message", channel: channel(o.channel), sources: o.sources.map(source) })),
      evidence: evidence(d.evidence),
      sources: d.sources.map(source),
    })),
    commitments: r.commitments.map(({ title: _t, line: _l, ...c }, i) => ({
      ...c,
      id: commitmentId(c.id),
      what: `Promise ${i + 1}`,
      evidence: evidence(c.evidence),
      sources: c.sources.map(source),
    })),
    conflicts: r.conflicts.map((c) => ({ ...c, id: conflictId(c.id), a: decisionId(c.a), b: decisionId(c.b), scope: c.scope })),
    metrics: {
      ...r.metrics,
      decisionsByChannel: r.metrics.decisionsByChannel.map((c) => ({ ...c, channel: channel(c.channel) })),
      reopened: { ...r.metrics.reopened, ranking: r.metrics.reopened.ranking.map(decisionId) },
      oldestOpen: r.metrics.oldestOpen === null ? null : decisionId(r.metrics.oldestOpen),
      threeToSettle: r.metrics.threeToSettle.map(decisionId),
    },
  };
}
