/**
 * A saved quote is "Name: message", as the audit writes it. Most are people
 * talking. GitHub and Linear also record what happened, and a pull request or
 * issue opens with its title and description.
 */
export type Quote =
  | { kind: "chat"; author: string; body: string; cut: boolean }
  | { kind: "write-up"; author: string; label: string; title: string; body: string; cut: boolean }
  | { kind: "event"; author: "GitHub" | "Linear"; verb: Verb; noun: Noun; ref: string; title: string; url?: string };

export type Verb = "merged" | "closed" | "completed" | "canceled";
export type Noun = "pull request" | "issue" | "project";

/** Longer than this before the first ": " is part of the message, not a name. */
const NAME_MAX = 40;
/** The connectors mark long text they shortened. */
const CUT = /\s*…\(cut\)\s*$/;

const LINK = String.raw`(?:\s+(https?:\/\/\S+))?$`;
const EVENTS: { by: "GitHub" | "Linear"; verb: Verb; noun: Noun; like: RegExp }[] = [
  { by: "GitHub", verb: "merged", noun: "pull request", like: new RegExp(String.raw`^Merged pull request (#\d+): ([\s\S]*?)` + LINK) },
  { by: "GitHub", verb: "closed", noun: "pull request", like: /^Closed pull request (#\d+) without merging: ([\s\S]*)$/ },
  { by: "GitHub", verb: "closed", noun: "issue", like: /^Closed issue (#\d+) as (?:completed|not planned): ([\s\S]*)$/ },
  { by: "Linear", verb: "completed", noun: "issue", like: new RegExp(String.raw`^Completed issue ([A-Za-z0-9]+-\d+): ([\s\S]*?)` + LINK) },
  { by: "Linear", verb: "canceled", noun: "issue", like: /^Canceled issue ([A-Za-z0-9]+-\d+): ([\s\S]*)$/ },
  { by: "Linear", verb: "completed", noun: "project", like: new RegExp(String.raw`^Completed project:() ([\s\S]*?)` + LINK) },
];

const WRITE_UP = /^(Pull request #\d+|Issue #\d+|Issue [A-Za-z0-9]+-\d+|Project): ([^\n]*)\n?([\s\S]*)$/;

export function readQuote(excerpt = ""): Quote {
  const at = excerpt.indexOf(": ");
  const named = at > 0 && at <= NAME_MAX && !excerpt.slice(0, at).includes("\n");
  const author = named ? excerpt.slice(0, at) : "";
  const said = named ? excerpt.slice(at + 2) : excerpt;
  const cut = CUT.test(said);
  const body = said.replace(CUT, "");

  for (const e of EVENTS) {
    const hit = author === e.by ? body.match(e.like) : null;
    if (hit) return { kind: "event", author: e.by, verb: e.verb, noun: e.noun, ref: hit[1], title: hit[2], url: hit[3] };
  }
  const post = body.match(WRITE_UP);
  if (post) {
    const text = post[3].replace(/^\s*## Summary\s*\n/, "").trim();
    return { kind: "write-up", author, label: post[1], title: post[2], body: text, cut };
  }
  return { kind: "chat", author, body, cut };
}
