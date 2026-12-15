import { describe, expect, it } from "vitest";
import { blocks, inline, linkLabel } from "../detail/markdown";
import { readQuote } from "../detail/quote";

describe("saved quotes", () => {
  it("splits the name from the message", () => {
    expect(readQuote("Maya Chen: Let’s ship it: today.")).toEqual({ kind: "chat", author: "Maya Chen", body: "Let’s ship it: today.", cut: false });
  });

  it("keeps text with no name as it is", () => {
    expect(readQuote("Deployed to production")).toMatchObject({ author: "", body: "Deployed to production" });
    expect(readQuote("a sentence far too long to be anybody's name at all: and the rest")).toMatchObject({ author: "" });
    expect(readQuote()).toMatchObject({ kind: "chat", author: "", body: "" });
  });

  it("reads what GitHub and Linear record as events", () => {
    expect(readQuote("GitHub: Merged pull request #33: Fix login https://github.com/acme/api/pull/33")).toEqual({
      kind: "event",
      author: "GitHub",
      verb: "merged",
      noun: "pull request",
      ref: "#33",
      title: "Fix login",
      url: "https://github.com/acme/api/pull/33",
    });
    expect(readQuote("GitHub: Closed pull request #34 without merging: Old idea")).toMatchObject({ verb: "closed", noun: "pull request", ref: "#34" });
    expect(readQuote("GitHub: Closed issue #12 as not planned: Dark mode")).toMatchObject({ verb: "closed", noun: "issue", title: "Dark mode" });
    expect(readQuote("Linear: Completed issue ENG-12: Move the queue")).toMatchObject({ verb: "completed", noun: "issue", ref: "ENG-12" });
    expect(readQuote("Linear: Completed project: Billing https://linear.app/acme/project/billing")).toMatchObject({ noun: "project", title: "Billing" });
  });

  it("treats the same words from a person as a message", () => {
    expect(readQuote("Maya: Merged pull request #33: Fix login").kind).toBe("chat");
  });

  it("reads the post that opens a pull request or issue", () => {
    expect(readQuote("Jon: Pull request #7: Cache search\n## Summary\nCaches results. …(cut)")).toEqual({
      kind: "write-up",
      author: "Jon",
      label: "Pull request #7",
      title: "Cache search",
      body: "Caches results.",
      cut: true,
    });
    expect(readQuote("Priya: Issue ENG-4: Rotate keys")).toMatchObject({ kind: "write-up", label: "Issue ENG-4", body: "" });
  });
});

describe("message formatting", () => {
  it("never treats message text as HTML", () => {
    expect(inline('<img src=x onerror="alert(1)">')).toEqual(['<img src=x onerror="alert(1)">']);
  });

  it("leaves code alone and names links", () => {
    expect(inline("Run `a*b*c` then see https://github.com/acme/api/pull/9.")).toEqual([
      "Run ",
      { kind: "code", text: "a*b*c" },
      " then see ",
      { kind: "link", url: "https://github.com/acme/api/pull/9", text: "api #9" },
      ".",
    ]);
    expect(linkLabel("https://linear.app/acme/issue/ENG-12/move")).toBe("ENG-12");
    expect(inline("Uses \\`Client\\`")).toEqual(["Uses ", { kind: "code", text: "Client" }]);
    expect(inline("**`/api/*`**: public, **without** a key")).toEqual([{ kind: "strong", spans: [{ kind: "code", text: "/api/*" }] }, ": public, ", { kind: "strong", spans: ["without"] }, " a key"]);
    expect(inline("match **/*.ts and **/*.tsx")).toEqual(["match **/*.ts and **/*.tsx"]);
    expect(inline("@Sam Ortiz and @Maya Please look", new Set(["Sam Ortiz"]))).toEqual([{ kind: "mention", text: "@Sam Ortiz" }, " and ", { kind: "mention", text: "@Maya" }, " Please look"]);
    expect(blocks("\\`\\`\\`\ncd app\n\\`\\`\\`")).toEqual([{ kind: "pre", text: "cd app" }]);
    expect(blocks("see ```{\na}``` ok")).toEqual([{ kind: "p", lines: [["see "]] }, { kind: "pre", text: "{\na}" }, { kind: "p", lines: [[" ok"]] }]);
    expect(blocks("```sql\nselect 1\n```")).toEqual([{ kind: "pre", text: "select 1" }]);
    expect(inline("(``no key``). `off` is **soft**")).toEqual(["(", { kind: "code", text: "no key" }, "). ", { kind: "code", text: "off" }, " is ", { kind: "strong", spans: ["soft"] }]);
    expect(blocks("on every window **including\nquiet ones** — so")).toEqual([{ kind: "p", lines: [["on every window ", { kind: "strong", spans: ["including quiet ones"] }, " — so"]] }]);
    expect(blocks("see app/**\nfor **more**")).toEqual([{ kind: "p", lines: [["see app/**"], ["for ", { kind: "strong", spans: ["more"] }]] }]);
  });

  it("reads bold, emoji and mentions the way Slack writes them", () => {
    expect(inline("*Yes* :+1: @Maya at 10:30:00 :unknown:")).toEqual([
      { kind: "strong", spans: ["Yes"] },
      " 👍 ",
      { kind: "mention", text: "@Maya" },
      " at 10:30:00 :unknown:",
    ]);
  });

  it("reads Slack italic, strike, shortcodes, @here and leftover markup", () => {
    expect(inline("_soon_ ~not now~ ~~gone~~ :wrench: :+1::skin-tone-3: @here")).toEqual([
      { kind: "em", spans: ["soon"] },
      " ",
      { kind: "del", spans: ["not now"] },
      " ",
      { kind: "del", spans: ["gone"] },
      " 🔧 👍 ",
      { kind: "mention", text: "@here" },
    ]);
    expect(inline("use my_var_name and ~/repo and a_b_")).toEqual(["use my_var_name and ~/repo and a_b_"]);
    expect(inline("ask <@U12AB|sam> or <@W9> <!channel>, see <https://example.com/a|the doc>")).toEqual([
      "ask ",
      { kind: "mention", text: "@sam" },
      " or ",
      { kind: "mention", text: "@someone" },
      " ",
      { kind: "mention", text: "@channel" },
      ", see ",
      { kind: "link", url: "https://example.com/a", text: "the doc" },
    ]);
    expect(inline("<script>alert(1)</script> :party-parrot:")).toEqual(["<script>alert(1)</script> :party-parrot:"]);
  });

  it("drops runs of blank lines between paragraphs", () => {
    expect(blocks("one\n\n\n\n\ntwo")).toEqual([
      { kind: "p", lines: [["one"]] },
      { kind: "p", lines: [["two"]] },
    ]);
  });

  it("groups lines into paragraphs, lists and code", () => {
    expect(blocks("Plan:\n- one\n- two\n\n```\nx = 1\n```\n## Next").map((b) => b.kind)).toEqual(["p", "ul", "pre", "h"]);
  });
});
