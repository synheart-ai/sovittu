import type { Report } from "../../contract/report";
import { clashes, fields, isPromise, openLine, status, textOf, type Entry, type Jump } from "./facts";

interface Props {
  x: Entry;
  report: Report;
  /** Why it is on the "Three to settle" card. */
  note?: string;
  onJump: (to: Jump) => void;
  onOpen: (other: Entry) => void;
}

/** The summary at the top: a decision as a boarding pass, a commitment as a striped ticket. */
export function Pass({ x, report, note, onJump, onOpen }: Props) {
  const promise = isPromise(x);
  const { label, tone } = status(x);
  const clash = clashes(x, report);
  const why = note ?? openLine(x, clash.length > 0);
  const text = textOf(x);

  return (
    <section class={`dt-pass${promise ? " promise" : ""}`}>
      <div class="dt-pass-in">
        <div class="dt-pass-head">
          <i class="dt-pass-mark" aria-hidden="true" />
          <span class="what" title={promise ? "Promise" : `${x.scope} · ${x.subject}`}>
            {promise ? (
              "Promise"
            ) : (
              <>
                <span class="scope">{x.scope} · </span>
                {x.subject}
              </>
            )}
          </span>
          <span class={`state ${tone}`}>{label}</span>
          <span class="no">No. {x.id}</span>
        </div>
        <div class="dt-pass-top">
          <h2 class={`dt-h${text.length > 110 ? " long" : ""}`}>{text}</h2>
        </div>
        {promise ? (
          <div class="dt-rule" />
        ) : (
          <div class="dt-perf">
            <i />
            <i />
          </div>
        )}
        <div class="dt-pass-bottom">
          <div class="dt-fields">
            {fields(x).map((f) => {
              const inner = (
                <>
                  <span class="dt-lab">{f.label}</span>
                  <span class="dt-val">
                    <b>{f.value}</b>
                    {f.sub && <small>{f.sub}</small>}
                  </span>
                </>
              );
              const title = `${f.label}: ${f.value}${f.sub ? `, ${f.sub}` : ""}`;
              return f.jump ? (
                <button key={f.label} type="button" class={`dt-field ${f.tone}`} title={title} onClick={() => onJump(f.jump!)}>
                  {inner}
                </button>
              ) : (
                <div key={f.label} class={`dt-field ${f.tone}`} title={title}>
                  {inner}
                </div>
              );
            })}
          </div>
          {why && <p class="dt-why">{why}</p>}
          {clash.map(({ other, resolved }) => (
            <button key={other.id} type="button" class="dt-clash" title={other.statement} onClick={() => onOpen(other)}>
              <b>{resolved ? "Clashed with, now settled" : "May clash with"}</b>
              <span>{other.title ?? other.statement}</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
