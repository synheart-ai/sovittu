import { API_BASE, DEMO } from "../config";
import { SCHEMA_VERSION, type Report } from "../contract/report";

export type ReportSource = "embedded" | "api" | "sample";

// The sample is only bundled into the demo and the dev server, never into a real report.
const SAMPLE_ALLOWED = import.meta.env.DEV || DEMO;
// In development, call the API only when a backend is running (VITE_DEV_API=1).
const USE_API = !DEMO && (import.meta.env.PROD || import.meta.env.VITE_DEV_API === "1");

function check(data: unknown): Report {
  const r = data as Partial<Report> | null;
  if (!r || typeof r !== "object" || r.schemaVersion !== SCHEMA_VERSION || !r.metrics || !Array.isArray(r.decisions)) {
    throw new Error("This report was made by a different version of Sovittu.");
  }
  return r as Report;
}

/** Report JSON the backend placed inside the page (the offline report file). */
function embedded(): Report | null {
  const el = document.getElementById("sovittu-data");
  const text = el?.textContent?.trim();
  if (!text || text === "null") return null;
  return check(JSON.parse(text));
}

/**
 * Finds the report, in this order:
 * 1. data embedded in the page (the offline report),
 * 2. the backend's API (the local tool or the hosted version),
 * 3. the bundled sample (the demo, and development without a backend).
 */
export async function loadReport(): Promise<{ report: Report; source: ReportSource }> {
  const inPage = embedded();
  if (inPage) return { report: inPage, source: "embedded" };
  if (USE_API) {
    try {
      const res = await fetch(`${API_BASE}/api/report`, { headers: { accept: "application/json" } });
      if (res.ok) return { report: check(await res.json()), source: "api" };
    } catch {
      // No backend reachable.
    }
  }
  if (SAMPLE_ALLOWED) {
    const mod = await import("../../fixtures/sample-report.json");
    return { report: check(mod.default), source: "sample" };
  }
  throw new Error("Couldn’t reach Sovittu. Is `sovittu review` running?");
}
