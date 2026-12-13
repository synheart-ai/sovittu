// Puts a report's JSON into the offline report page, the way the backend does it.
// Usage: node scripts/embed-report.ts <report.json> <out.html>
//
// The JSON goes inside <script type="application/json" id="sovittu-data">.
// "<" is escaped so text from Slack can never close the script tag early.

import { readFileSync, writeFileSync } from "node:fs";

const [jsonPath, outPath] = process.argv.slice(2);
if (!jsonPath || !outPath) {
  console.error("usage: node scripts/embed-report.ts <report.json> <out.html>");
  process.exit(1);
}
const page = readFileSync(new URL("../dist/report/report.html", import.meta.url), "utf8");
const data = JSON.stringify(JSON.parse(readFileSync(jsonPath, "utf8"))).replace(/</g, "\\u003c");
const slot = /(<script type="application\/json" id="sovittu-data">)null(<\/script>)/;
if (!slot.test(page)) throw new Error("data slot not found in dist/report/report.html; run `pnpm build:report` first");
writeFileSync(outPath, page.replace(slot, (_, a, b) => a + data + b));
console.log(`wrote ${outPath}`);
