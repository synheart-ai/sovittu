import { opens } from "../open";
import { Fit } from "../Fit";
import type { CardProps } from "../types";

// Card 11, ported from the design canvas.
export default function Card11({ v, m }: CardProps) {
  // Fewer than three calls: the rows grow to fill the same space.
  const rowH = Math.round((470 - (Math.max(1, m.settle.length) - 1) * 10) / Math.max(1, m.settle.length));
  return (
    <>
      {" "}
      <section class={`slide pale in-show ${v.c11}`} aria-label={`${m.settleTitle} settle first`} style="--t: .58s; background: var(--c-paper); color: var(--c-ink)">
        {" "}
        <h2 class="k" style="position: absolute; left: 18px; right: 18px; top: 56px; font-size: 38px; line-height: .92">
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
        <p class="up mono" style="--d: .85s; position: absolute; left: 20px; right: 20px; top: 146px; font-size: 12px; line-height: 1.45; color: var(--c-dark-96)">
          {m.settleNote}
        </p>
        {" "}
        <div class="fromL" {...opens(m.settle[0]?.open)} style={`--d: .9s; position: absolute; left: 0; right: 0; top: ${196 + 0 * (rowH + 10)}px; height: ${rowH}px; background: var(--c-dark); color: #ffffff; display: grid; grid-template-columns: 86px minmax(0, 1fr); align-items: center; padding: 0 20px; box-sizing: border-box`}>
          <span class="k" style="font-size: 103px; color: var(--c-soft)">
            {"1"}
          </span>
          <span>
            <Fit text={m.settle[0]?.text ?? ""} short={m.settle[0]?.short} style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; font-size: 25px; line-height: 1.02; font-weight: 850; letter-spacing: -.035em; margin: 0" />
            <span class="lab" style="display: block; margin-top: 10px; color: var(--c-ink-10)">
              {m.settle[0]?.why ?? ""}
            </span>
          </span>
        </div>
        {" "}
        {m.settle[1] && (
        <div class="fromR" {...opens(m.settle[1]?.open)} style={`--d: 1.02s; position: absolute; left: 0; right: 0; top: ${196 + 1 * (rowH + 10)}px; height: ${rowH}px; background: var(--c-mid); color: #ffffff; display: grid; grid-template-columns: 86px minmax(0, 1fr); align-items: center; padding: 0 20px; box-sizing: border-box`}>
          <span class="k" style="font-size: 103px; color: var(--c-light)">
            {"2"}
          </span>
          <span>
            <Fit text={m.settle[1]?.text ?? ""} short={m.settle[1]?.short} style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; font-size: 25px; line-height: 1.02; font-weight: 850; letter-spacing: -.035em; margin: 0" />
            <span class="lab" style="display: block; margin-top: 10px; color: var(--c-paper)">
              {m.settle[1]?.why ?? ""}
            </span>
          </span>
        </div>
        )}
        {" "}
        {m.settle[2] && (
        <div class="fromL" {...opens(m.settle[2]?.open)} style={`--d: 1.14s; position: absolute; left: 0; right: 0; top: ${196 + 2 * (rowH + 10)}px; height: ${rowH}px; background: var(--c-accent); color: var(--c-ink); display: grid; grid-template-columns: 86px minmax(0, 1fr); align-items: center; padding: 0 20px; box-sizing: border-box`}>
          <span class="k" style="font-size: 103px; color: var(--c-night)">
            {"3"}
          </span>
          <span>
            <Fit text={m.settle[2]?.text ?? ""} short={m.settle[2]?.short} style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; font-size: 25px; line-height: 1.02; font-weight: 850; letter-spacing: -.035em; margin: 0" />
            <span class="lab" style="display: block; margin-top: 10px; color: var(--c-dark-42-ink)">
              {m.settle[2]?.why ?? ""}
            </span>
          </span>
        </div>
        )}
        {" "}
        {/* The mask gets room on the right: the 7 reaches past its letter box, and was cut off. */}
        <p class="k year-fit" aria-hidden="true" style="position: absolute; left: 6px; top: 690px; font-size: 144px; color: transparent; -webkit-text-stroke: 2px var(--c-mid)">
          <span class="rm" style="padding: .06em .12em .14em 0; margin: -.06em -.12em -.14em 0">
            <span style="--d: 1.35s">
              {String(Number(m.year) + 1)}
            </span>
          </span>
        </p>
      </section>
      {" "}
      <div class={`tx tx-s ${v.c11}`} aria-hidden="true">
        <i style="--d: 0s; background: var(--c-soft)" />
        <i style="--d: .05s; background: var(--c-accent)" />
        <i style="--d: .1s; background: var(--c-dark)" />
        <i style="--d: .15s; background: var(--c-mid)" />
        <i style="--d: .2s; background: var(--c-paper)" />
      </div>
      {" "}
    </>
  );
}
