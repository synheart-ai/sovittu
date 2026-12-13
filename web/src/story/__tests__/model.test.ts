import { describe, expect, it } from "vitest";
import sample from "../../../fixtures/sample-report.json";
import type { Report } from "../../contract/report";
import { bandType, buildModel } from "../model";
import { cardSources } from "../sources";

const report = sample as Report;
const m = buildModel(report);

describe("story model", () => {
  it("shows the metrics as computed, never new numbers", () => {
    const M = report.metrics;
    expect(m.total).toBe(String(M.decisionsMade));
    expect(m.read).toBe("6,210 messages");
    expect(m.poster[4].value).toBe(String(M.decisionDebt.open));
    expect(m.poster[6].value).toBe(String(M.potentialConflicts.flagged));
    expect(m.settle.map((s) => s.text)).toEqual(M.threeToSettle.map((id) => report.decisions.find((d) => d.id === id)!.statement));
  });

  it("keeps the evidence tickets in step with the share found", () => {
    const found = m.evidenceTickets.filter((t) => t.found).length;
    const share = report.metrics.evidence.decisions.found / report.metrics.evidence.decisions.total;
    expect(found).toBe(Math.round(share * 10));
  });

  it("names no people", () => {
    const text = JSON.stringify(m);
    expect(text).not.toMatch(/\b(CEO|co-founder|raised most by)\b/i);
  });

  it("builds a report that ends early in January", () => {
    const r = { ...report, period: { since: "2026-01-01", until: "2026-01-10" } } as Report;
    const early = buildModel(r);
    expect(early.cal[0].name).toBe("JAN");
    expect(early.quiet.text).toMatch(/with at least one decision/);
  });

  it("puts a report that crosses a year in the right months", () => {
    const r = {
      ...report,
      period: { since: "2025-11-01", until: "2026-02-10" },
      metrics: { ...report.metrics, decisionsByDay: { "2025-11-03": 2, "2026-01-05": 5, "2026-02-02": 1 } },
    } as Report;
    const x = buildModel(r);
    expect(x.cal.map((c) => c.name).slice(0, 4)).toEqual(["NOV", "DEC", "JAN", "FEB"]);
    expect(x.picks.peakMonth).toBe("2026-01");
    expect(x.picks.quietMonth).toBe("2025-12");
  });

  it("shades days against the team's own busiest day", () => {
    const r = { ...report, metrics: { ...report.metrics, decisionsByDay: { "2026-03-02": 40, "2026-03-03": 8 } } } as Report;
    const cells = buildModel(r).cal[2].cells.map((c) => c.bg);
    expect(cells).toContain("var(--c-cal-5)");
    expect(cells).toContain("var(--c-cal-1)");
  });

  it("sets a long scope name on two lines rather than in tiny type", () => {
    expect(bandType("PRICING", 350, 76, 114)).toEqual({ size: 62, lines: ["PRICING"] });
    const long = bandType("PRICING AND PACKAGING STRATEGY", 350, 76, 114);
    expect(long.lines).toEqual(["PRICING AND", "PACKAGING STRATEGY"]);
    expect(long.size).toBeGreaterThanOrEqual(24);
    expect(bandType("INFRASTRUKTURVERANTWORTLICHKEITEN", 350, 46, 54).size).toBe(18);
  });

  it("leaves out the cards that would have nothing to show", () => {
    expect(m.skip).toEqual([]);
    expect(m.empty).toBe(false);
    expect(m.moreScopes).toBe(Math.max(0, report.metrics.decisionsByScope.length - 5));
    const M = report.metrics;
    const calm = buildModel({ ...report, conflicts: [], metrics: { ...M, threeToSettle: M.threeToSettle.slice(0, 1) } });
    expect(calm.skip).toEqual([7, 8]);
    expect(calm.settleTitle).toBe("One call to");
    // Cards that are left out are not offered as links from the poster.
    expect(calm.poster[6].open).toBeUndefined();
    expect(calm.poster[0].open?.key).toBe("card:1");
    expect(buildModel({ ...report, metrics: { ...M, decisionsMade: 0 } }).empty).toBe(true);
  });

  it("never repeats a decision on the evidence tickets", () => {
    const M = report.metrics;
    const few = { ...report, decisions: report.decisions.slice(0, 3), conflicts: [], metrics: { ...M, threeToSettle: [], evidence: { ...M.evidence, decisions: { ...M.evidence.decisions, found: 3, total: 3 } } } };
    const t = buildModel(few).evidenceTickets;
    expect(t.length).toBe(3);
    expect(new Set(t.map((x) => x.id)).size).toBe(3);
    expect(buildModel(few).evidenceNote).toMatch(/^Each ticket is one decision\./);
    expect(new Set(m.evidenceTickets.map((x) => x.id)).size).toBe(10);
  });

  it("shows each clashing pair of sentences once, even when it was flagged in many threads", () => {
    const c = report.conflicts[0];
    const a = report.decisions.find((d) => d.id === c.a)!;
    const b = report.decisions.find((d) => d.id === c.b)!;
    // Four more copies of the first clash, between new decisions that say the same things.
    const copies = [1, 2, 3, 4].map((i) => ({ a: { ...a, id: `${a.id}-${i}` }, b: { ...b, id: `${b.id}-${i}` }, c: { ...c, id: `${c.id}-${i}`, a: `${a.id}-${i}`, b: `${b.id}-${i}` } }));
    const r = {
      ...report,
      decisions: [...report.decisions, ...copies.flatMap((x) => [x.a, x.b])],
      conflicts: [...copies.map((x) => x.c), ...report.conflicts],
    } as Report;
    const bouts = buildModel(r).bouts;
    const pairs = bouts.map((x) => `${x.a} | ${x.b}`);
    expect(new Set(pairs).size).toBe(pairs.length);
    expect(bouts.length).toBe(Math.min(5, report.conflicts.length));
  });

  it("shows each open decision once, and still counts every one", () => {
    const top = report.decisions.filter((d) => d.state === "open").sort((a, b) => b.reopenings.length - a.reopenings.length)[0];
    const copies = [1, 2, 3, 4, 5].map((i) => ({ ...top, id: `${top.id}-${i}` }));
    const r = { ...report, decisions: [...report.decisions, ...copies] } as Report;
    const built = buildModel(r);
    const texts = built.openRows.map((x) => x.text);
    expect(new Set(texts).size).toBe(texts.length);
    const open = r.decisions.filter((d) => d.state === "open").length;
    expect(built.openMore).toBe(`+ ${open - built.openRows.length} more`);
  });

  it("says why a never-reopened decision is still open", () => {
    const r = { ...report, decisions: report.decisions.map((d) => (d.state === "open" ? { ...d, reopenings: [] } : d)) } as Report;
    expect(new Set(buildModel(r).openRows.map((x) => x.count))).toEqual(new Set(["in a clash"]));
    expect(m.openRows.at(-1)!.count).toMatch(/^reopened \d+×$/);
  });

  it("shows three different calls to settle, even when the picks share a sentence", () => {
    const [first, ...rest] = report.metrics.threeToSettle;
    const text = report.decisions.find((d) => d.id === first)!.statement;
    const r = { ...report, decisions: report.decisions.map((d) => (rest.includes(d.id) ? { ...d, statement: text } : d)) } as Report;
    const got = buildModel(r);
    expect(got.settle.length).toBe(3);
    expect(new Set(got.settle.map((s) => s.text)).size).toBe(3);
    expect(got.settle[0].id).toBe(first);
    // The Sources panel lists the same decisions as the boxes.
    expect(cardSources(11, r, got)!.groups[0].items.length).toBe(3);
  });

  it("never says a call to settle clashes with itself", () => {
    const pick = m.settle.find((s) => s.clash)!;
    const c = report.conflicts.find((c) => !c.resolved && (c.a === pick.id || c.b === pick.id))!;
    const partner = c.a === pick.id ? c.b : c.a;
    const text = report.decisions.find((d) => d.id === pick.id)!.statement;
    const r = { ...report, decisions: report.decisions.map((d) => (d.id === partner ? { ...d, statement: text } : d)) } as Report;
    const why = buildModel(r).settle.find((s) => s.id === pick.id)!.why;
    expect(why).not.toContain(text.slice(0, 20));
  });

  it("names the other side of a clash by its own words when both share a subject", () => {
    const pick = m.settle.find((s) => s.clash)!;
    const c = report.conflicts.find((c) => !c.resolved && (c.a === pick.id || c.b === pick.id))!;
    const both = [c.a, c.b];
    const long = " for every customer segment, starting next quarter, unless legal says otherwise";
    const r = { ...report, decisions: report.decisions.map((d) => (both.includes(d.id) ? { ...d, statement: d.statement + long, subject: "Pricing for startups" } : d)) } as Report;
    const got = buildModel(r).settle.find((s) => s.id === pick.id)!;
    expect(got.text).toBe("Pricing for startups");
    expect(got.why).not.toContain("Pricing for startups");
  });

  it("says a scope took all the decisions when it did", () => {
    const M = report.metrics;
    const one = { ...report, metrics: { ...M, decisionsByScope: [{ ...M.decisionsByScope[0], count: M.decisionsMade }] } } as Report;
    expect(buildModel(one).topShare.mid).toBe("all");
    expect(m.topShare.mid).toMatch(/^1 in \d+$/);
  });

  it("calls a quarter with no decisions quiet", () => {
    const early = { ...report, decisions: report.decisions.map((d) => ({ ...d, firstDate: d.firstDate.slice(0, 4) + "-01-15" })) } as Report;
    const q = buildModel(early).quarters;
    expect(q[0].quiet).toBe(false);
    expect(q.slice(1).map((x) => x.text)).toEqual(["Quiet", "Quiet", "Quiet"]);
  });
});
