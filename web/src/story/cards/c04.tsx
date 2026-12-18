import { Fragment } from "preact";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 04, ported from the design canvas.
export default function Card04({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide pale in-slam ${v.c4}`} aria-label={`${m.o4.map((o) => o.ch).join("")} percent of decisions had evidence`} style="background: var(--c-light); color: var(--c-ink)">
        {" "}
        <div class="k" style={`position: absolute; left: 14px; top: 52px; font-size: ${m.o4.length > 2 ? 118 : 134}px; display: flex`}>
          <span class="odo" role="img" aria-label={m.o4.map((o) => o.ch).join("")}>
            {m.o4.map((o: any, i: number) => (
              <Fragment key={i}>
                {o.dig && (
                  <>
                  <span class="oc">
                    <span class="os" style={`--y: ${o.y}; --d: ${o.d}`}>
                      {(o.s as any[]).map((n: any, i: number) => (
                        <Fragment key={i}>
                          <span>
                            {n}
                          </span>
                        </Fragment>
                      ))}
                    </span>
                  </span>
                  </>
                )}
                {o.sep && (
                  <>
                  <span>
                    {o.ch}
                  </span>
                  </>
                )}
              </Fragment>
            ))}
          </span>
          <span class="pop" style="--d: 2.3s; line-height: 1">
            {"%"}
          </span>
        </div>
        {" "}
        <p class="up lead" style="--d: .6s; position: absolute; left: 20px; right: 20px; top: 202px; font-size: 26px; line-height: 1.05; font-weight: 800; letter-spacing: -.035em">
          {m.evidenceLine}
        </p>
        {" "}
        <p class="up mono" style="--d: .7s; position: absolute; left: 20px; top: 266px; right: 20px; font-size: 11px; line-height: 1.35; color: var(--c-dark-42-ink)">
          {m.evidenceNote}
        </p>
        {" "}
        <div style="position: absolute; left: 20px; right: 20px; top: 302px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px">
          {m.evidenceTickets.map((t, i) =>
            t.found ? (
<div class="up" {...opens(t.open)} style={`--d: ${(0.7 + i * 0.05).toFixed(2)}s; position: relative; height: 70px; border-radius: 12px; background: #ffffff; padding: 8px 14px; box-sizing: border-box; -webkit-mask: radial-gradient(circle at 0 50%, transparent 7px, #000 7.5px) left/51% 100% no-repeat, radial-gradient(circle at 100% 50%, transparent 7px, #000 7.5px) right/51% 100% no-repeat; mask: radial-gradient(circle at 0 50%, transparent 7px, #000 7.5px) left/51% 100% no-repeat, radial-gradient(circle at 100% 50%, transparent 7px, #000 7.5px) right/51% 100% no-repeat`}>
                <p class="mono" style="font-size: 11px; color: var(--c-ink-66)">
                  {t.id}
                </p>
                <p style="display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; margin-top: 3px; font-size: 13.5px; line-height: 1.15; font-weight: 750">
                  {t.text}
                </p>
                <span class="stamp lab" style={`--d: ${(1.2 + i * 0.08).toFixed(2)}s; --r: ${i % 2 ? 5 : -7}deg; position: absolute; right: 9px; top: 5px; padding: 1px 5px; border: 2px solid var(--c-mid); border-radius: 5px; color: var(--c-mid); font-size: 11px`}>
                  {"Found"}
                </span>
              </div>
            ) : (
<div class="up" {...opens(t.open)} style={`--d: ${(0.7 + i * 0.05).toFixed(2)}s; position: relative; height: 70px; border-radius: 12px; border: 2px dashed color-mix(in srgb, var(--c-ink) 35%, transparent); padding: 6px 12px; box-sizing: border-box`}>
                <p class="mono" style="font-size: 11px; color: var(--c-dark-42-ink)">
                  {t.id}
                </p>
                <span class="lab" style="position: absolute; right: 10px; top: 7px; font-size: 11px; color: var(--c-dark-42-ink)">
                  {"Not found"}
                </span>
                <p style="display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; margin-top: 3px; font-size: 13.5px; line-height: 1.15; font-weight: 750; color: var(--c-dark-42-ink)">
                  {t.text}
                </p>
              </div>
            ),
          )}
        </div>
        {" "}
        <div class="up" style="--d: 2.3s; position: absolute; left: 20px; right: 20px; top: 702px; display: flex; align-items: center; gap: 14px">
          <span class="k" style="font-size: 55px; white-space: nowrap">
            {m.median.n}
          </span>
          <span style="font-size: 15px; line-height: 1.3; font-weight: 650">
            {m.median.text}
          </span>
        </div>
      </section>
      {" "}
    </>
  );
}
