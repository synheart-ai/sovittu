import { describe, expect, it } from "vitest";
import sample from "../../../fixtures/sample-report.json";
import type { Area, Commitment, Decision, Evidence, ProofStatus, Question, Report } from "../../contract/report";
import { EMPTY, PAGE, fromHash, monthsOf, pick, rowsOf, toHash, type Flag, type Query, type Row } from "../model";

const report = sample as Report;
const period = { since: "2026-01-01", until: "2026-12-04" };

const found: Evidence = { state: "found", status: "done", sources: [] };
const none: Evidence = { state: "none", status: "not_found", sources: [] } as Evidence;

const dec = (id: string, o: Partial<Decision> = {}): Decision => ({
  id, subject: "Subject", statement: "Plain statement", scope: "Scope", firstDate: "2026-03-01", channels: ["eng"],
  state: "settled", reopenings: [], evidence: found, sources: [], ...o,
}) as Decision;
const com = (id: string, o: Partial<Commitment> = {}): Commitment => ({
  id, what: "Draft the FAQ", firstDate: "2026-03-01", evidence: none, overdueNoEvidence: false, sources: [{ channel: "ops", ts: "1" }], ...o,
}) as Commitment;
const que = (id: string, o: Partial<Question> = {}): Question => ({
  id, subject: "S", statement: "Who owns billing?", firstDate: "2026-03-01", lastDate: "2026-03-02", raised: 1, channels: ["ops"], open: true, sources: [], ...o,
}) as Question;
const rep = (o: Partial<Report> = {}): Report => ({ ...report, decisions: [], commitments: [], conflicts: [], questions: [], shipped: undefined, ...o }) as Report;

const q = (o: Partial<Query> = {}): Query => ({ ...EMPTY, ...o });
const row = (id: string, o: Partial<Row> = {}): Row => ({
  id, tab: "decisions", title: id, line: "", date: "2026-03-01", reopened: 0, flags: [], hay: id.toLowerCase(), ...o,
});
const ids = (rows: Row[]) => rows.map((r) => r.id);

describe("rowsOf", () => {
  it("makes one row per item of the sample report", () => {
    const rows = rowsOf(report);
    expect(rows.decisions).toHaveLength(report.decisions.length);
    expect(rows.commitments).toHaveLength(report.commitments.length);
    expect(rows.questions).toHaveLength((report.questions ?? []).length);
    expect(rows.shipped).toHaveLength((report.shipped?.features ?? []).length);
    for (const r of rows.decisions) expect(r.tab).toBe("decisions");
    expect(rows.decisions.map((r) => r.id)).toEqual(report.decisions.map((d) => d.id));
  });

  it("flags decisions: open, reopened, unreviewed, and clash only for unresolved conflicts", () => {
    const r = rep({
      decisions: [
        dec("D-open", { state: "open" }),
        dec("D-re", { reopenings: [{ date: "2026-04-01", kind: "revise", summary: "x", channel: "eng", sources: [] }] }),
        dec("D-a"), dec("D-b"), dec("D-c"), dec("D-d"),
        dec("D-un", { reviewed: false }),
        dec("D-rev", { reviewed: true }),
      ],
      conflicts: [
        { id: "C1", a: "D-a", b: "D-b", scope: "s", resolved: false },
        { id: "C2", a: "D-c", b: "D-d", scope: "s", resolved: true },
      ] as Report["conflicts"],
    });
    const by = Object.fromEntries(rowsOf(r).decisions.map((x) => [x.id, x]));
    expect(by["D-open"].flags).toEqual(["open"]);
    expect(by["D-re"].flags).toEqual(["reopened"]);
    expect(by["D-re"].reopened).toBe(1);
    expect(by["D-a"].flags).toEqual(["clash"]);
    expect(by["D-b"].flags).toEqual(["clash"]);
    expect(by["D-c"].flags).toEqual([]);
    expect(by["D-d"].flags).toEqual([]);
    expect(by["D-un"].flags).toEqual(["unreviewed"]);
    expect(by["D-rev"].flags).toEqual([]);
  });

  it("combines flags in a fixed order", () => {
    const r = rep({
      decisions: [dec("D-1", { state: "open", reviewed: false, reopenings: [{ date: "2026-04-01", kind: "revisit", summary: "s", channel: "eng", sources: [] }] })],
      conflicts: [{ id: "C", a: "D-1", b: "D-9", scope: "s", resolved: false }] as Report["conflicts"],
    });
    expect(rowsOf(r).decisions[0].flags).toEqual(["open", "reopened", "clash", "unreviewed"]);
  });

  it("carries area, status, date and first channel; status falls back to the evidence state", () => {
    const r = rep({ decisions: [dec("D-1", { area: "design", channels: ["a", "b"], evidence: { state: "found", sources: [] } as Evidence })] });
    const row1 = rowsOf(r).decisions[0];
    expect(row1).toMatchObject({ area: "design", status: "done", channel: "a", date: "2026-03-01" });
  });

  it("flags commitments overdue and unreviewed, takes the first source channel", () => {
    const r = rep({ commitments: [com("C-1", { overdueNoEvidence: true, reviewed: false, area: "sales" }), com("C-2")] });
    const [a, b] = rowsOf(r).commitments;
    expect(a.flags).toEqual(["overdue", "unreviewed"]);
    expect(b.flags).toEqual([]);
    expect(a).toMatchObject({ tab: "commitments", channel: "ops", area: "sales", reopened: 0, status: "not_found" });
  });

  it("makes question rows: open and unreviewed flags, reopened is raised minus one, no status", () => {
    const r = rep({ questions: [que("Q-1", { raised: 4, reviewed: false }), que("Q-2", { open: false })] });
    const [a, b] = rowsOf(r).questions;
    expect(a.flags).toEqual(["open", "unreviewed"]);
    expect(a.reopened).toBe(3);
    expect(a.status).toBeUndefined();
    expect(b.flags).toEqual([]);
    expect(b.reopened).toBe(0);
  });

  it("makes shipped rows with the pull request count and kind as the channel", () => {
    const r = rep({
      shipped: { prsMerged: 3, repositories: 1, features: [
        { id: "S-1", title: "Dark mode", summary: "Themes land", kind: "feature", date: "2026-05-02", prs: 1 },
        { id: "S-2", title: "Faster sync", summary: "Sync is quick", kind: "fix", date: "2026-05-03", prs: 2 },
      ] },
    });
    const [a, b] = rowsOf(r).shipped;
    expect(a).toMatchObject({ tab: "shipped", title: "Dark mode", line: "Themes land", channel: "1 pull request · feature", flags: [], reopened: 0 });
    expect(b.channel).toBe("2 pull requests · fix");
    expect(a.hay).toBe("dark mode themes land feature");
  });

  it("handles a report with no questions or shipped section", () => {
    const r = rep({ questions: undefined });
    const rows = rowsOf(r);
    expect(rows.questions).toEqual([]);
    expect(rows.shipped).toEqual([]);
  });

  describe("title and line", () => {
    it("uses the short forms, leaving the line out when it equals the title", () => {
      const r = rep({ decisions: [dec("D-1", { title: "Annual plans", line: "Annual plans only from April" }), dec("D-2", { title: "Same", line: "Same" }), dec("D-3", { title: "No line" })] });
      const [a, b, c] = rowsOf(r).decisions;
      expect([a.title, a.line]).toEqual(["Annual plans", "Annual plans only from April"]);
      expect([b.title, b.line]).toEqual(["Same", ""]);
      expect([c.title, c.line]).toEqual(["No line", ""]);
    });

    it("falls back to the statement, as is when it is 60 characters or fewer", () => {
      const s = "x".repeat(30) + " " + "y".repeat(29);
      expect(s).toHaveLength(60);
      const row1 = rowsOf(rep({ decisions: [dec("D-1", { statement: s })] })).decisions[0];
      expect(row1.title).toBe(s);
      expect(row1.line).toBe("");
    });

    it("cuts a long statement at a word with an ellipsis", () => {
      const s = "Refresh tokens stay on the first version of the endpoint until every mobile app has moved across";
      const t = rowsOf(rep({ decisions: [dec("D-1", { statement: s })] })).decisions[0].title;
      expect(t.endsWith("…")).toBe(true);
      const body = t.slice(0, -1);
      expect(body.length).toBeLessThanOrEqual(60);
      expect(s.startsWith(body)).toBe(true);
      expect(s[body.length]).toBe(" ");
      expect(body.endsWith(" ")).toBe(false);
    });

    it("cuts a long statement with no spaces at the limit", () => {
      const t = rowsOf(rep({ decisions: [dec("D-1", { statement: "z".repeat(100) })] })).decisions[0].title;
      expect(t).toBe("z".repeat(59) + "…");
    });

    it("ignores a line when there is no title, and does the same for commitments and questions", () => {
      const long = "Write the migration guide for every partner who still calls the old endpoint directly";
      const r = rep({ decisions: [dec("D-1", { line: "orphan line" })], commitments: [com("C-1", { what: long })], questions: [que("Q-1", { statement: long })] });
      const rows = rowsOf(r);
      expect(rows.decisions[0]).toMatchObject({ title: "Plain statement", line: "" });
      expect(rows.commitments[0].title.endsWith("…")).toBe(true);
      expect(rows.commitments[0].line).toBe("");
      expect(rows.questions[0].title).toBe(rows.commitments[0].title);
    });
  });

  describe("search text", () => {
    it("is lower-cased and holds statement, subject, scope, short forms, channels and reopening summaries", () => {
      const r = rep({
        decisions: [dec("D-1", {
          statement: "Annual PLANS Only", subject: "Pricing", scope: "Billing", title: "Annual", line: "Yearly Billing", channels: ["Finance-Chat"],
          reopenings: [{ date: "2026-04-01", kind: "revise", summary: "Moves to Quarterly Invoices", channel: "eng", sources: [] }],
        })],
      });
      const hay = rowsOf(r).decisions[0].hay;
      expect(hay).toBe(hay.toLowerCase());
      for (const w of ["annual plans only", "pricing", "billing", "yearly billing", "finance-chat", "moves to quarterly invoices"]) expect(hay).toContain(w);
    });

    it("holds commitment text and source channels, and question subject", () => {
      const r = rep({ commitments: [com("C-1", { sources: [{ channel: "Legal-Ops", ts: "1" }] as Commitment["sources"] })], questions: [que("Q-1", { subject: "Ownership" })] });
      expect(rowsOf(r).commitments[0].hay).toContain("legal-ops");
      expect(rowsOf(r).questions[0].hay).toContain("ownership");
    });
  });
});

describe("pick", () => {
  const rows = rowsOf(report).decisions;

  it("returns everything for an empty query on the sample, newest first", () => {
    const p = pick(rows, EMPTY, report.period);
    expect(p.total).toBe(rows.length);
    expect(p.pages).toBe(Math.ceil(rows.length / PAGE));
    expect(p.rows).toHaveLength(Math.min(PAGE, rows.length));
    const dates = p.rows.map((r) => r.date);
    expect(dates).toEqual([...dates].sort().reverse());
  });

  it("does not reorder or mutate the input rows", () => {
    const input = [row("b", { date: "2026-01-01" }), row("a", { date: "2026-02-01" })];
    pick(input, EMPTY, period);
    expect(ids(input)).toEqual(["b", "a"]);
  });

  describe("filters", () => {
    const all = [
      row("a", { area: "design", status: "done", flags: ["open"], date: "2026-01-10" }),
      row("b", { area: "design", status: "reversed", flags: ["reopened", "clash"], date: "2026-02-10" }),
      row("c", { area: "sales", status: "done", flags: [], date: "2026-02-20" }),
      row("d", { status: "done", flags: ["unreviewed"], date: "2026-03-05" }),
    ];
    const run = (o: Partial<Query>) => ids(pick(all, q(o), period).rows).sort();

    it("by area", () => expect(run({ area: "design" })).toEqual(["a", "b"]));
    it("by status", () => expect(run({ status: "done" })).toEqual(["a", "c", "d"]));
    it("by flag", () => {
      expect(run({ flag: "clash" })).toEqual(["b"]);
      expect(run({ flag: "unreviewed" })).toEqual(["d"]);
      expect(run({ flag: "overdue" })).toEqual([]);
    });
    it("by month", () => expect(run({ month: "2026-02" })).toEqual(["b", "c"]));
    it("by several at once", () => expect(run({ area: "design", status: "done", month: "2026-01" })).toEqual(["a"]));
    it("gives one empty page when nothing matches", () => {
      const p = pick(all, q({ area: "legal-compliance" }), period);
      expect(p).toMatchObject({ total: 0, page: 1, pages: 1, rows: [] });
    });
  });

  describe("search", () => {
    const all = [
      row("a", { hay: "annual plans only from april" }),
      row("b", { hay: "monthly plans for teams" }),
      row("c", { hay: "annual review of vendors" }),
    ];
    const run = (text: string) => ids(pick(all, q({ q: text }), period).rows).sort();

    it("matches a single word anywhere in the text", () => expect(run("plans")).toEqual(["a", "b"]));
    it("requires every word", () => {
      expect(run("annual plans")).toEqual(["a"]);
      expect(run("annual plans teams")).toEqual([]);
    });
    it("is case-insensitive and ignores extra spacing", () => {
      expect(run("  ANNUAL   Plans ")).toEqual(["a"]);
    });
    it("matches in any order and on part of a word", () => expect(run("plans annu")).toEqual(["a"]));
    it("treats blank search as no search", () => expect(run("   ")).toEqual(["a", "b", "c"]));
    it("finds text from a reopening summary of a built row", () => {
      const built = rowsOf(rep({ decisions: [dec("D-1", { reopenings: [{ date: "2026-04-01", kind: "revise", summary: "Moves to quarterly invoices", channel: "eng", sources: [] }] }), dec("D-2")] })).decisions;
      expect(ids(pick(built, q({ q: "Quarterly INVOICES" }), period).rows)).toEqual(["D-1"]);
    });
  });

  describe("sort", () => {
    const all = [
      row("b", { date: "2026-02-01", reopened: 1 }),
      row("a", { date: "2026-02-01", reopened: 1 }),
      row("c", { date: "2026-03-01", reopened: 0 }),
      row("d", { date: "2026-01-01", reopened: 3 }),
      row("e", { date: "2026-01-01", reopened: 1 }),
    ];
    const run = (sort: Query["sort"], rs = all) => ids(pick(rs, q({ sort }), period).rows);

    it("new: latest first, ties by id", () => expect(run("new")).toEqual(["c", "a", "b", "d", "e"]));
    it("old: earliest first, ties by id", () => expect(run("old")).toEqual(["d", "e", "a", "b", "c"]));
    it("reopened: most reopenings first, then newest, then id", () => expect(run("reopened")).toEqual(["d", "a", "b", "e", "c"]));
    it("does not depend on the input order", () => {
      const rev = [...all].reverse();
      for (const s of ["new", "old", "reopened"] as const) expect(run(s, rev)).toEqual(run(s));
    });
  });

  describe("paging", () => {
    const many = Array.from({ length: 45 }, (_, i) => row(`r${String(i).padStart(2, "0")}`, { date: "2026-03-01" }));

    it("shows 20 per page", () => {
      const p1 = pick(many, q({ page: 1 }), period);
      const p2 = pick(many, q({ page: 2 }), period);
      const p3 = pick(many, q({ page: 3 }), period);
      expect([p1.rows.length, p2.rows.length, p3.rows.length]).toEqual([20, 20, 5]);
      expect(p1.pages).toBe(3);
      expect(p1.total).toBe(45);
      expect(ids(p1.rows)[0]).toBe("r00");
      expect(ids(p2.rows)[0]).toBe("r20");
      expect(ids(p3.rows)).toEqual(["r40", "r41", "r42", "r43", "r44"]);
    });

    it("keeps pages apart with no overlap", () => {
      const seen = [1, 2, 3].flatMap((page) => ids(pick(many, q({ page }), period).rows));
      expect(new Set(seen).size).toBe(45);
    });

    it("clamps a page past the end to the last page", () => {
      const p = pick(many, q({ page: 99 }), period);
      expect(p.page).toBe(3);
      expect(p.rows).toHaveLength(5);
    });

    it("clamps page 0 and negative pages to 1", () => {
      expect(pick(many, q({ page: 0 }), period).page).toBe(1);
      expect(pick(many, q({ page: -4 }), period).page).toBe(1);
    });

    it("fills a page exactly with no extra empty page", () => {
      const twenty = many.slice(0, 20);
      expect(pick(twenty, EMPTY, period)).toMatchObject({ pages: 1, total: 20 });
      expect(pick(many.slice(0, 21), q({ page: 2 }), period).rows).toHaveLength(1);
    });

    it("has one page for no rows", () => {
      expect(pick([], q({ page: 5 }), period)).toMatchObject({ pages: 1, page: 1, total: 0 });
    });
  });

  describe("facet counts", () => {
    const all: Row[] = [
      row("a", { area: "design", status: "done", flags: ["open"], date: "2026-01-10" }),
      row("b", { area: "design", status: "reversed", flags: ["open", "reopened"], date: "2026-02-10" }),
      row("c", { area: "sales", status: "done", flags: [], date: "2026-02-20" }),
      row("d", { area: "engineering", status: "not_found", flags: ["unreviewed"], date: "2026-02-21" }),
    ];

    it("counts every row when nothing is chosen, areas by size then name", () => {
      const p = pick(all, EMPTY, period);
      expect(p.areas).toEqual([["design", 2], ["engineering", 1], ["sales", 1]]);
      expect(p.flags).toEqual([["open", 2], ["reopened", 1], ["unreviewed", 1]]);
    });

    it("lists statuses in their fixed order and leaves out the empty ones", () => {
      const p = pick(all, EMPTY, period);
      expect(p.statuses).toEqual([["done", 2], ["reversed", 1], ["not_found", 1]]);
    });

    it("ignores its own facet but respects the others", () => {
      const p = pick(all, q({ area: "design", status: "done" }), period);
      expect(p.total).toBe(1);
      // areas ignore the area choice, keep status = done
      expect(p.areas).toEqual([["design", 1], ["sales", 1]]);
      // statuses ignore the status choice, keep area = design
      expect(p.statuses).toEqual([["done", 1], ["reversed", 1]]);
      // flags keep both
      expect(p.flags).toEqual([["open", 1]]);
    });

    it("lets a flag count ignore only the flag choice", () => {
      const p = pick(all, q({ flag: "reopened", area: "design" }), period);
      expect(p.total).toBe(1);
      expect(p.flags).toEqual([["open", 2], ["reopened", 1]]);
      expect(p.areas).toEqual([["design", 1]]);
    });

    it("applies the search to every facet", () => {
      const rs = [row("a", { area: "design", hay: "alpha" }), row("b", { area: "sales", hay: "beta" })];
      expect(pick(rs, q({ q: "alpha" }), period).areas).toEqual([["design", 1]]);
    });

    it("counts months ignoring the month choice", () => {
      const p = pick(all, q({ month: "2026-02", area: "design" }), period);
      expect(p.total).toBe(1);
      expect(Object.fromEntries(p.months)["2026-01"]).toBe(1);
      expect(Object.fromEntries(p.months)["2026-02"]).toBe(1);
      expect(Object.fromEntries(p.months)["2026-03"]).toBe(0);
    });

    it("does not count rows without an area or status", () => {
      const p = pick([row("a"), row("b", { area: "sales" })], EMPTY, period);
      expect(p.areas).toEqual([["sales", 1]]);
      expect(p.statuses).toEqual([]);
    });
  });

  describe("months", () => {
    it("covers the period from the first month to the last, with zero months present", () => {
      const p = pick([row("a", { date: "2026-03-15" })], EMPTY, period);
      expect(p.months).toHaveLength(12);
      expect(p.months[0]).toEqual(["2026-01", 0]);
      expect(p.months[11]).toEqual(["2026-12", 0]);
      expect(p.months[2]).toEqual(["2026-03", 1]);
    });

    it("crosses a year boundary", () => {
      const p = pick([row("a", { date: "2025-12-31" }), row("b", { date: "2026-01-01" }), row("c", { date: "2026-01-02" })], EMPTY, { since: "2025-11-20", until: "2026-02-03" });
      expect(p.months).toEqual([["2025-11", 0], ["2025-12", 1], ["2026-01", 2], ["2026-02", 0]]);
    });

    it("leaves out rows dated outside the period", () => {
      const p = pick([row("a", { date: "2020-01-01" })], EMPTY, period);
      expect(p.months.every(([, n]) => n === 0)).toBe(true);
      expect(p.total).toBe(1);
    });

    it("monthsOf gives one month for a period inside a month, and nothing when it ends before it starts", () => {
      expect(monthsOf({ since: "2026-05-02", until: "2026-05-30" })).toEqual(["2026-05"]);
      expect(monthsOf({ since: "2026-06-01", until: "2026-05-30" })).toEqual([]);
    });

    it("monthsOf spans several years", () => {
      const m = monthsOf({ since: "2024-11-01", until: "2026-02-01" });
      expect(m[0]).toBe("2024-11");
      expect(m.at(-1)).toBe("2026-02");
      expect(m).toHaveLength(16);
      expect(new Set(m).size).toBe(16);
    });
  });
});

describe("toHash and fromHash", () => {
  it("leaves out defaults", () => {
    expect(toHash(EMPTY)).toBe("");
    expect(toHash(q({ tab: "commitments" }))).toBe("#tab=commitments");
    expect(toHash(q({ page: 1, sort: "new" }))).toBe("");
  });

  it("round trips a full query", () => {
    const full: Query = { tab: "questions", q: "annual plans & more", area: "legal-compliance", status: "not_found", flag: "reopened", month: "2026-03", sort: "reopened", page: 4 };
    const h = toHash(full);
    expect(h.startsWith("#")).toBe(true);
    expect(fromHash(h)).toEqual(full);
  });

  it("round trips each field alone", () => {
    const cases: Partial<Query>[] = [{ tab: "shipped" }, { q: "hello world" }, { area: "design" }, { status: "outside" }, { flag: "overdue" }, { month: "2026-12" }, { sort: "old" }, { page: 7 }];
    for (const c of cases) expect(fromHash(toHash(q(c)))).toEqual(q(c));
  });

  it("round trips every tab, area, status, flag and sort", () => {
    const areas: Area[] = ["engineering", "product", "design", "research", "marketing", "sales", "finance", "people", "legal-compliance", "operations"];
    for (const area of areas) expect(fromHash(toHash(q({ area }))).area).toBe(area);
    const statuses: ProofStatus[] = ["done", "reversed", "not_found", "outside", "too_early", "no_action", "not_decision", "not_checked"];
    for (const status of statuses) expect(fromHash(toHash(q({ status }))).status).toBe(status);
    const flags: Flag[] = ["open", "reopened", "clash", "overdue", "unreviewed"];
    for (const flag of flags) expect(fromHash(toHash(q({ flag }))).flag).toBe(flag);
    for (const tab of ["decisions", "commitments", "questions", "shipped"] as const) expect(fromHash(toHash(q({ tab }))).tab).toBe(tab);
    for (const sort of ["new", "old", "reopened"] as const) expect(fromHash(toHash(q({ sort }))).sort).toBe(sort);
  });

  it("reads an empty hash, with or without the #, as the defaults", () => {
    expect(fromHash("")).toEqual(EMPTY);
    expect(fromHash("#")).toEqual(EMPTY);
  });

  it("accepts a hash without the leading #", () => {
    expect(fromHash("tab=shipped&page=2")).toMatchObject({ tab: "shipped", page: 2 });
  });

  it("falls back for unknown tab, area, status, flag and sort", () => {
    expect(fromHash("#tab=nope&area=marketing2&status=maybe&flag=hot&sort=random")).toEqual(EMPTY);
    expect(fromHash("#tab=&area=&status=&flag=&sort=")).toEqual(EMPTY);
    expect(fromHash("#tab=DECISIONS")).toEqual(EMPTY);
  });

  it("keeps the valid parts when others are garbage", () => {
    expect(fromHash("#tab=questions&area=nope&page=3")).toEqual(q({ tab: "questions", page: 3 }));
  });

  it("falls back for a badly formed month", () => {
    for (const m of ["2026", "2026-1", "26-03", "2026-03-01", "march", "2026/03", " 2026-03", "2026-03\n"]) {
      expect(fromHash(`#month=${encodeURIComponent(m)}`).month, m).toBe("");
    }
    expect(fromHash("#month=2026-03").month).toBe("2026-03");
  });

  it("falls back to page 1 for 0, negatives, fractions and words", () => {
    for (const p of ["0", "-1", "1.5", "abc", "", " ", "NaN", "Infinity"]) {
      expect(fromHash(`#page=${encodeURIComponent(p)}`).page, p).toBe(1);
    }
    expect(fromHash("#page=12").page).toBe(12);
  });

  it("cuts a 1000-character search to 200", () => {
    const long = "a".repeat(1000);
    const out = fromHash(`#q=${long}`);
    expect(out.q).toBe("a".repeat(200));
    expect(fromHash(toHash(q({ q: long }))).q).toHaveLength(200);
  });

  it("ignores unknown keys and a malformed percent sequence", () => {
    expect(fromHash("#evil=1&__proto__=x&tab=shipped")).toEqual(q({ tab: "shipped" }));
    expect(() => fromHash("#q=%E0%A4%A&tab=shipped")).not.toThrow();
    expect(fromHash("#q=%E0%A4%A&tab=shipped").tab).toBe("shipped");
  });

  // A month like 2026-13 has the right shape but is not a month; the filter then matches nothing.
  it("falls back for a month that does not exist", () => {
    expect(fromHash("#month=2026-13").month).toBe("");
    expect(fromHash("#month=2026-00").month).toBe("");
  });
});
