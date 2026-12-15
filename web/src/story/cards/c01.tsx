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

// The pile, filled from the bottom up. Each row sits 62px above the one below,
// and the lowest row stays clear of the player controls. Tickets that hang off
// the right edge get a max-width, so the text stays on the card. `cap` is how
// many characters fit on one line.
const PILE: Slot[] = [
  { l: -8, t: 714, w: 214, r: 3, d: 0.8, f: "ink", lines: 1, cap: 19 },
  { l: 196, t: 718, w: 210, r: -5, d: 0.85, f: "white", max: 172, lines: 1, cap: 19 },
  { l: 18, t: 652, w: 196, r: -4, d: 0.95, f: "paper", cap: 19 },
  { l: 206, t: 656, w: 184, r: 6, d: 1, f: "night", cap: 17 },
  { l: -6, t: 590, w: 200, r: 7, d: 1.1, f: "white", cap: 17 },
  { l: 184, t: 592, w: 206, r: -3, d: 1.15, f: "ink", cap: 20 },
  { l: 30, t: 528, w: 214, r: -8, d: 1.25, f: "night", cap: 21 },
  { l: 226, t: 536, w: 172, r: 9, d: 1.3, f: "paper", max: 142, cap: 15 },
  { l: 6, t: 466, w: 196, r: 5, d: 1.4, f: "white", cap: 19 },
  { l: 196, t: 470, w: 186, r: -6, d: 1.45, f: "ink", cap: 18 },
  { l: 52, t: 404, w: 236, r: -2, d: 1.55, f: "white", max: 190, ring: true, cap: 21 },
  { l: 262, t: 398, w: 150, r: 12, d: 1.6, f: "paper", max: 106, cap: 11 },
  { l: 128, t: 342, w: 214, r: -6, d: 1.7, f: "night", cap: 21 },
];

// Card 01, ported from the design canvas.
export default function Card01({ v, m }: CardProps) {
  const tickets = fitTickets(m.ticketPool, PILE.map((s) => s.cap ?? 19));
  return (
    <>
      {" "}
      <section class={`slide bright in-show ${v.c1}`} aria-label={`You made ${m.total} decisions`} style="--t: .58s; background: var(--c-accent); color: var(--c-ink)">
        {" "}
        <p class="up lead" style="--d: .66s; position: absolute; left: 20px; top: 56px; font-size: 30px; font-weight: 800; letter-spacing: -.035em">
          {"You made"}
        </p>
        {" "}
        <div class="k" style="position: absolute; left: 14px; top: 96px; font-size: 107px">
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
        <p class="up lead" style="--d: .9s; position: absolute; left: 20px; top: 222px; font-size: 30px; font-weight: 800; letter-spacing: -.035em">
          {`decisions in ${m.year}.`}
        </p>
        {" "}
        <div class="up mono" style="--d: 1s; position: absolute; left: 20px; right: 20px; top: 272px; max-height: 60px; overflow: hidden; display: flex; flex-wrap: wrap; gap: 6px; font-size: 11.5px; font-weight: 600">
          {m.chips.map((c, i) => (
            <span key={i} {...opens(c.open)} style={`max-width: 100%; box-sizing: border-box; padding: 6px 9px; border-radius: 999px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; ${i === 0 ? "background: var(--c-ink); color: #ffffff" : "background: color-mix(in srgb, var(--c-ink) 12%, transparent)"}`}>
              {c.text}
            </span>
          ))}
        </div>
        {" "}
        <div>
          {PILE.map((s, i) => {
            const t = tickets[i];
            if (!t) return null;
            const [face, tag] = FACE[s.f];
            const max = s.max ? `max-width: ${s.max}px; ` : "";
            // Tickets that hang off the left edge pad their text in, so it starts clear of the screen edge.
            const pad = s.l < 0 ? `padding-left: ${12 - s.l + 6}px; ` : "";
            return (
              <div key={i} class="drop" {...opens(t.open)} style={`--r: ${s.r}deg; --d: ${s.d}s; position: absolute; left: ${s.l}px; top: ${s.t}px; width: ${s.w}px; padding: 10px 12px; ${pad}box-sizing: border-box; border-radius: 14px; ${face}; box-shadow: 0 14px 28px color-mix(in srgb, var(--c-ink) 22%, transparent)${s.ring ? ", 0 0 0 3px var(--c-ink)" : ""}`}>
                <p class="mono" style={`${max}font-size: 11px; color: ${tag}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis`}>
                  {t.tag}
                </p>
                <p style={`${max}margin-top: 3px; font-size: 15px; line-height: 1.2; font-weight: 750; display: -webkit-box; -webkit-line-clamp: ${s.lines ?? 2}; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere`}>
                  {t.text}
                </p>
              </div>
            );
          })}
        </div>
      </section>
      {" "}
      <div class={`tx tx-s ${v.c1}`} aria-hidden="true">
        <i style="--d: 0s; background: var(--c-dark)" />
        <i style="--d: .05s; background: var(--c-mid)" />
        <i style="--d: .1s; background: var(--c-light)" />
        <i style="--d: .15s; background: var(--c-soft)" />
        <i style="--d: .2s; background: var(--c-accent)" />
      </div>
      {" "}
    </>
  );
}
