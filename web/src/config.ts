// Where the backend lives, and whether this build is the public demo.
//
// - Local tool:   the app is served by `sovittu review` itself, so API calls use the same origin.
// - Hosted:       set VITE_API_BASE to the API's address at build time.
// - Demo:         set VITE_DEMO=1. No backend at all; the bundled sample report is used.
export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, "") ?? "";
export const DEMO = import.meta.env.VITE_DEMO === "1";
