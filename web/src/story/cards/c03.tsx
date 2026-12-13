import { bandType } from "../model";
import { opens } from "../open";
import type { CardProps } from "../types";

/** The five bands: share of the height, biggest type, colours. */
const BANDS = [
  { w: 158, max: 76, face: "background: var(--c-accent); color: var(--c-ink)" },
  { w: 122, max: 64, face: "background: var(--c-dark); color: #ffffff" },
  { w: 116, max: 57, face: "background: var(--c-light); color: var(--c-ink)" },
  { w: 98, max: 46, face: "background: var(--c-soft); color: var(--c-ink)" },
  { w: 84, max: 38, face: "background: var(--c-paper); color: var(--c-ink)" },
];

const QFACE = ["background: var(--c-accent); color: var(--c-ink)", "background: var(--c-dark); color: #ffffff", "background: var(--c-light); color: var(--c-ink)", "background: var(--c-soft); color: var(--c-ink)"];

// Card 03, ported from the design canvas.
export default function Card03({ v, m }: CardProps) {
  // Bands share the height, so fewer scopes get taller bands, not blank ones.
  const used = BANDS.slice(0, m.scopes.length);
  const sum = used.reduce((t, b) => t + b.w, 0);
  let y = 94;
  const rows = m.scopes.map((sc, i) => {
    const h = Math.round((BANDS[i].w / sum) * 540);
    const max = Math.round(BANDS[i].max * Math.min(1.3, h / BANDS[i].w));
    const row = { ...sc, top: y, h, type: bandType(sc.word, 350, max, h - 44) };
    y += h;
    return row;
  });
  return (
    <>
      {" "}
      <section class={`slide in-iris ${v.c3}`} aria-label={`Your top ${m.scopes.length === 1 ? "scope" : `${m.scopes.length} scopes`}`} style="background: var(--c-ink); color: #ffffff">
        {" "}
        <p class="up lead" style="--d: .64s; position: absolute; left: 20px; top: 52px; font-size: 26px; font-weight: 800; letter-spacing: -.035em">
          {"What filled your year"}
        </p>
        {" "}
        {rows.map((b, i) => (
          <div key={i} class={i % 2 ? "fromR" : "fromL"} {...opens(b.open)} style={`--d: ${0.6 + i * 0.1}s; position: absolute; left: 0; right: 0; top: ${b.top}px; height: ${b.h}px; ${BANDS[i].face}`}>
            <span class="mono" style="position: absolute; left: 20px; top: 14px; font-size: 12px; font-weight: 700">
              {b.no}
            </span>
            <span class="mono" style="position: absolute; right: 20px; top: 14px; font-size: 12px; font-weight: 700">
              {b.label}
              {i === 4 && m.moreScopes > 0 && <span style="opacity: .6">{` · +${m.moreScopes} more`}</span>}
            </span>
            <span class="k rm" style={`position: absolute; left: 14px; right: 20px; bottom: 10px; font-size: ${b.type.size}px`}>
              <span style={`--d: ${0.85 + i * 0.1}s`}>
                {b.type.lines.map((line, j) => (
                  <span key={j} style="display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                    {line}
                  </span>
                ))}
              </span>
            </span>
          </div>
        ))}
        {" "}
        <p class="up lead" style="--d: 1.4s; position: absolute; left: 20px; right: 20px; top: 652px; font-size: 22px; line-height: 1.15; font-weight: 800; letter-spacing: -.03em">
          {m.topShare.lead}
          <span style="color: var(--c-accent)">
            {m.topShare.mid}
          </span>
          {m.topShare.tail}
        </p>
        {" "}
        <div class="up" style="--d: 1.6s; position: absolute; left: 20px; right: 20px; top: 716px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px">
          {m.quarters.some((q) => q.scope) && m.quarters.map((q, i) => (
            <div key={i} {...opens(q.open)} style={`min-width: 0; ${QFACE[i]}; border-radius: 10px; padding: 8px 7px`}>
              <p class="lab" style="font-size: 11px">
                {q.q}
              </p>
              <p style={`margin-top: 4px; font-size: 12.5px; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis${q.quiet ? "; font-weight: 600; opacity: .55" : ""}`}>
                {q.text}
              </p>
            </div>
          ))}
        </div>
      </section>
      {" "}
      <div class={`tx tx-i ${v.c3}`} aria-hidden="true">
        <i style="--d: 0s; background: var(--c-accent)" />
        <i style="--d: .08s; background: var(--c-dark)" />
        <i style="--d: .16s; background: var(--c-light)" />
      </div>
      {" "}
    </>
  );
}
