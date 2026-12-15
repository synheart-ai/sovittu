import { opens } from "../open";
import { Fit } from "../Fit";
import type { CardProps } from "../types";

// Card 11, ported from the design canvas.
export default function Card11({ v, m }: CardProps) {
  // Fewer than three calls: the rows grow to fill the same space.
  const rowH = Math.round((580 - (Math.max(1, m.settle.length) - 1) * 20) / Math.max(1, m.settle.length));
  return (
    <>
      {" "}
      <section class={`slide pale in-show ${v.c11}`} aria-label={`${m.settleTitle} settle first`} style="--t: .58s; background: var(--c-paper); color: var(--c-ink)">
        {" "}
        <h2 class="k" style="position: absolute; left: 60px; width: 660px; top: 100px; margin: 0; font-size: 65px; line-height: .92">
          <span class="rm">
            <span style="--d: .66s">
              {m.settleTitle}
            </span>
          </span>
          <span class="rm">
            <span style="--d: .76s">
              {"settle first."}
            </span>
          </span>
        </h2>
        {" "}
        <p class="up mono" style="--d: .85s; position: absolute; left: 64px; width: 520px; top: 300px; font-size: 15px; line-height: 1.5; color: var(--c-dark-96)">
          {m.settleNote}
        </p>
        {" "}
        {/* The mask gets room on the right: the 7 reaches past its letter box, and was cut off. */}
        <p class="k year-fit" aria-hidden="true" style="position: absolute; left: 44px; top: 600px; font-size: 241px; color: transparent; -webkit-text-stroke: 2px var(--c-mid)">
          <span class="rm" style="padding: .06em .12em .14em 0; margin: -.06em -.12em -.14em 0">
            <span style="--d: 1.35s">
              {String(Number(m.year) + 1)}
            </span>
          </span>
        </p>
        {" "}
        <div class="fromR" {...opens(m.settle[0]?.open)} style={`--d: 0.9s; position: absolute; left: 740px; right: 0; top: ${150 + 0 * (rowH + 20)}px; height: ${rowH}px; background: var(--c-dark); color: #ffffff; display: grid; grid-template-columns: 130px minmax(0, 1fr); align-items: center; padding: 0 64px 0 36px; box-sizing: border-box`}>
          <span class="k" style="font-size: 146px; color: var(--c-soft)">
            {"1"}
          </span>
          <span>
            <Fit text={m.settle[0]?.text ?? ""} short={m.settle[0]?.short} style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; font-size: 40px; line-height: 1.02; font-weight: 850; letter-spacing: -.035em; margin: 0" />
            <span class="lab" style="display: block; margin-top: 14px; color: var(--c-ink-10)">
              {m.settle[0]?.why ?? ""}
            </span>
          </span>
        </div>
        {" "}
        {m.settle[1] && (
        <div class="fromR" {...opens(m.settle[1]?.open)} style={`--d: 1.02s; position: absolute; left: 740px; right: 0; top: ${150 + 1 * (rowH + 20)}px; height: ${rowH}px; background: var(--c-mid); color: #ffffff; display: grid; grid-template-columns: 130px minmax(0, 1fr); align-items: center; padding: 0 64px 0 36px; box-sizing: border-box`}>
          <span class="k" style="font-size: 146px; color: var(--c-light)">
            {"2"}
          </span>
          <span>
            <Fit text={m.settle[1]?.text ?? ""} short={m.settle[1]?.short} style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; font-size: 40px; line-height: 1.02; font-weight: 850; letter-spacing: -.035em; margin: 0" />
            <span class="lab" style="display: block; margin-top: 14px; color: var(--c-paper)">
              {m.settle[1]?.why ?? ""}
            </span>
          </span>
        </div>
        )}
        {" "}
        {m.settle[2] && (
        <div class="fromR" {...opens(m.settle[2]?.open)} style={`--d: 1.14s; position: absolute; left: 740px; right: 0; top: ${150 + 2 * (rowH + 20)}px; height: ${rowH}px; background: var(--c-accent); color: var(--c-ink); display: grid; grid-template-columns: 130px minmax(0, 1fr); align-items: center; padding: 0 64px 0 36px; box-sizing: border-box`}>
          <span class="k" style="font-size: 146px; color: var(--c-night)">
            {"3"}
          </span>
          <span>
            <Fit text={m.settle[2]?.text ?? ""} short={m.settle[2]?.short} style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; font-size: 40px; line-height: 1.02; font-weight: 850; letter-spacing: -.035em; margin: 0" />
            <span class="lab" style="display: block; margin-top: 14px; color: var(--c-dark-42-ink)">
              {m.settle[2]?.why ?? ""}
            </span>
          </span>
        </div>
        )}
        {" "}
        <div aria-hidden="true" class="fadein" style="--d: 1.2s; position: absolute; left: 64px; top: 360px; width: 600px; height: 236px; pointer-events: none">
          <svg class="ilx" aria-hidden="true" width="600" height="236" viewBox="0 0 600 236">
            <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <ellipse cx="300.0" cy="234" rx="288.0" ry="5" fill="color-mix(in srgb, var(--c-mid) 18%, transparent)" stroke="none" />
              <g class="spin" style="--sp: 30s; transform-box: view-box; transform-origin: 491.99999999999994px 47.2px">
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(0 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(30 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(60 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(90 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(120 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(150 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(180 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(210 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(240 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(270 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(300 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
                <path d="M491.99999999999994 13.200000000000003 v-10" transform="rotate(330 491.99999999999994 47.2)" style="transform-box: view-box" stroke-width="2.6" stroke="var(--c-warn)" />
              </g>
              <circle cx="491.99999999999994" cy="47.2" r="24" fill="var(--c-warn-74)" />
              <path d="M479.99999999999994 37.2 q8 -8 18 -6" fill="none" stroke="#ffffff" stroke-width="3" stroke-opacity=".7" />
              <path d="M0 232 L60.0 129.8 L120.0 155.76000000000002 L180.0 99.11999999999999 L264.0 141.6 L420.0 75.52 L516.0 136.88 L558.0 118.0 L600 232 Z" fill="var(--c-soft)" stroke-opacity=".5" />
              <path d="M108.0 232 L300.0 23.6 L480.0 232 Z" fill="var(--c-accent)" />
              <path d="M300.0 23.6 L480.0 232 L336.00000000000006 232 L318.0 146.32 L330.0 94.4 Z" fill="var(--c-mid)" stroke="none" />
              <path d="M108.0 232 L300.0 23.6 L480.0 232" fill="none" />
              <path d="M300.0 23.6 L262.0 75.6 q8 8 14 -2 q8 14 16 2 q8 12 16 -4 q8 10 14 0 q6 6 12 -2 Z" fill="#ffffff" />
              <path d="M300.0 23.6 L324.0 63.6 q-6 6 -10 0 q-4 8 -8 2 Z" fill="var(--c-paper)" stroke="none" />
              <path d="M12.0 232 L156.0 84.96 L264.0 232 Z" fill="var(--c-mid)" />
              <path d="M156.0 84.96 L264.0 232 L192.0 232 L180.0 165.2 Z" fill="var(--c-dark)" stroke="none" />
              <path d="M12.0 232 L156.0 84.96 L264.0 232" fill="none" />
              <path d="M156.0 84.96 L134.0 114.96 q6 6 10 -2 q6 10 12 0 q6 6 10 -4 Z" fill="#ffffff" />
              <path d="M240.0 230 C280.0 210 284.0 192 254.0 176 S270.0 138 310.0 113.28 S284.0 93.6 298.0 75.6" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-dasharray="2 7" />
              <path d="M300.0 23.6 v-30" stroke-width="2.6" />
              <g class="d-flag" style="transform-box: view-box; transform-origin: 300.0px -6.399999999999999px">
                <path d="M300.0 -6.399999999999999 l46 9 l-46 11 z" fill="var(--c-dark)" />
                <text x="303.5" y="6.8" font-family="var(--font-archivo), sans-serif" font-size="10" font-weight="900" fill="#ffffff" stroke="none">
                  {String(Number(m.year) + 1)}
                </text>
              </g>
              <path d="M48.0 198 L34.0 220.1 h8.4 L31.2 232 h33.6 L56.4 220.1 h8.4 Z" fill="var(--c-accent)" />
              <path d="M48.0 232 v4" stroke-width="2" />
              <path d="M72.0 204.8 L60.8 222.48 h6.720000000000001 L58.56 232 h26.880000000000003 L78.72 222.48 h6.720000000000001 Z" fill="var(--c-light)" />
              <path d="M72.0 232 v4" stroke-width="2" />
              <path d="M504.0 194.6 L488.6 218.91 h9.24 L485.52 232 h36.96 L513.24 218.91 h9.24 Z" fill="var(--c-light)" />
              <path d="M504.0 232 v4" stroke-width="2" />
              <path d="M540.0 203.1 L528.1 221.885 h7.14 L525.72 232 h28.56 L547.14 221.885 h7.14 Z" fill="var(--c-accent)" />
              <path d="M540.0 232 v4" stroke-width="2" />
              <path d="M564.0 208.2 L554.2 223.67000000000002 h5.879999999999999 L552.24 232 h23.519999999999996 L569.88 223.67000000000002 h5.879999999999999 Z" fill="var(--c-light)" />
              <path d="M564.0 232 v4" stroke-width="2" />
              <g class="d-cloud" style="--cd: 26s; --cx: 70px">
                <path d="M72.0 42.48 q-14 0 -12 -10 q2 -10 14 -6 q6 -12 20 -6 q10 -8 18 2 q12 0 10 10 q-2 10 -14 10 z" fill="#ffffff" />
              </g>
              <g class="d-cloud" style="--cd: 34s; --cx: -60px">
                <path d="M372.0 18.88 q-14 0 -12 -10 q2 -10 14 -6 q6 -12 20 -6 q10 -8 18 2 q12 0 10 10 q-2 10 -14 10 z" fill="#ffffff" />
              </g>
              <g class="i-bob" style="animation-duration: .5s; animation-delay: 0s">
                <path d="M210.0 33.040000000000006 q3 -4 6 0 q3 -4 6 0" fill="none" stroke-width="1.8" />
              </g>
              <g class="i-bob" style="animation-duration: .5s; animation-delay: -0.3s">
                <path d="M234.0 47.2 q3 -4 6 0 q3 -4 6 0" fill="none" stroke-width="1.8" />
              </g>
              <g class="i-bob" style="animation-duration: .5s; animation-delay: -0.6s">
                <path d="M192.0 51.92 q3 -4 6 0 q3 -4 6 0" fill="none" stroke-width="1.8" />
              </g>
              <path d="M0 232 H600" stroke-width="2.4" />
            </g>
          </svg>
        </div>
      </section>
      {" "}
      <div class={`tx tx-s ${v.c11}`} aria-hidden="true">
        <i style="--d: 0.00s; background: var(--c-soft)" />
        <i style="--d: 0.05s; background: var(--c-accent)" />
        <i style="--d: 0.10s; background: var(--c-dark)" />
        <i style="--d: 0.15s; background: var(--c-mid)" />
        <i style="--d: 0.20s; background: var(--c-paper)" />
      </div>
      {" "}
    </>
  );
}
