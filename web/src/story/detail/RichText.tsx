import type { ComponentChildren } from "preact";
import { Fragment } from "preact";
import type { Block, Span } from "./markdown";

const spans = (xs: Span[]): ComponentChildren =>
  xs.map((s, i) =>
    typeof s === "string" ? (
      s
    ) : s.kind === "code" ? (
      <code key={i}>{s.text}</code>
    ) : s.kind === "link" ? (
      <a key={i} href={s.url} target="_blank" rel="noreferrer" title={s.url}>
        {s.text}
      </a>
    ) : s.kind === "strong" ? (
      <strong key={i}>{spans(s.spans)}</strong>
    ) : s.kind === "em" ? (
      <em key={i}>{spans(s.spans)}</em>
    ) : s.kind === "del" ? (
      <del key={i}>{spans(s.spans)}</del>
    ) : (
      <span key={i} class="dt-mention">
        {s.text}
      </span>
    ),
  );

/** A message's text, drawn from the plain data `blocks` reads. */
export function RichText({ blocks }: { blocks: Block[] }) {
  return (
    <>
      {blocks.map((b, i) =>
        b.kind === "p" ? (
          <p key={i}>
            {b.lines.map((line, k) => (
              <Fragment key={k}>
                {k > 0 && <br />}
                {spans(line)}
              </Fragment>
            ))}
          </p>
        ) : b.kind === "h" ? (
          <h4 key={i}>{spans(b.spans)}</h4>
        ) : b.kind === "pre" ? (
          <pre key={i}>{b.text}</pre>
        ) : (
          <b.kind key={i}>
            {b.items.map((item, k) => (
              <li key={k}>{spans(item)}</li>
            ))}
          </b.kind>
        ),
      )}
    </>
  );
}
