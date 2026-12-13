// One proof status per decision or commitment, and its words. See ProofStatus in the contract.

import type { Evidence, ProofStatus } from "../contract/report";

/** Every proof status, in the order the sources panel lists them. */
export const STATUS_ORDER: ProofStatus[] = ["done", "reversed", "not_found", "outside", "too_early", "no_action", "not_decision", "not_checked"];
export const STATUS_TITLE: Record<ProofStatus, string> = {
  done: "Carried out",
  reversed: "Reversed or dropped",
  not_found: "No proof found",
  outside: "Proof would be in a tool that wasn’t read",
  too_early: "Too early to tell",
  no_action: "Nothing to carry out (a choice or a standing rule)",
  not_decision: "Not a decision",
  not_checked: "Not checked yet",
};
/** The status, or for a report written before statuses, the one its evidence state implies. */
export const statusOf = (x: { evidence: Evidence }): ProofStatus =>
  x.evidence.status ?? (x.evidence.state === "found" ? "done" : x.evidence.state === "contrary" ? "reversed" : "not_found");
