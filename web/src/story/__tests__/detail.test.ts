import { describe, expect, it } from "vitest";
import type { Decision } from "../../contract/report";
import { fields, listGroups, openLine, status } from "../detail/facts";
import { said } from "../detail/said";
import type { SourceGroup } from "../sources";

const ts = (iso: string) => `${Date.parse(iso) / 1000}`;
const msg = (iso: string, excerpt?: string, channel = "eng") => ({ channel, ts: ts(iso), excerpt });

const decision: Decision = {
  id: "D-1",
  subject: "Auth",
  statement: "Refresh stays on v1",
  scope: "Platform",
  firstDate: "2026-03-25",
  channels: ["eng", "acme/api"],
  state: "open",
  openReason: "reopened",
  sources: [msg("2026-03-25T09:00:00Z", "Maya: Keep it on v1?"), msg("2026-03-25T09:01:00Z", "Maya: Until the apps move."), msg("2026-03-25T22:30:00Z", "Jon: Agreed.")],
  evidence: {
    state: "found",
    date: "2026-03-26",
    kind: "pull_request",
    label: "PR #33 linked",
    sources: [msg("2026-03-26T10:00:00Z", "GitHub: Merged pull request #33: Fix refresh", "acme/api"), msg("2026-03-26T11:00:00Z", "GitHub: Closed issue #8 as completed: Refresh", "acme/api")],
  },
  reopenings: [{ date: "2026-10-30", kind: "revise", summary: "Moves to v2 later", channel: "eng", sources: [msg("2026-10-30T08:00:00Z", "Priya: Revisiting this.")] }],
};

describe("the card at the top", () => {
  it("sums up when it was decided, the proof and whether it came back", () => {
    expect(fields(decision).map((f) => `${f.label} ${f.value} ${f.sub}`)).toEqual(["Decided 25 Mar #eng +1", "Proof PR #33 1 day later", "Came back 30 Oct revised"]);
    expect(status(decision)).toEqual({ label: "Open", tone: "warn" });
  });

  it("does not repeat a clash that has its own line", () => {
    expect(openLine(decision, false)).toBe("Reopened and not settled since.");
    expect(openLine({ ...decision, openReason: "conflict" }, true)).toBe("");
  });
});

describe("what was said", () => {
  const { lines, people, count } = said(decision);

  it("keeps messages in order, by day, with one post for the apps' events", () => {
    expect(lines.map((l) => (l.kind === "day" ? l.label : l.kind))).toEqual([
      "Wednesday 25 March 2026",
      "message",
      "message",
      "message",
      "Thursday 26 March 2026",
      "events",
      "Friday 30 October 2026",
      "change",
      "message",
    ]);
    expect(count).toBe(6);
    expect(people).toEqual(["Maya", "Jon", "Priya"]);
  });

  it("drops the name only when the same person keeps typing", () => {
    expect(lines.flatMap((l) => (l.kind === "message" ? [l.more] : []))).toEqual([false, true, false, false]);
  });
});

describe("the list", () => {
  const group = (dates: string[]): SourceGroup[] => [{ title: "All", items: dates.map((firstDate, i) => ({ key: `${i}`, title: "", entry: { ...decision, id: `${i}`, firstDate } })) }];
  const dates = Array.from({ length: 14 }, (_, i) => `2026-${i < 7 ? "01" : "02"}-${String(i + 1).padStart(2, "0")}`);

  it("splits one long list into months", () => {
    expect(listGroups(group(dates)).map((g) => [g.title, g.items.length])).toEqual([["January", 7], ["February", 7]]);
  });

  it("keeps a list that is not in date order as it is", () => {
    expect(listGroups(group([...dates].reverse())).map((g) => g.title)).toEqual(["All"]);
  });
});
