import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import sample from "../../../fixtures/sample-report.json";
import type { Report } from "../../contract/report";
import { buildModel, ch } from "../model";
import { safeReport } from "../safe";

/** Fields that may show: dates, states, kinds and times, and the decisions and scopes the images are about. */
const SHOWN = new Set(["schemaVersion", "generatedAt", "since", "until", "date", "firstDate", "dueDate", "state", "status", "area", "openReason", "kind", "ts", "source", "subject", "statement", "scope"]);

/** The company text that must stay hidden: the workspace, promises, channels, evidence labels, quotes and ids. */
function companyText(r: Report): Set<string> {
  const out = new Set<string>();
  const walk = (v: unknown, key: string) => {
    if (typeof v === "string") {
      if (!SHOWN.has(key) && v.trim().length >= 3) out.add(v.trim());
    } else if (Array.isArray(v)) v.forEach((x) => walk(x, key));
    else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) walk(x, k);
  };
  walk(r, "");
  // Channels also show in their "#name" or repository form.
  for (const c of r.input.channels) out.add(ch(c));
  return out;
}

/**
 * What the images show, with the decisions and scopes blanked out. Those show on purpose, and their
 * words can match a channel by chance ("platform"), so the search looks at everything else.
 */
function leaks(r: Report): string[] {
  const safe = safeReport(r);
  const blank = (t: string) => "x".repeat(t.length);
  const shown = JSON.stringify(
    buildModel({
      ...safe,
      decisions: safe.decisions.map((d) => ({ ...d, subject: blank(d.subject), statement: blank(d.statement), scope: blank(d.scope) })),
      conflicts: safe.conflicts.map((c) => ({ ...c, scope: blank(c.scope) })),
      metrics: { ...safe.metrics, decisionsByScope: safe.metrics.decisionsByScope.map((x) => ({ ...x, scope: blank(x.scope) })) },
    }),
  );
  return [...companyText(r)].filter((t) => shown.includes(JSON.stringify(t).slice(1, -1)));
}

describe("safe images", () => {
  it("keeps every number", () => {
    const r = sample as Report;
    const a = buildModel(r);
    const b = buildModel(safeReport(r));
    expect(b.total).toBe(a.total);
    expect(b.read).toBe(a.read);
    // The poster names the top scope; that word is swapped, its numbers are not.
    expect(b.poster).toEqual(a.poster);
    expect(b.scopes).toEqual(a.scopes);
  });

  it("lets no company text through from the sample", () => {
    expect(leaks(sample as Report)).toEqual([]);
  });

  // A real report stays on this computer, outside the repository. When one is there, check it too.
  const real = new URL("../../../../sovittu-report/story-data-downloaded.json", import.meta.url);
  it.runIf(existsSync(real))("lets no company text through from a real report", () => {
    expect(leaks(JSON.parse(readFileSync(real, "utf8")) as Report)).toEqual([]);
  });
});
