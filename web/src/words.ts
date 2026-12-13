// Words every view uses for the same things, so the review page, the explorer and
// the story never call one status or area by two names.

import type { Area, ProofStatus } from "./contract/report";

export const AREA_TITLE: Record<Area, string> = {
  engineering: "Engineering", product: "Product", design: "Design", research: "Research", marketing: "Marketing",
  sales: "Sales", finance: "Finance", people: "People", "legal-compliance": "Legal & compliance", operations: "Operations",
};

export const STATUS_SHORT: Record<ProofStatus, string> = {
  done: "Carried out", reversed: "Reversed", not_found: "No proof", outside: "Other tool", too_early: "Too early",
  no_action: "Nothing to do", not_decision: "Not a decision", not_checked: "Not checked",
};