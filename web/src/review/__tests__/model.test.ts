import { describe, expect, it } from "vitest";
import { counts, listed, mergeOps, nameOf, nextAfter, place, restoreOf, settleWords, type Item, type ItemType, type Mention, type Show, type Status } from "../model";

const mention = (statement: string, o: Partial<Mention> = {}): Mention => ({
  id: "m", stance: "new", date: "Mar 1, 2026", channel: "eng", statement, by: "", quotes: [], ...o,
});
const item = (id: string, o: Partial<Item> = {}): Item => ({
  id, type: "decision", status: "pending", settled: null, open: false, statement: "", subject: "", date: "Mar 1, 2026",
  channels: [], reopenings: 0, evidence: "", proof: "", title: "", line: "", area: "", kind: "", conflicts: [], who: "", due: "",
  mentions: [], ...o,
});
const ids = (l: Item[]) => l.map((i) => i.id);
const none = new Set<string>();

describe("listed", () => {
  const all = [
    item("D1", { status: "pending" }),
    item("D2", { status: "confirmed" }),
    item("D3", { status: "rejected" }),
    item("C1", { type: "commitment", status: "pending" }),
    item("Q1", { type: "question", status: "pending" }),
  ];
  it("keeps one type", () => {
    expect(ids(listed(all, "decision", "all", "", none))).toEqual(["D1", "D2", "D3"]);
    expect(ids(listed(all, "commitment", "all", "", none))).toEqual(["C1"]);
    expect(ids(listed(all, "question", "all", "", none))).toEqual(["Q1"]);
  });
  it("filters by review state", () => {
    const of = (s: Show) => ids(listed(all, "decision", s, "", none));
    expect(of("pending")).toEqual(["D1"]);
    expect(of("confirmed")).toEqual(["D2"]);
    expect(of("rejected")).toEqual(["D3"]);
    expect(of("all")).toEqual(["D1", "D2", "D3"]);
  });
  it("keeps items acted on this session where they were", () => {
    const now = all.map((i) => (i.id === "D1" ? { ...i, status: "confirmed" as Status } : i));
    expect(ids(listed(now, "decision", "pending", "", none))).toEqual([]);
    expect(ids(listed(now, "decision", "pending", "", new Set(["D1"])))).toEqual(["D1"]);
    // kept ids do not leak into another type or past the search
    expect(ids(listed(now, "commitment", "pending", "", new Set(["D1"])))).toEqual(["C1"]);
    expect(ids(listed(now, "decision", "pending", "zzz", new Set(["D1"])))).toEqual([]);
  });
  it("searches every word, case-insensitively, over the fields people read", () => {
    const rich = [
      item("a", { title: "Postgres", line: "Use it for billing", statement: "We chose the database", subject: "storage", channels: ["#eng"] }),
      item("b", { title: "Weekly", mentions: [mention("Ship every Friday afternoon")] }),
      item("c", { subject: "Dark mode", channels: ["gh.acme.api"] }),
    ];
    const find = (q: string) => ids(listed(rich, "decision", "all", q, none));
    expect(find("POSTGRES")).toEqual(["a"]);
    expect(find("billing postgres")).toEqual(["a"]);
    expect(find("postgres friday")).toEqual([]);
    expect(find("database")).toEqual(["a"]);
    expect(find("STORAGE")).toEqual(["a"]);
    expect(find("#eng")).toEqual(["a"]);
    expect(find("friday afternoon")).toEqual(["b"]);
    expect(find("dark gh.acme")).toEqual(["c"]);
    expect(find("  postgres   billing ")).toEqual(["a"]);
    expect(find("")).toEqual(["a", "b", "c"]);
    expect(find("   ")).toEqual(["a", "b", "c"]);
  });
  it("does not search fields it does not show", () => {
    const i = [item("a", { who: "Sarah", evidence: "Proof it was done", area: "engineering" })];
    expect(listed(i, "decision", "all", "sarah", none)).toEqual([]);
    expect(listed(i, "decision", "all", "engineering", none)).toEqual([]);
  });
  it("lets words match across different fields", () => {
    const i = [item("a", { title: "Postgres", subject: "storage" })];
    expect(ids(listed(i, "decision", "all", "storage postgres", none))).toEqual(["a"]);
  });
});

describe("nextAfter", () => {
  const l = [item("a", { status: "confirmed" }), item("b", { status: "pending" }), item("c", { status: "confirmed" }), item("d", { status: "pending" })];
  it("prefers the next item still to review", () => {
    expect(nextAfter(l, "b")).toBe("d");
    expect(nextAfter(l, "a")).toBe("b");
    expect(nextAfter(l, "c")).toBe("d");
  });
  it("wraps round to the first item still to review, else the next, then the previous", () => {
    expect(nextAfter(l, "d")).toBe("b"); // at the end: back to the top for what's left
    expect(nextAfter([item("a", { status: "confirmed" }), item("b", { status: "confirmed" })], "b")).toBe("a");
    expect(nextAfter([item("a", { status: "pending" }), item("b", { status: "confirmed" })], "a")).toBe("b");
    expect(nextAfter([item("a", { status: "confirmed" }), item("b", { status: "confirmed" })], "a")).toBe("b");
  });
  it("is null when nothing else is listed", () => {
    expect(nextAfter([], "a")).toBeNull();
    expect(nextAfter([], null)).toBeNull();
    expect(nextAfter([item("a")], "a")).toBeNull();
  });
  it("does not skip past a pending item that comes before the current one", () => {
    expect(nextAfter([item("a", { status: "pending" }), item("b", { status: "confirmed" })], "b")).toBe("a");
  });
  it("starts from the top when the current item is not in the list", () => {
    expect(nextAfter(l, "gone")).toBe("b");
    expect(nextAfter(l, null)).toBe("b");
  });
});

describe("counts", () => {
  it("is zero for every type and state when empty", () => {
    expect(counts([])).toEqual({
      decision: { pending: 0, confirmed: 0, rejected: 0 },
      commitment: { pending: 0, confirmed: 0, rejected: 0 },
      question: { pending: 0, confirmed: 0, rejected: 0 },
    });
  });
  it("counts by type and state", () => {
    const c = counts([
      item("1"), item("2", { status: "confirmed" }), item("3", { status: "confirmed" }),
      item("4", { type: "commitment", status: "rejected" }), item("5", { type: "question" }),
    ]);
    expect(c.decision).toEqual({ pending: 1, confirmed: 2, rejected: 0 });
    expect(c.commitment).toEqual({ pending: 0, confirmed: 0, rejected: 1 });
    expect(c.question).toEqual({ pending: 1, confirmed: 0, rejected: 0 });
  });
});

describe("restoreOf", () => {
  it("is nothing for nothing", () => expect(restoreOf([])).toEqual([]));
  it("groups ids that share a status and settled", () => {
    const got = restoreOf([
      item("a", { status: "confirmed", settled: true }),
      item("b", { status: "pending", settled: null }),
      item("c", { status: "confirmed", settled: true }),
      item("d", { status: "confirmed", settled: false }),
      item("e", { status: "pending", settled: null }),
    ]);
    expect(got).toEqual([
      { action: "restore", ids: ["a", "c"], status: "confirmed", settled: true },
      { action: "restore", ids: ["b", "e"], status: "pending", settled: null },
      { action: "restore", ids: ["d"], status: "confirmed", settled: false },
    ]);
  });
  it("keeps settled null distinct from false", () => {
    const got = restoreOf([item("a", { settled: null }), item("b", { settled: false })]);
    expect(got).toHaveLength(2);
    expect(got.map((g) => g.settled)).toEqual([null, false]);
  });
  it("matches what the server's restore action accepts", () => {
    for (const g of restoreOf([item("a", { status: "rejected", settled: false })])) {
      expect(["pending", "confirmed", "rejected"]).toContain(g.status);
      expect([true, false, null]).toContain(g.settled);
    }
  });
});

describe("mergeOps", () => {
  it("is what the server adds for a merge: the first id keeps the rest", () => {
    expect(mergeOps(["a", "b", "c"])).toEqual([["merge", "a", "b"], ["merge", "a", "c"]]);
    expect(mergeOps(["a", "b"])).toEqual([["merge", "a", "b"]]);
  });
  it("is empty for fewer than two ids", () => {
    expect(mergeOps(["a"])).toEqual([]);
    expect(mergeOps([])).toEqual([]);
  });
});

describe("place", () => {
  it("names where something was said", () => {
    expect(place("gh.acme.api")).toBe("acme/api");
    expect(place("linear.projects")).toBe("Linear projects");
    expect(place("linear.eng")).toBe("Linear ENG");
    expect(place("notion.roadmap")).toBe("Notion");
    expect(place("eng")).toBe("#eng");
    expect(place("#eng")).toBe("#eng");
  });
});

describe("settleWords", () => {
  it("has words for decisions and questions, none for commitments", () => {
    expect(settleWords("decision")).toEqual({ yes: "Settled", no: "Still open" });
    expect(settleWords("question")).toEqual({ yes: "Answered", no: "Still open" });
    expect(settleWords("commitment")).toBeNull();
    for (const t of ["decision", "commitment", "question"] as ItemType[]) expect(() => settleWords(t)).not.toThrow();
  });
});

describe("nameOf", () => {
  it("prefers the title, then the subject, then the statement", () => {
    expect(nameOf(item("a", { title: "T", subject: "S", statement: "X" }))).toBe("T");
    expect(nameOf(item("a", { subject: "S", statement: "X" }))).toBe("S");
    expect(nameOf(item("a", { statement: "X" }))).toBe("X");
    expect(nameOf(item("a"))).toBe("");
  });
});
