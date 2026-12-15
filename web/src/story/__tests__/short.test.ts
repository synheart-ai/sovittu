import { describe, expect, it } from "vitest";
import sample from "../../../fixtures/sample-report.json";
import type { Decision, Report } from "../../contract/report";
import { buildModel } from "../model";

const base = sample as Report;

/** Every decision gets a recognisable short form, and every reopening a line. */
const withShort = (r: Report): Report => ({
  ...r,
  decisions: r.decisions.map((d) => ({
    ...d,
    title: `T ${d.id}`,
    line: `L ${d.id}`,
    reopenings: d.reopenings.map((x, i) => ({ ...x, line: `RL ${d.id} ${i}` })),
  })),
});
const without = (r: Report): Report => ({
  ...r,
  decisions: r.decisions.map((d) => {
    const { title: _t, line: _l, ...rest } = d;
    return { ...rest, reopenings: d.reopenings.map(({ line: _x, ...x }) => x) } as Decision;
  }),
});

const get = (r: Report, id: string) => r.decisions.find((d) => d.id === id)!;

describe("short forms in the story model", () => {
  const rs = withShort(base);
  const s = buildModel(rs);
  const plain = buildModel(without(base));

  it("shows tickets by title", () => {
    expect(s.evidenceTickets.length).toBeGreaterThan(0);
    for (const t of s.evidenceTickets) expect(t.text).toBe(`T ${t.id}`);
  });

  it("falls back to a short statement, else the subject, when the short forms are absent", () => {
    for (const t of plain.evidenceTickets) {
      const d = get(base, t.id);
      const statement = d.statement.replace(/[.!?\s]+$/, "");
      const subject = /^[a-z]+(?![\w.])/.test(d.subject) ? d.subject[0].toUpperCase() + d.subject.slice(1) : d.subject;
      if (statement.length <= 28) expect(t.text).toBe(statement);
      else expect(t.text.endsWith("…") ? subject.startsWith(t.text.slice(0, -1)) : t.text === subject).toBe(true);
      expect(t.text.length).toBeLessThanOrEqual(29);
    }
  });

  it("names the open list tabs by title", () => {
    expect(s.openRows.length).toBeGreaterThan(0);
    for (const row of s.openRows) expect(row.text).toMatch(/^T /);
    for (const row of plain.openRows) expect(row.text).not.toMatch(/^T /);
  });

  it("clash sides use line as text and title as short", () => {
    expect(s.clash).not.toBeNull();
    for (const side of [s.clash!.a, s.clash!.b]) {
      expect(side.text).toMatch(/^L /);
      expect(side.short).toMatch(/^T /);
      expect(side.size).toBeGreaterThanOrEqual(28);
      expect(side.size).toBeLessThanOrEqual(41);
    }
  });

  it("clash sides fall back to the clipped statement, with a short that is shorter or equal", () => {
    for (const side of [plain.clash!.a, plain.clash!.b]) {
      expect(side.text.length).toBeLessThanOrEqual(65);
      expect(side.short.length).toBeLessThanOrEqual(29);
      expect(side.short.length).toBeLessThanOrEqual(side.text.length);
      expect(side.text).not.toMatch(/^L /);
    }
  });

  it("repeat: side is the title, tracks use line, reopening tracks use their line", () => {
    const id = base.metrics.reopened.ranking[0];
    const d = get(rs, id);
    expect(s.repeat!.side).toBe(`T ${id}`);
    expect(s.repeat!.tracks[0].text).toBe(`L ${id}`);
    d.reopenings.slice(0, 7).forEach((x, i) => expect(s.repeat!.tracks[i + 1].text).toBe(x.line));
    // the opened label keeps the full words
    expect(s.repeat!.tracks[1].open.label).toBe(d.reopenings[0].summary);
  });

  it("repeat falls back: side is the subject, reopening text is the summary", () => {
    const id = base.metrics.reopened.ranking[0];
    const d = get(base, id);
    expect(plain.repeat!.side).toBe(d.subject);
    d.reopenings.slice(0, 7).forEach((x, i) => expect(plain.repeat!.tracks[i + 1].text).toBe(x.summary));
  });

  it("a reopening without a line uses its summary even when the decision has short forms", () => {
    const id = base.metrics.reopened.ranking[0];
    const r = withShort(base);
    const d = get(r, id);
    delete d.reopenings[0].line;
    expect(buildModel(r).repeat!.tracks[1].text).toBe(d.reopenings[0].summary);
  });

  it("trail via shows the first channel and a +N count for several channels", () => {
    const t = s.trail;
    if (!t) return;
    expect(t.via).not.toContain(",");
    expect(t.via).toMatch(/^Seen in [^·+]+?( \+\d+)?( · proof in .+)?$/);
    const d = rs.decisions.find((x) => `“` + `L ${x.id}`.replace(/[.!?]$/, "") + `.”` === t.quote)!;
    expect(d).toBeDefined();
    const extra = d.channels.length - 1;
    if (extra > 0) expect(t.via).toContain(` +${extra}`);
    else expect(t.via).not.toMatch(/ \+\d/);
  });

  it("trail via counts extra channels", () => {
    const r = withShort(base);
    const probe = buildModel(r).trail;
    if (!probe) return;
    const d = r.decisions.find((x) => probe.quote === `“L ${x.id}.”`)!;
    d.channels = ["eng", "ops", "sales", "legal"];
    const t = buildModel(r).trail!;
    expect(t.via).toMatch(/^Seen in \S.* \+3/);
    // the trail picks the widest reach, so a lone channel may pick another decision: check the one it shows
    d.channels = ["eng"];
    const one = buildModel(r).trail!;
    const shown = r.decisions.find((x) => one.quote === `“L ${x.id}.”`)!;
    expect(one.via).toMatch(shown.channels.length > 1 ? /\+\d/ : /^[^+]*$/);
  });

  it("trail quote ends with a single full stop and never an ellipsis from clipping the line", () => {
    for (const m of [s, plain]) {
      if (!m.trail) continue;
      expect(m.trail.quote).toMatch(/^“[^”]*[^.!?]\.”$/);
    }
    expect(s.trail?.quote).toMatch(/^“L /);
  });

  it("oldest open uses the line when it fits 40 characters, else the title", () => {
    const o = s.oldest!;
    expect(o.title).toBe(`L ${base.metrics.oldestOpen}`); // "L D-x" is short
    const r = withShort(base);
    const d = get(r, base.metrics.oldestOpen!);
    d.line = "A line that is well over forty characters long";
    expect(buildModel(r).oldest!.title).toBe(d.title);
  });

  it("bouts and the open list use title when present", () => {
    for (const b of s.bouts) {
      expect(b.a).toMatch(/^T /);
      expect(b.b).toMatch(/^T /);
    }
  });

  it("keeps the full statements for what opens (the player reads the words)", () => {
    const t = s.evidenceTickets[0];
    expect(t.open.label).toContain(get(base, t.id).statement);
  });
});

describe("old reports without short forms", () => {
  it("build without throwing and without undefined text anywhere", () => {
    const m = buildModel(without(base));
    const text = JSON.stringify(m);
    expect(text).not.toContain("undefined");
    expect(m.clash!.a.short.length).toBeGreaterThan(0);
  });

  it("builds the same with an unchanged report as the old fixture would", () => {
    // the sample carries no short forms, so removing them changes nothing
    expect(buildModel(without(base))).toEqual(buildModel(base));
  });
});
