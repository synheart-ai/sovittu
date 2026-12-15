import { EMOJI } from "./emoji";

/**
 * The few marks messages use: Markdown from GitHub and Linear, and Slack's
 * *bold*, _italic_, ~strike~, :emoji: and @mentions. This reads them into plain data; RichText
 * draws it. Message text never becomes HTML.
 */
export type Span =
  | string
  | { kind: "code"; text: string }
  | { kind: "link"; url: string; text: string }
  | { kind: "strong"; spans: Span[] }
  | { kind: "em"; spans: Span[] }
  | { kind: "del"; spans: Span[] }
  | { kind: "mention"; text: string };

export type Block =
  | { kind: "p"; lines: Span[][] }
  | { kind: "h"; spans: Span[] }
  | { kind: "ul" | "ol"; items: Span[][] }
  | { kind: "pre"; text: string };


/** Code sits between two runs of backticks of the same length. */
const CODE = "(?<ticks>`+)(?<code>[^\\n]*?[^`\\n])\\k<ticks>(?!`)";

/** One alternative per mark; the one that starts first wins, so code and links keep their insides. */
const MARK = new RegExp(
  [
    CODE,
    "\\[(?<label>[^\\]\\n]+)\\]\\((?<to>https?:\\/\\/[^\\s)]+)\\)",
    "(?<url>https?:\\/\\/[^\\s<>()\\[\\]`\"']*[^\\s<>()\\[\\]`\"'.,:;!?*])",
    // Bold: the marks hug the words, and code inside it may hold stars.
    "\\*\\*(?=\\S)(?<bold>(?:`[^`\\n]+`|\\*(?!\\*)|[^*\\n`])+?)(?<=\\S)\\*\\*",
    "(?<=^|\\s)\\*(?<slack>[^*\\s](?:[^*\\n]*[^*\\s])?)\\*(?=$|[\\s.,:;!?)])",
    // Italic and strike hug words too, and start a word: snake_case and ~/path stay as they are.
    "(?<=^|[\\s(])_(?<em>[^_\\s](?:[^_\\n]*[^_\\s])?)_(?=$|[\\s.,:;!?)])",
    "(?<=^|[\\s(])(?<tilde>~~?)(?<del>[^~\\s](?:[^~\\n]*[^~\\s])?)\\k<tilde>(?=$|[\\s.,:;!?)])",
    ":(?<emoji>[a-z0-9_+-]+)(?:::skin-tone-[2-6])?:",
    "(?<=^|\\s)@(?<mention>[A-Z][\\w.-]*(?: [A-Z][a-z]+)?|(?:here|channel|everyone)(?!\\w))",
    // Slack markup a message kept: <@U123|name>, <!here>, <https://…|label>.
    "<@(?<uid>[UW][A-Z0-9]+)(?:\\|(?<uname>[^>\\n]+))?>",
    "<!(?<special>here|channel|everyone)(?:\\|[^>\\n]*)?>",
    "<(?<slackurl>https?:\\/\\/[^|>\\s]+)(?:\\|(?<slacklabel>[^>\\n]+))?>",
    "\\[image: (?<image>[^\\]]+)\\]",
  ].join("|"),
  "g",
);

/** A short name for a link: "api #12", "ENG-34", or the host and last part. */
export function linkLabel(url: string): string {
  let u: URL;
  try {
    u = new URL(url);
  } catch {
    return url;
  }
  if (u.hostname === "github.com") {
    const item = u.pathname.match(/^\/[^/]+\/([^/]+)\/(?:pull|issues)\/(\d+)/);
    if (item) return `${item[1]} #${item[2]}`;
    const repo = u.pathname.match(/^\/[^/]+\/([^/]+)\/?$/);
    if (repo) return repo[1];
  }
  const issue = u.hostname === "linear.app" ? u.pathname.match(/issue\/([A-Za-z0-9]+-\d+)/) : null;
  if (issue) return issue[1];
  const last = u.pathname.split("/").filter(Boolean).pop();
  const short = u.hostname.replace(/^www\./, "") + (last ? "/" + last : "");
  return short.length > 42 ? short.slice(0, 41) + "…" : short;
}

const bare = (s: string) => s.replace(/^https?:\/\//, "");
/** Backticks escaped by a shell script still mean code. */
const plainTicks = (s: string) => s.replace(/\\`/g, "`");
const NOBODY: ReadonlySet<string> = new Set();

/** `names` are people known to the report, so "@First Last" can read as one name. */
export function inline(source: string, names = NOBODY): Span[] {
  const src = plainTicks(source)
    // "example.com/x (https://example.com/x)" is one link written twice.
    .replace(/(\S+) \((https?:\/\/[^\s)]+)\)/g, (all, text, url) => (bare(url) === bare(text) ? url : all));
  const out: Span[] = [];
  const text = (s: string) => {
    if (!s) return;
    const last = out[out.length - 1];
    if (typeof last === "string") out[out.length - 1] = last + s;
    else out.push(s);
  };
  let at = 0;
  for (const m of src.matchAll(MARK)) {
    text(src.slice(at, m.index));
    at = m.index + m[0].length;
    const g = m.groups!;
    if (g.code !== undefined) out.push({ kind: "code", text: g.code.trim() || g.code });
    else if (g.to !== undefined) out.push({ kind: "link", url: g.to, text: g.label.startsWith("http") ? linkLabel(g.to) : g.label.replace(/`/g, "") });
    else if (g.url !== undefined) out.push({ kind: "link", url: g.url, text: linkLabel(g.url) });
    else if (g.bold !== undefined || g.slack !== undefined) out.push({ kind: "strong", spans: inline(g.bold ?? g.slack, names) });
    else if (g.em !== undefined) out.push({ kind: "em", spans: inline(g.em, names) });
    else if (g.del !== undefined) out.push({ kind: "del", spans: inline(g.del, names) });
    else if (g.uid !== undefined) out.push({ kind: "mention", text: "@" + (g.uname?.replace(/^@/, "") || "someone") });
    else if (g.special !== undefined) out.push({ kind: "mention", text: "@" + g.special });
    else if (g.slackurl !== undefined) out.push({ kind: "link", url: g.slackurl, text: g.slacklabel ?? linkLabel(g.slackurl) });
    else if (g.mention !== undefined) {
      // "@Sam Ortiz" is one name; in "@Sam Please look" the next sentence has begun.
      const space = g.mention.indexOf(" ");
      const name = space < 0 || names.has(g.mention) ? g.mention : g.mention.slice(0, space);
      out.push({ kind: "mention", text: "@" + name });
      text(g.mention.slice(name.length));
    }
    else if (g.image !== undefined) out.push({ kind: "code", text: "image: " + g.image });
    else text(EMOJI[g.emoji] ?? m[0]);
  }
  text(src.slice(at));
  return out;
}

const ANY_CODE = new RegExp(CODE, "g");
/** Bold opened on this line and not closed on it. A path like app/** is not an opening. */
const opensBold = (line: string) => /(^|[\s(])\*\*(?![\s*/])(?!.*\S\*\*)/.test(line.replace(ANY_CODE, "x"));

/** Bold that wraps onto the next line stays one piece, as in Markdown. */
function joinBold(lines: string[]): string[] {
  const out: string[] = [];
  for (const line of lines) {
    const last = out[out.length - 1];
    if (last !== undefined && opensBold(last) && /\S\*\*/.test(line)) out[out.length - 1] = `${last} ${line.trimStart()}`;
    else out.push(line);
  }
  return out;
}

/** Slack allows ``` anywhere. Gives each fence its own line, keeping a language tag with it. */
const fenceLines = (s: string) => s.replace(/([^\s`][ \t]*)```/g, "$1\n```").replace(/(?<!`)```(?!`)(?![\w+#.-]*[ \t]*(?:\n|$))/g, "```\n");

export function blocks(src: string, names = NOBODY): Block[] {
  const read = (s: string) => inline(s, names);
  const out: Block[] = [];
  let para: string[] = [];
  let list: { kind: "ul" | "ol"; items: Span[][] } | null = null;
  let pre: string[] | null = null;
  const flush = () => {
    if (para.length) out.push({ kind: "p", lines: joinBold(para).map(read) });
    if (list) out.push(list);
    para = [];
    list = null;
  };

  for (const line of fenceLines(plainTicks(src)).split("\n")) {
    if (/^\s*```/.test(line)) {
      if (pre) out.push({ kind: "pre", text: pre.join("\n") });
      else flush();
      pre = pre ? null : [];
      continue;
    }
    if (pre) {
      pre.push(line);
      continue;
    }
    if (!line.trim()) {
      flush();
      continue;
    }
    const heading = line.match(/^#{1,6}\s+(.*)/);
    if (heading) {
      flush();
      out.push({ kind: "h", spans: read(heading[1]) });
      continue;
    }
    // A table row reads as one line of cells.
    if (/^\s*\|/.test(line)) {
      flush();
      const cells = line.replace(/^\s*\||\|\s*$/g, "").split("|");
      if (!/^\s*\|[\s:|-]+$/.test(line)) out.push({ kind: "p", lines: [read(cells.map((c) => c.trim()).join(" · "))] });
      continue;
    }
    const item = line.match(/^\s*(?:[-*•]|(\d+)\.)\s+(.*)/);
    const kind = item ? (item[1] ? "ol" : "ul") : null;
    // A list and a paragraph never mix, and neither do the two kinds of list.
    if (kind ? para.length > 0 || (list && list.kind !== kind) : list) flush();
    if (item && kind) {
      list ??= { kind, items: [] };
      list.items.push(read(item[2]));
    } else {
      para.push(line);
    }
  }
  if (pre) out.push({ kind: "pre", text: pre.join("\n") });
  flush();
  return out;
}
