import { Fragment } from "preact";
import { fitTickets } from "../model";
import { opens } from "../open";
import type { CardProps } from "../types";

/** Ticket faces: background and text colour, then the colour of the tag line. */
const FACE = {
  ink: ["background: var(--c-ink); color: #ffffff", "var(--c-light)"],
  white: ["background: #ffffff", "var(--c-ink-66)"],
  paper: ["background: var(--c-paper)", "var(--c-dark-92)"],
  night: ["background: var(--c-night); color: #ffffff", "var(--c-accent-84)"],
} as const;

type Slot = { l: number; t: number; w: number; r: number; d: number; f: keyof typeof FACE; max?: number; lines?: number; ring?: boolean; cap?: number };

// Tickets in staggered rows of three and two, so none covers another's words.
// Listed in the order they fill: a short report fills the middle first.
const PILE: Slot[] = [
  { l: 952, t: 396, w: 212, r: -3, d: 0.8, f: "ink" },
  { l: 1066, t: 268, w: 212, r: 4, d: 0.85, f: "white" },
  { l: 838, t: 524, w: 212, r: -4, d: 0.95, f: "paper" },
  { l: 724, t: 400, w: 212, r: 5, d: 1, f: "night" },
  { l: 1180, t: 392, w: 212, r: -5, d: 1.1, f: "white" },
  { l: 838, t: 272, w: 212, r: -6, d: 1.15, f: "night" },
  { l: 1066, t: 528, w: 212, r: 3, d: 1.25, f: "ink" },
  { l: 952, t: 140, w: 212, r: -2, d: 1.3, f: "white", ring: true },
  { l: 952, t: 652, w: 212, r: 5, d: 1.4, f: "paper" },
  { l: 724, t: 144, w: 212, r: 6, d: 1.45, f: "paper" },
  { l: 1180, t: 136, w: 212, r: -7, d: 1.55, f: "ink" },
  { l: 724, t: 656, w: 212, r: -5, d: 1.6, f: "white" },
  { l: 1180, t: 648, w: 212, r: 4, d: 1.7, f: "night" },
];

// Card 01, ported from the design canvas.
export default function Card01({ v, m }: CardProps) {
  // Characters that fit on one line of a ticket.
  const tickets = fitTickets(m.ticketPool, PILE.map(() => 17));
  return (
    <>
      {" "}
      <section class={`slide bright in-show ${v.c1}`} aria-label={`You made ${m.total} decisions`} style="--t: .58s; background: var(--c-accent); color: var(--c-ink)">
        {" "}
        <p class="up lead" style="--d: .66s; position: absolute; left: 64px; top: 120px; font-size: 48px; font-weight: 800; letter-spacing: -.035em">
          {"You made"}
        </p>
        {" "}
        <div class="k" style="position: absolute; left: 56px; top: 190px; font-size: 189px">
          <span class="odo" role="img" aria-label={m.total}>
            {m.o1.map((o: any, i: number) => (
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
        </div>
        {" "}
        <p class="up lead" style="--d: .9s; position: absolute; left: 64px; top: 410px; font-size: 48px; font-weight: 800; letter-spacing: -.035em">
          {`decisions in ${m.year}.`}
        </p>
        {" "}
        <div class="up mono" style="--d: 1s; position: absolute; left: 64px; width: 600px; top: 500px; display: flex; gap: 8px; font-size: 14px; font-weight: 600">
          {m.chips.map((c, i) => (
            <span key={i} {...opens(c.open)} style={`min-width: 0; padding: 8px 12px; border-radius: 999px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; ${i === 0 ? "background: var(--c-ink); color: #ffffff" : "background: color-mix(in srgb, var(--c-ink) 12%, transparent)"}`}>
              {c.text}
            </span>
          ))}
        </div>
        {" "}
        <p class="up mono" style="--d: 1.1s; position: absolute; left: 64px; width: 560px; top: 780px; font-size: 13px; line-height: 1.5; color: var(--c-dark-42-ink)">
          {"A few of them, from across the year."}
        </p>
        {" "}
        <div>
          {PILE.map((s, i) => {
            const t = tickets[i];
            if (!t) return null;
            const [face, tag] = FACE[s.f];
            const max = s.max ? `max-width: ${s.max}px; ` : "";
            return (
              <div key={i} class="drop" {...opens(t.open)} style={`--r: ${s.r}deg; --d: ${s.d}s; position: absolute; left: ${s.l}px; top: ${s.t}px; width: ${s.w}px; padding: 14px 16px; box-sizing: border-box; border-radius: 14px; ${face}; box-shadow: 0 14px 28px color-mix(in srgb, var(--c-ink) 22%, transparent)${s.ring ? ", 0 0 0 3px var(--c-ink)" : ""}`}>
                <p class="mono" style={`${max}font-size: 12px; color: ${tag}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis`}>
                  {t.tag}
                </p>
                <p style={`${max}margin-top: 3px; font-size: 18px; line-height: 1.2; font-weight: 750; display: -webkit-box; -webkit-line-clamp: ${s.lines ?? 2}; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere`}>
                  {t.text}
                </p>
              </div>
            );
          })}
        </div>
        {" "}
        <div aria-hidden="true" class="fadein " style="--d: 1.4s; position: absolute; left: 380px; top: 540px; pointer-events: none; ">
          <div style="transform: scale(1.0); transform-origin: 0 0">
            <svg class="ilx" aria-hidden="true" width="230" height="240" viewBox="0 0 230 240">
              <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <ellipse cx="110" cy="232" rx="80" ry="6" fill="color-mix(in srgb, var(--c-ink) 22%, transparent)" stroke="none" />
                <path d="M56 232 q2 -12 5 -2 q2 -9 4 0 q3 -10 5 2" fill="none" stroke="var(--c-dark)" stroke-width="2" />
                <path d="M132 232 q2 -12 5 -2 q2 -9 4 0 q3 -10 5 2" fill="none" stroke="var(--c-dark)" stroke-width="2" />
                <path d="M150 232 q2 -12 5 -2 q2 -9 4 0 q3 -10 5 2" fill="none" stroke="var(--c-dark)" stroke-width="2" />
                <rect x="94" y="118" width="24" height="114" fill="var(--c-dark)" />
                <rect x="110" y="120" width="8" height="110" fill="var(--c-ink-86)" stroke="none" />
                <path d="M100 132 q3 20 0 40 M104 180 q-2 20 1 44" stroke="var(--c-mid)" stroke-width="1.4" />
                <rect x="88" y="112" width="36" height="9" rx="2" fill="var(--c-dark)" />
                <path d="M52 60.5 C58 60.5 62 60 68 60 H156 q26 0 26 26 v34 H52 Z" fill="var(--c-soft)" />
                <path d="M54 104 h126 v14 h-126 z" fill="var(--c-mid)" fill-opacity=".45" stroke="none" />
                <path d="M64 68 h90 q16 0 20 12" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="4" />
                <circle cx="66" cy="114" r="1.8" fill="var(--c-dark)" stroke="none" />
                <circle cx="96" cy="114" r="1.8" fill="var(--c-dark)" stroke="none" />
                <circle cx="126" cy="114" r="1.8" fill="var(--c-dark)" stroke="none" />
                <circle cx="156" cy="114" r="1.8" fill="var(--c-dark)" stroke="none" />
                {/* The opening has the box's own end: a round top and a flat bottom, seen a little from the side. A few letters lie stacked inside. */}
                <path d="M40 120 V80 C40 54 64 54 64 80 V120 Z" fill="var(--c-dark)" />
                <path d="M43.5 116 V81 C43.5 59 60.5 59 60.5 81 V116 Z" fill="var(--c-night)" stroke="none" />
                <clipPath id="mbox-hole">
                  <path d="M43.5 116 V81 C43.5 59 60.5 59 60.5 81 V116 Z" />
                </clipPath>
                <g clip-path="url(#mbox-hole)" stroke-width="1.2">
                  <rect x="40" y="103" width="24" height="9" rx="1.5" fill="#ffffff" transform="rotate(-4 52 107.5)" />
                  <rect x="40" y="92" width="24" height="9" rx="1.5" fill="#ffffff" transform="rotate(5 52 96.5)" />
                  <rect x="40" y="81" width="24" height="9" rx="1.5" fill="#ffffff" transform="rotate(-3 52 85.5)" />
                </g>
                {/* Letters stuck in the opening: cut where they go in, with the far side of the rim drawn over them. */}
                <clipPath id="mbox-mouth">
                  <rect x="-40" y="0" width="92" height="240" />
                </clipPath>
                <g clip-path="url(#mbox-mouth)">
                  <g transform="rotate(-18 43.0 69.0)">
                    <rect x="26" y="58" width="34" height="22" rx="2.5" fill="#ffffff" />
                    <path d="M26 80 L40.28 69.0 M60 80 L45.72 69.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                    <path d="M27 59 L43.0 70.76 L59 59" fill="#f2f7fb" />
                    <rect x="51" y="61" width="6" height="7" fill="var(--c-accent)" stroke-width="1" />
                    <circle cx="43.0" cy="70.76" r="2.6" fill="var(--c-light)" stroke-width="1" />
                  </g>
                  <g transform="rotate(10 51.0 81.0)">
                    <rect x="34" y="70" width="34" height="22" rx="2.5" fill="#ffffff" />
                    <path d="M34 92 L48.28 81.0 M68 92 L53.72 81.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                    <path d="M35 71 L51.0 82.76 L67 71" fill="#f2f7fb" />
                    <rect x="59" y="73" width="6" height="7" fill="var(--c-light)" stroke-width="1" />
                    <circle cx="51.0" cy="82.76" r="2.6" fill="var(--c-accent)" stroke-width="1" />
                  </g>
                  <g transform="rotate(-6 39.0 95.0)">
                    <rect x="22" y="84" width="34" height="22" rx="2.5" fill="#ffffff" />
                    <path d="M22 106 L36.28 95.0 M56 106 L41.72 95.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                    <path d="M23 85 L39.0 96.76 L55 85" fill="#f2f7fb" />
                    <rect x="47" y="87" width="6" height="7" fill="var(--c-dark)" stroke-width="1" />
                    <circle cx="39.0" cy="96.76" r="2.6" fill="var(--c-light)" stroke-width="1" />
                  </g>
                  <g transform="rotate(16 47.0 109.0)">
                    <rect x="30" y="98" width="34" height="22" rx="2.5" fill="#ffffff" />
                    <path d="M30 120 L44.28 109.0 M64 120 L49.72 109.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                    <path d="M31 99 L47.0 110.76 L63 99" fill="#f2f7fb" />
                    <rect x="55" y="101" width="6" height="7" fill="var(--c-accent)" stroke-width="1" />
                    <circle cx="47.0" cy="110.76" r="2.6" fill="var(--c-dark)" stroke-width="1" />
                  </g>
                </g>
                <path d="M52 60.5 C58 60.5 64 67 64 80 V120 H52" fill="none" />
                {/* One letter already out, flying off. */}
                <g transform="translate(-24 -14)">
                  <g transform="rotate(24 51.0 56.0)">
                    <rect x="36" y="46" width="30" height="20" rx="2.5" fill="#ffffff" />
                    <path d="M36 66 L48.6 56.0 M66 66 L53.4 56.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                    <path d="M37 47 L51.0 57.6 L65 47" fill="#f2f7fb" />
                    <rect x="57" y="49" width="6" height="7" fill="var(--c-light)" stroke-width="1" />
                    <circle cx="51.0" cy="57.6" r="2.6" fill="var(--c-accent)" stroke-width="1" />
                  </g>
                </g>
                {/* The door, swung open and down from the bottom of the opening. */}
                <path d="M50 119 L6 126 Q0 127 1 132 Q2 136 8 135 L51 128 Z" fill="var(--c-soft)" />
                <path d="M10 130 l36 -6" stroke="rgba(255,255,255,.55)" stroke-width="2" />
                <circle cx="50" cy="123" r="3" fill="var(--c-dark)" />
                <g transform="rotate(-30 9.0 156.0)">
                  <rect x="-6" y="146" width="30" height="20" rx="2.5" fill="#ffffff" />
                  <path d="M-6 166 L6.6 156.0 M24 166 L11.399999999999999 156.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                  <path d="M-5 147 L9.0 157.6 L23 147" fill="#f2f7fb" />
                  <rect x="15" y="149" width="6" height="7" fill="var(--c-light)" stroke-width="1" />
                  <circle cx="9.0" cy="157.6" r="2.6" fill="var(--c-accent)" stroke-width="1" />
                </g>
                <path d="M-18 136 q4 6 0 12 M-24 142 q4 6 0 12" fill="none" stroke-width="1.6" stroke-opacity=".6" />
                <g class="i-flag">
                  <path d="M170 104 v-60" stroke-width="3.4" />
                  <path d="M170 44 h40 l-6 12 l6 12 h-40 z" fill="var(--c-dark)" />
                  <path d="M174 50 h26" stroke="rgba(255,255,255,.55)" stroke-width="2" />
                </g>
                <circle cx="170" cy="100" r="6" fill="var(--c-light)" />
                <circle cx="170" cy="100" r="2" fill="var(--c-dark)" stroke="none" />
              </g>
            </svg>
          </div>
        </div>
        {" "}
        {/* Mail flies in from the left, into the box's opening. Moving right, each letter turns with its path and stays the right way up. */}
        <div aria-hidden="true" class="fadein" style="--d: 1.8s; position: absolute; left: 400px; top: 588px; pointer-events: none">
          <div class="i-in" style="--id: 0.00s; offset-path: path('M-170 -20 Q -70 -50 34 40')">
            <svg class="ilx" aria-hidden="true" width="34" height="24" viewBox="0 0 34 24">
              <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="2" y="2" width="30" height="20" rx="2.5" fill="#ffffff" />
                <path d="M2 22 L14.6 12.0 M32 22 L19.4 12.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                <path d="M3 3 L17.0 13.6 L31 3" fill="#f2f7fb" />
                <rect x="23" y="5" width="6" height="7" fill="var(--c-accent)" stroke-width="1" />
                <circle cx="17.0" cy="13.6" r="2.6" fill="var(--c-light)" stroke-width="1" />
              </g>
            </svg>
          </div>
          <div class="i-in" style="--id: -0.93s; offset-path: path('M-200 -6 Q -90 -56 34 40')">
            <svg class="ilx" aria-hidden="true" width="34" height="24" viewBox="0 0 34 24">
              <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="2" y="2" width="30" height="20" rx="2.5" fill="#ffffff" />
                <path d="M2 22 L14.6 12.0 M32 22 L19.4 12.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                <path d="M3 3 L17.0 13.6 L31 3" fill="#f2f7fb" />
                <rect x="23" y="5" width="6" height="7" fill="var(--c-light)" stroke-width="1" />
                <circle cx="17.0" cy="13.6" r="2.6" fill="var(--c-accent)" stroke-width="1" />
              </g>
            </svg>
          </div>
          <div class="i-in" style="--id: -1.86s; offset-path: path('M-230 -26 Q -100 -50 34 40')">
            <svg class="ilx" aria-hidden="true" width="34" height="24" viewBox="0 0 34 24">
              <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="2" y="2" width="30" height="20" rx="2.5" fill="#ffffff" />
                <path d="M2 22 L14.6 12.0 M32 22 L19.4 12.0" fill="none" stroke-width="1.2" stroke-opacity=".45" />
                <path d="M3 3 L17.0 13.6 L31 3" fill="#f2f7fb" />
                <rect x="23" y="5" width="6" height="7" fill="var(--c-dark)" stroke-width="1" />
                <circle cx="17.0" cy="13.6" r="2.6" fill="var(--c-light)" stroke-width="1" />
              </g>
            </svg>
          </div>
        </div>
      </section>
      {" "}
      <div class={`tx tx-s ${v.c1}`} aria-hidden="true">
        <i style="--d: 0.00s; background: var(--c-dark)" />
        <i style="--d: 0.05s; background: var(--c-mid)" />
        <i style="--d: 0.10s; background: var(--c-light)" />
        <i style="--d: 0.15s; background: var(--c-soft)" />
        <i style="--d: 0.20s; background: var(--c-accent)" />
      </div>
      {" "}
    </>
  );
}
