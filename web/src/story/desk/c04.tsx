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
        <div class="k" style={`position: absolute; left: 54px; top: 100px; font-size: ${m.o4.length > 2 ? 214 : 258}px; display: flex`}>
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
        <p class="up lead" style="--d: .6s; position: absolute; left: 64px; width: 560px; top: 382px; font-size: 44px; line-height: 1.02; font-weight: 800; letter-spacing: -.035em">
          {m.evidenceLine}
        </p>
        {" "}
        <div class="up" style="--d: 2.3s; position: absolute; left: 64px; width: 600px; top: 560px; display: flex; align-items: center; gap: 20px">
          <span class="k" style="font-size: 83px; white-space: nowrap">
            {m.median.n}
          </span>
          <span style="font-size: 19px; line-height: 1.3; font-weight: 650">
            {m.median.text}
          </span>
        </div>
        {" "}
        <p class="up mono" style="--d: .7s; position: absolute; left: 760px; right: 64px; top: 112px; font-size: 13px; line-height: 1.4; color: var(--c-dark-42-ink)">
          {m.evidenceNote}
        </p>
        {" "}
        <div style="position: absolute; left: 760px; right: 64px; top: 156px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px">
          {m.evidenceTickets.map((t, i) =>
            t.found ? (
<div class="up" {...opens(t.open)} style={`--d: ${(0.7 + i * 0.05).toFixed(2)}s; position: relative; height: 96px; border-radius: 12px; background: #ffffff; padding: 16px 22px; box-sizing: border-box; -webkit-mask: radial-gradient(circle at 0 50%, transparent 9px, #000 9.5px) left/51% 100% no-repeat, radial-gradient(circle at 100% 50%, transparent 9px, #000 9.5px) right/51% 100% no-repeat; mask: radial-gradient(circle at 0 50%, transparent 9px, #000 9.5px) left/51% 100% no-repeat, radial-gradient(circle at 100% 50%, transparent 9px, #000 9.5px) right/51% 100% no-repeat`}>
                <p class="mono" style="font-size: 12px; color: var(--c-ink-66)">
                  {t.id}
                </p>
                <p style="display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; margin-top: 3px; padding-right: 64px; font-size: 18px; line-height: 1.15; font-weight: 750">
                  {t.text}
                </p>
                <span class="stamp lab" style={`--d: ${(1.2 + i * 0.08).toFixed(2)}s; --r: ${i % 2 ? 5 : -7}deg; position: absolute; right: 16px; top: 14px; padding: 4px 8px; border: 2px solid var(--c-mid); border-radius: 5px; color: var(--c-mid); font-size: 12px`}>
                  {"Found"}
                </span>
              </div>
            ) : (
<div class="up" {...opens(t.open)} style={`--d: ${(0.7 + i * 0.05).toFixed(2)}s; position: relative; height: 96px; border-radius: 12px; border: 2px dashed color-mix(in srgb, var(--c-ink) 35%, transparent); padding: 14px 20px; box-sizing: border-box`}>
                <p class="mono" style="font-size: 12px; color: var(--c-dark-42-ink)">
                  {t.id}
                </p>
                <span class="lab" style="position: absolute; right: 22px; top: 18px; font-size: 12px; color: var(--c-dark-42-ink)">
                  {"Not found"}
                </span>
                <p style="display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; margin-top: 3px; padding-right: 64px; font-size: 18px; line-height: 1.15; font-weight: 750; color: var(--c-dark-42-ink)">
                  {t.text}
                </p>
              </div>
            ),
          )}
        </div>
        {" "}
        <div aria-hidden="true" class="fadein " style="--d: 1.4s; position: absolute; left: 64px; top: 706px; pointer-events: none; ">
          <div style="transform: scale(0.84); transform-origin: 0 0">
            <svg class="ilx" aria-hidden="true" width="380" height="214" viewBox="0 0 380 214">
              <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <ellipse cx="190" cy="206" rx="170" ry="7" fill="color-mix(in srgb, var(--c-ink) 22%, transparent)" stroke="none" />
                <path d="M46 140 v58" stroke-width="7" stroke="var(--c-dark)" />
                <path d="M46 140 v58" stroke-width="3" stroke="var(--c-mid)" />
                <rect x="32" y="196" width="28" height="8" rx="4" fill="var(--c-night)" />
                <path d="M334 140 v58" stroke-width="7" stroke="var(--c-dark)" />
                <path d="M334 140 v58" stroke-width="3" stroke="var(--c-mid)" />
                <rect x="320" y="196" width="28" height="8" rx="4" fill="var(--c-night)" />
                <rect x="26" y="98" width="344" height="30" rx="15" fill="var(--c-paper)" />
                <path d="M362 104 q8 4 8 12" fill="none" stroke="var(--c-soft)" stroke-width="3" />
                <path d="M27 112 L41 98 H355 L341 112 Z" fill="var(--c-night)" />
                <path class="i-dash" d="M36 105 H350" stroke="var(--c-dark)" stroke-width="5" stroke-dasharray="10 10" />
                <g class="i-env" style="--cd: 0.00s; --tx: 128px">
                  <rect x="26" y="76" width="32" height="22" rx="2.5" fill="#ffffff" />
                  <path d="M26 98 L39.44 87.0 M58 98 L44.56 87.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                  <path d="M27 77 L42.0 88.76 L57 77" fill="#f2f7fb" />
                  <rect x="49" y="79" width="6" height="7" fill="var(--c-accent)" stroke-width="1" />
                  <circle cx="42.0" cy="88.76" r="2.6" fill="var(--c-light)" stroke-width="1" />
                </g>
                <g class="i-box" style="--cd: 0.00s; --tx: 128px">
                  <path d="M196 74 l8 -8 h34 l-8 8 z" fill="var(--c-paper)" />
                  <path d="M230 74 l8 -8 v28 l-8 8 z" fill="var(--c-mid)" />
                  <rect x="196" y="74" width="34" height="28" fill="var(--c-soft)" />
                  <path d="M198 97 h30" stroke="var(--c-mid)" stroke-opacity=".35" stroke-width="3" />
                  <path d="M209.0 74 v11.76 h8 v-11.76 M213.5 70.0 l4 0" fill="var(--c-dark)" stroke-width="1.4" />
                  <path d="M217.0 66 l-8 8 h8 l8 -8 z" fill="var(--c-dark)" stroke-width="1.2" />
                  <rect x="201" y="89.4" width="14.28" height="8.4" fill="#ffffff" stroke-width="1.2" />
                  <path d="M204.0 92.4 v2.4000000000000004" stroke-width="1.8" />
                  <path d="M206.6 92.4 v2.4000000000000004" stroke-width="1.2" />
                  <path d="M209.2 92.4 v2.4000000000000004" stroke-width="1.2" />
                  <path d="M211.8 92.4 v2.4000000000000004" stroke-width="1.8" />
                </g>
                <g class="i-env" style="--cd: -1.20s; --tx: 128px">
                  <rect x="26" y="76" width="32" height="22" rx="2.5" fill="#ffffff" />
                  <path d="M26 98 L39.44 87.0 M58 98 L44.56 87.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                  <path d="M27 77 L42.0 88.76 L57 77" fill="#f2f7fb" />
                  <rect x="49" y="79" width="6" height="7" fill="var(--c-light)" stroke-width="1" />
                  <circle cx="42.0" cy="88.76" r="2.6" fill="var(--c-light)" stroke-width="1" />
                </g>
                <g class="i-box" style="--cd: -1.20s; --tx: 128px">
                  <path d="M196 74 l8 -8 h34 l-8 8 z" fill="var(--c-paper)" />
                  <path d="M230 74 l8 -8 v28 l-8 8 z" fill="var(--c-mid)" />
                  <rect x="196" y="74" width="34" height="28" fill="var(--c-soft)" />
                  <path d="M198 97 h30" stroke="var(--c-mid)" stroke-opacity=".35" stroke-width="3" />
                  <path d="M209.0 74 v11.76 h8 v-11.76 M213.5 70.0 l4 0" fill="var(--c-dark)" stroke-width="1.4" />
                  <path d="M217.0 66 l-8 8 h8 l8 -8 z" fill="var(--c-dark)" stroke-width="1.2" />
                  <rect x="201" y="89.4" width="14.28" height="8.4" fill="#ffffff" stroke-width="1.2" />
                  <path d="M204.0 92.4 v2.4000000000000004" stroke-width="1.8" />
                  <path d="M206.6 92.4 v2.4000000000000004" stroke-width="1.2" />
                  <path d="M209.2 92.4 v2.4000000000000004" stroke-width="1.2" />
                  <path d="M211.8 92.4 v2.4000000000000004" stroke-width="1.8" />
                </g>
                <g class="i-env" style="--cd: -2.40s; --tx: 128px">
                  <rect x="26" y="76" width="32" height="22" rx="2.5" fill="#ffffff" />
                  <path d="M26 98 L39.44 87.0 M58 98 L44.56 87.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                  <path d="M27 77 L42.0 88.76 L57 77" fill="#f2f7fb" />
                  <rect x="49" y="79" width="6" height="7" fill="var(--c-dark)" stroke-width="1" />
                  <circle cx="42.0" cy="88.76" r="2.6" fill="var(--c-light)" stroke-width="1" />
                </g>
                <g class="i-box" style="--cd: -2.40s; --tx: 128px">
                  <path d="M196 74 l8 -8 h34 l-8 8 z" fill="var(--c-paper)" />
                  <path d="M230 74 l8 -8 v28 l-8 8 z" fill="var(--c-mid)" />
                  <rect x="196" y="74" width="34" height="28" fill="var(--c-soft)" />
                  <path d="M198 97 h30" stroke="var(--c-mid)" stroke-opacity=".35" stroke-width="3" />
                  <path d="M209.0 74 v11.76 h8 v-11.76 M213.5 70.0 l4 0" fill="var(--c-dark)" stroke-width="1.4" />
                  <path d="M217.0 66 l-8 8 h8 l8 -8 z" fill="var(--c-dark)" stroke-width="1.2" />
                  <rect x="201" y="89.4" width="14.28" height="8.4" fill="#ffffff" stroke-width="1.2" />
                  <path d="M204.0 92.4 v2.4000000000000004" stroke-width="1.8" />
                  <path d="M206.6 92.4 v2.4000000000000004" stroke-width="1.2" />
                  <path d="M209.2 92.4 v2.4000000000000004" stroke-width="1.2" />
                  <path d="M211.8 92.4 v2.4000000000000004" stroke-width="1.8" />
                </g>
                <rect x="12" y="112" width="344" height="30" rx="15" fill="var(--c-paper)" />
                <path d="M24 136 h320" stroke="var(--c-soft)" stroke-width="4" />
                <path d="M26 117 h316" stroke="rgba(255,255,255,.55)" stroke-width="2" />
                <circle class="i-blink" cx="36" cy="127" r="5.5" fill="var(--c-accent)" style="--bd: 0.00s" />
                <circle class="i-blink" cx="58" cy="127" r="5.5" fill="var(--c-light)" style="--bd: 0.35s" />
                <circle class="i-blink" cx="80" cy="127" r="5.5" fill="var(--c-soft)" style="--bd: 0.70s" />
                <circle class="i-blink" cx="290" cy="127" r="5.5" fill="var(--c-soft)" style="--bd: 1.05s" />
                <circle class="i-blink" cx="312" cy="127" r="5.5" fill="var(--c-light)" style="--bd: 1.40s" />
                <circle class="i-blink" cx="334" cy="127" r="5.5" fill="var(--c-accent)" style="--bd: 1.75s" />
                <path d="M150 106 v-86 q0 -16 16 -16 h46 q16 0 16 16 v86 h-16 v-72 h-46 v72 z" fill="var(--c-dark)" />
                <path d="M228 106 l10 -10 v-74 q0 -14 -10 -18" fill="var(--c-ink-86)" />
                <path d="M156 30 q0 -18 16 -18 h18" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="3" />
                <rect class="i-beam" x="167" y="34" width="44" height="72" fill="var(--c-light)" stroke="none" />
                <path d="M167 34 h44" stroke="var(--c-light)" stroke-width="3" />
                <circle class="i-blink" cx="170" cy="20" r="4" fill="var(--c-light)" style="--bd: 0.0s" />
                <circle class="i-blink" cx="184" cy="20" r="4" fill="var(--c-light)" style="--bd: 0.3s" />
                <circle class="i-blink" cx="198" cy="20" r="4" fill="var(--c-light)" style="--bd: 0.6s" />
                <circle class="i-blink" cx="212" cy="20" r="4" fill="var(--c-light)" style="--bd: 0.9s" />
                <rect x="174" y="-14" width="30" height="20" rx="4" fill="var(--c-night)" />
                <path class="i-ok" d="M181 -4 l5 5 l10 -10" stroke="var(--c-light)" stroke-width="3" fill="none" />
                <path d="M189 6 v-2" stroke-width="3" />
              </g>
            </svg>
          </div>
        </div>
      </section>
      {" "}
    </>
  );
}
