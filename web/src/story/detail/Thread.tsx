import { createContext, type ComponentChildren } from "preact";
import { useContext, useMemo, useRef, useState } from "preact/hooks";
import type { SourceRef } from "../../contract/report";
import { ch } from "../model";
import { clock, shortDate, shortDay, type Entry } from "./facts";
import { blocks } from "./markdown";
import type { Quote } from "./quote";
import { RichText } from "./RichText";
import { APPS, said, type Line, type Said, type Tag } from "./said";

const TAGS: Record<Tag, string> = { proof: "Proof", against: "Reversal", back: "Came back" };
const CAME_BACK = { revisit: "Revisited", revise: "Revised", reverse: "Reversed", question: "Questioned" };

/** A colour for each name, worked out from the name alone: nothing about a person is counted. */
function hue(name: string): string {
  let h = 2166136261;
  for (const c of name) h = Math.imul(h ^ c.codePointAt(0)!, 16777619);
  return `c${(h >>> 0) % 6}`;
}
const initials = (name: string) =>
  name
    .split(/[\s._-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("") || "?";

function Avatar({ name }: { name: string }) {
  const app = APPS.has(name);
  const tone = app ? "app" : !name || name === "Deactivated User" ? "gone" : hue(name);
  return (
    <span class={`dt-av ${tone}`} title={name || "Unknown"} aria-hidden="true">
      {name === "GitHub" ? "GH" : name === "Linear" ? "LN" : initials(name)}
    </span>
  );
}

/** Name, a tag if this message matters to the story, then when and where. */
function Who({ name, tag, at, where }: { name: string; tag?: Tag; at: string; where: string }) {
  return (
    <div class="dt-who">
      <b>{name || "Message"}</b>
      {APPS.has(name) && <span class="dt-tag app">App</span>}
      {tag && <span class={`dt-tag ${tag}`}>{TAGS[tag]}</span>}
      <time>{clock(at)}</time>
      <span class="in">{where}</span>
    </div>
  );
}

/** The report's authors, so an @mention of one of them is highlighted whole. */
export const Names = createContext<ReadonlySet<string>>(new Set());

/** Long text opens on request. */
function Text({ body, children }: { body: string; children?: ComponentChildren }) {
  const names = useContext(Names);
  const parts = useMemo(() => blocks(body, names), [body, names]);
  const long = body.length > 420 || parts.length > 5;
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  return (
    <>
      <div ref={box} class={`dt-text${long && !open ? " clamp" : ""}`}>
        <RichText blocks={parts} />
      </div>
      {long && (
        <button
          type="button"
          class="dt-expand"
          aria-expanded={open}
          onClick={() => {
            setOpen(!open);
            if (open) requestAnimationFrame(() => box.current?.scrollIntoView({ block: "nearest" }));
          }}
        >
          {open ? "Show less" : "Show all"}
        </button>
      )}
      {children}
    </>
  );
}

function Body({ quote }: { quote: Exclude<Quote, { kind: "event" }> }) {
  const cut = quote.cut && <p class="dt-cut">The report keeps only the start of this message.</p>;
  if (quote.kind === "chat") {
    if (!quote.body) return <p class="dt-cut">No message text was saved.</p>;
    return <Text body={quote.body}>{cut}</Text>;
  }
  return (
    <>
      <div class="dt-att write-up">
        <p class="dt-lab">{quote.label}</p>
        <p class="dt-att-title">{quote.title}</p>
        {quote.body && <Text body={quote.body} />}
      </div>
      {cut}
    </>
  );
}

function Message({ said: m, more }: { said: Said; more: boolean }) {
  if (m.quote.kind === "event") return null;
  return (
    <article class={`dt-msg${more ? " follow" : ""}`} data-tag={m.tag}>
      {more ? <time>{clock(m.ref.ts)}</time> : <Avatar name={m.quote.author} />}
      <div>
        {!more && <Who name={m.quote.author} tag={m.tag} at={m.ref.ts} where={ch(m.ref.channel)} />}
        <Body quote={m.quote} />
      </div>
    </article>
  );
}

const NOUNS = { "pull request": "pull requests", issue: "issues", project: "projects" };
const VERBS = { merged: "merged", closed: "closed", completed: "completed", canceled: "canceled" };

/** What an app recorded, as one post: a count, then a line for each. */
function Events({ items }: { items: Said[] }) {
  const [all, setAll] = useState(false);
  const rows = items.flatMap((m) => (m.quote.kind === "event" ? [{ ref: m.ref, q: m.quote }] : []));
  const kinds = new Map<string, { k: number; noun: keyof typeof NOUNS; verb: keyof typeof VERBS }>();
  for (const { q } of rows) {
    const key = `${q.noun} ${q.verb}`;
    kinds.set(key, { k: (kinds.get(key)?.k ?? 0) + 1, noun: q.noun, verb: q.verb });
  }
  const summary = [...kinds.values()]
    .map(({ k, noun, verb }) => `${k} ${k === 1 ? noun : NOUNS[noun]} ${noun === "pull request" && verb === "closed" ? "closed without merging" : VERBS[verb]}`)
    .join(", ");
  const channels = new Set(rows.map((r) => r.ref.channel));
  const tag = items.find((m) => m.tag)?.tag;
  const shown = all || rows.length <= 5 ? rows : rows.slice(0, 4);
  const first: SourceRef = rows[0].ref;
  const author = rows[0].q.author;

  return (
    <article class="dt-msg" data-tag={tag}>
      <Avatar name={author} />
      <div>
        <Who name={author} tag={tag} at={first.ts} where={channels.size > 1 ? `${channels.size} repos` : ch(first.channel)} />
        <div class="dt-text">{summary}</div>
        <div class="dt-att">
          {shown.map(({ ref, q }) => {
            const meta = `${kinds.size > 1 ? `${q.verb} · ` : ""}${ch(ref.channel)} · ${shortDay(ref.ts)}`;
            const inner = (
              <>
                <b>{q.ref}</b>
                <span title={q.title}>{q.title.replace(/`/g, "")}</span>
                <small>{meta}</small>
              </>
            );
            return q.url ? (
              <a key={ref.ts} class="dt-ev" href={q.url} target="_blank" rel="noreferrer">
                {inner}
              </a>
            ) : (
              <div key={ref.ts} class="dt-ev">
                {inner}
              </div>
            );
          })}
        </div>
        {shown.length < rows.length && (
          <button type="button" class="dt-expand" onClick={() => setAll(true)}>
            Show {rows.length - shown.length} more
          </button>
        )}
      </div>
    </article>
  );
}

function Change({ line }: { line: Extract<Line, { kind: "change" }> }) {
  const o = line.reopening;
  return (
    <article class="dt-change" data-tag="back" data-change={line.index}>
      <span class="dt-av">
        <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
          <path d="M6 3 2.8 6.2 6 9.4M3 6.2h6.4a3.4 3.4 0 0 1 0 6.8H7.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </span>
      <div>
        <b>
          {CAME_BACK[o.kind]} on {shortDate(o.date)}
        </b>
        <p class="dt-text">{o.summary}</p>
      </div>
    </article>
  );
}

/** The messages behind a decision or commitment, the way Slack shows them. */
export function Thread({ x }: { x: Entry }) {
  const { lines, people, count } = useMemo(() => said(x), [x]);
  return (
    <section class="dt-said" data-said>
      <header class="dt-said-head">
        <h3>What was said</h3>
        {people.length > 0 && (
          <div class="dt-people" title={people.join(", ")}>
            {people.slice(0, 4).map((name) => (
              <Avatar key={name} name={name} />
            ))}
            {people.length > 4 && <span class="dt-av rest">+{people.length - 4}</span>}
          </div>
        )}
        <span class="dt-msg-count">
          {count} {count === 1 ? "message" : "messages"}
        </span>
      </header>
      {lines.map((line, i) =>
        line.kind === "day" ? (
          <div key={i} class="dt-day">
            <span>{line.label}</span>
          </div>
        ) : line.kind === "change" ? (
          <Change key={i} line={line} />
        ) : line.kind === "events" ? (
          <Events key={i} items={line.said} />
        ) : (
          <Message key={i} said={line.said} more={line.more} />
        ),
      )}
    </section>
  );
}
