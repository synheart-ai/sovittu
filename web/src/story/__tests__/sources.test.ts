import { describe, expect, it } from "vitest";
import sample from "../../../fixtures/sample-report.json";
import type { Report } from "../../contract/report";
import { said } from "../detail/said";
import { buildModel, fitTickets, type Open } from "../model";
import { cardSources, detailSources } from "../sources";

const report = sample as Report;
const m = buildModel(report);
const count = (card: number) => cardSources(card, report, m)!.groups.reduce((k, g) => k + g.items.length, 0);

describe("sources panel", () => {
  it("lists every decision behind the headline numbers", () => {
    const M = report.metrics;
    expect(count(1)).toBe(M.decisionsMade);
    expect(count(4)).toBe(M.evidence.decisions.total);
    expect(count(9)).toBe(report.decisions.filter((d) => d.state === "open").length);
    expect(count(10)).toBe(M.commitments.made);
    expect(count(11)).toBe(M.threeToSettle.length);
  });

  it("counts each scope's decisions as the metrics do", () => {
    const groups = cardSources(3, report, m)!.groups;
    for (const [i, g] of groups.entries()) expect(g.items.length).toBe(report.metrics.decisionsByScope[i].count);
  });

  it("points each poster number at a card that has sources", () => {
    const items = cardSources(13, report, m)!.groups[0].items;
    expect(items).toHaveLength(8);
    for (const it of items) expect(cardSources(it.goTo!, report, m)).not.toBeNull();
  });

  it("gives the box a decision or commitment for every item on cards 1 to 11", () => {
    for (let card = 1; card <= 11; card++) {
      const items = cardSources(card, report, m)!.groups.flatMap((g) => g.items);
      for (const it of items) expect(it.entry, `card ${card}: ${it.key}`).toBeDefined();
    }
  });

  it("has nothing to list on the card with no numbers", () => {
    expect(cardSources(12, report, m)).toBeNull();
  });
});

describe("ticket pile", () => {
  it("fills every slot once, and gives the narrowest slot the shortest ticket", () => {
    const caps = [21, 19, 19, 17, 19, 20, 21, 15, 19, 18, 21, 11, 21];
    const tickets = fitTickets(m.ticketPool, caps);
    expect(tickets.filter(Boolean)).toHaveLength(caps.length);
    expect(new Set(tickets.map((t) => t.text)).size).toBe(caps.length);
    const shortest = Math.min(...m.ticketPool.map((t) => t.text.length));
    expect(tickets[caps.indexOf(11)].text.length).toBe(shortest);
  });

  it("puts a ticket in a slot only if it fits, when one that fits is left", () => {
    const open = { key: "", label: "" };
    const pool = [{ tag: "", text: "a".repeat(30), open }, { tag: "", text: "b".repeat(10), open }];
    const [wide, narrow] = fitTickets(pool, [40, 12]);
    expect(narrow.text).toBe("b".repeat(10));
    expect(wide.text).toBe("a".repeat(30));
  });

  it("leaves slots empty rather than repeating tickets", () => {
    const tickets = fitTickets(m.ticketPool.slice(0, 3), [20, 20, 20, 20]);
    expect(tickets.filter(Boolean)).toHaveLength(3);
  });

  it("fills the first slots when there are fewer tickets than slots", () => {
    const tickets = fitTickets(m.ticketPool.slice(0, 2), [20, 5, 20, 5]);
    expect(Boolean(tickets[0]) && Boolean(tickets[1])).toBe(true);
    expect(tickets[2] ?? tickets[3]).toBeUndefined();
  });
});

/** Every clickable item the model gives the cards. */
function allOpens(x: unknown, out: Open[] = []): Open[] {
  if (Array.isArray(x)) for (const y of x) allOpens(y, out);
  else if (x && typeof x === "object") {
    const o = x as Record<string, unknown>;
    if (typeof o.key === "string" && typeof o.label === "string") out.push(o as unknown as Open);
    else for (const y of Object.values(o)) allOpens(y, out);
  }
  return out;
}
const items = (key: string) => detailSources(key, report)!.groups.reduce((k, g) => k + g.items.length, 0);

describe("clickable items", () => {
  it("open something for every item a card shows", () => {
    const opens = allOpens(m);
    expect(opens.length).toBeGreaterThan(40);
    for (const o of opens) {
      expect(o.label, o.key).not.toBe("");
      if (o.key.startsWith("card:")) expect(Number(o.key.slice(5))).toBeLessThan(14);
      else expect(detailSources(o.key, report), o.key).not.toBeNull();
    }
  });

  it("list as many items as the number they were clicked on", () => {
    const M = report.metrics;
    const year = report.period.since.slice(0, 4);
    M.decisionsByMonth.forEach((k, i) => k > 0 && expect(items(`month:${year}-${String(i + 1).padStart(2, "0")}`)).toBe(k));
    for (const s of M.decisionsByScope) expect(items(`scope:${s.scope}`)).toBe(s.count);
    for (const c of M.decisionsByChannel) expect(items(`ch:${c.channel}`)).toBe(c.count);
    for (const [day, k] of Object.entries(M.decisionsByDay)) expect(items(`day:${day}`)).toBe(k);
    expect(items("c:all")).toBe(M.commitments.made);
    expect(items("c:found")).toBe(M.evidence.commitments.found);
    expect(items("c:overdue")).toBe(M.commitments.overdueNoEvidence);
  });

  it("shows a decision with its messages, and a reopening with the decision", () => {
    const d = report.decisions.find((x) => x.reopenings.length > 0)!;
    const one = detailSources(`d:${d.id}`, report)!;
    expect(one.title).toBe(d.subject);
    expect(one.groups[0].items[0].entry).toBe(d);
    expect(said(d).count).toBeGreaterThanOrEqual(d.sources.length);
    const re = detailSources(`r:${d.id}:0`, report)!;
    expect(re.groups[0].items[0].entry).toBe(d);
    expect(re.jump).toBe(0);
  });

  it("opens nothing for keys that match nothing", () => {
    for (const key of ["d:nope", "r:D-001:99", "month:12", "scope:Nope", "c:nope", "x:1", "nonsense"]) expect(detailSources(key, report), key).toBeNull();
  });
});
