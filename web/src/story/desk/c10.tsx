import markWhite from "../../assets/brand/mark-white.svg";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 10, ported from the design canvas.
export default function Card10({ v, m }: CardProps) {
  // The dots fill the space above the legend: the biggest dot size whose grid still fits,
  // in a box about 328 wide and 320 tall. A single short row sits in the middle.
  const n = Math.max(1, m.commitments.dots.length);
  const grids = [48, 40, 34, 28, 24, 20, 18, 16, 14, 12].map((size) => {
    const most = Math.floor((328 + size / 2) / (size * 1.5));
    const cols = Math.min(n, most);
    const rows = Math.ceil(n / cols);
    return { size, cols, full: cols === most, height: rows * size + (rows - 1) * (size / 2) };
  });
  const grid = grids.find((g) => g.height <= 320) ?? grids[grids.length - 1];
  return (
    <>
      {" "}
      <section class={`slide in-zoom ${v.c10}`} aria-label={`${m.commitments.title} ${m.commitments.sub}`} style="background: var(--c-ink); color: #ffffff">
        <div aria-hidden="true" style="position: absolute; left: 0; right: 0; top: 70px; overflow: hidden">
          <div class="mq k" style="--sp: 40s; font-size: 64px; line-height: 1.1; color: transparent; -webkit-text-stroke: 1px var(--c-ink-78)">
            <span style="padding-right: 30px; white-space: nowrap">
              {m.commitments.marqueeA}
            </span>
            <span style="padding-right: 30px; white-space: nowrap">
              {m.commitments.marqueeA}
            </span>
          </div>
        </div>
        {" "}
        {" "}
        <div style="position: absolute; left: 64px; right: 64px; top: 40px; display: flex; justify-content: space-between">
        </div>
        {" "}
        <p class="up lab" style="--d: .8s; position: absolute; left: 64px; top: 220px; color: var(--c-ink-30)">
          {"What happened to them"}
        </p>
        {" "}
        <p class="k" style="position: absolute; left: 60px; width: 800px; top: 250px; font-size: 79px; line-height: .88">
          <span class="rm">
            <span style="--d: .9s">
              {m.commitments.title}
            </span>
          </span>
          <span class="rm">
            <span style="--d: 1s; color: var(--c-light)">
              {m.commitments.sub}
            </span>
          </span>
        </p>
        {" "}
        <p class="up" style="--d: 1.2s; position: absolute; left: 64px; width: 560px; top: 500px; font-size: 26px; line-height: 1.3; color: var(--c-ink-18)">
          {m.commitments.about}
        </p>
        {" "}
        <p class="up" {...opens(m.commitments.checkOpen)} style="--d: 1.35s; position: absolute; left: 64px; width: 560px; top: 600px; font-size: 20px; line-height: 1.35; font-weight: 700; color: var(--c-light)">
          {m.commitments.check}
        </p>
        {" "}
        <div class="flip" style="--d: .55s; position: absolute; left: 940px; top: 150px; width: 380px; height: 640px">
          <div class="face" style="transform: rotateY(180deg)">
            <div class="stripes" style="position: absolute; left: 0; top: 0; right: 0; bottom: 0" />
            <div class="cardback" style="position: absolute; left: 8px; top: 8px; right: 8px; bottom: 8px; border-radius: 18px" />
          </div>
          {" "}
          <div class="face" style="box-shadow: 0 30px 60px rgba(0,0,0,.5)">
            <div class="stripes" style="position: absolute; left: 0; top: 0; right: 0; bottom: 0" />
            {" "}
            {/* A column: the dots take the spare height, and the legend sits at the bottom, above the footer. */}
            <div style="position: absolute; left: 8px; top: 8px; right: 8px; bottom: 8px; border-radius: 18px; background: var(--c-night); padding: 18px 18px 56px; box-sizing: border-box; overflow: hidden; display: flex; flex-direction: column">
              <div style="display: flex; justify-content: space-between">
                <span class="lab" style="color: var(--c-light)">
                  {"Promises made"}
                </span>
                <span class="mono" style="font-size: 11px; color: var(--c-ink-30)">
                  {`${m.name} · ${m.year}`}
                </span>
              </div>
              {" "}
              {/* One dot per promise, coloured by what happened to it. Fewer dots are drawn bigger, so the grid fills the card. */}
              <div style="flex: 1; min-height: 0; margin-top: 18px; display: flex; align-items: center">
              <div aria-hidden="true" style={`width: 100%; display: grid; grid-template-columns: repeat(${grid.cols}, ${grid.size}px); justify-content: ${grid.full ? "space-between" : "center"}; gap: ${grid.size / 2}px`}>
                {m.commitments.dots.map((k, i) => (
                  <i key={i} class="pop" style={`--d: ${(1.3 + i * 0.006).toFixed(3)}s; width: ${grid.size}px; height: ${grid.size}px; border-radius: 50%; background: ${m.commitments.split.find((p) => p.kind === k)?.colour}`} />
                ))}
              </div>
              </div>
              {" "}
              <p class="lab" style="margin-top: 14px; color: var(--c-ink-30)">
                {m.commitments.dotNote}
              </p>
              {" "}
              {/* The same split as one bar, then what each colour means. */}
              <div class="up" style="--d: 2.3s; margin-top: 22px; display: flex; gap: 3px; height: 12px">
                {m.commitments.split.filter((p) => p.value !== "0").map((p) => (
                  <span key={p.kind} style={`width: ${p.width}; min-width: 4px; border-radius: 3px; background: ${p.colour}`} />
                ))}
              </div>
              {" "}
              <div style="margin-top: 16px; display: flex; flex-direction: column; gap: 10px">
                {m.commitments.split.map((p, i) => (
                  <div key={p.kind} class="up" {...opens(p.open)} style={`--d: ${2.4 + i * 0.08}s; display: grid; grid-template-columns: 12px minmax(0, 1fr) auto; align-items: center; gap: 10px`}>
                    <i style={`width: 12px; height: 12px; border-radius: 50%; background: ${p.colour}`} />
                    <span style="font-size: 15px; color: var(--c-ink-18)">
                      {p.label}
                    </span>
                    <span class="mono" style="font-size: 15px; font-weight: 700">
                      {p.value}
                    </span>
                  </div>
                ))}
              </div>
              {" "}
              <div style="position: absolute; left: 18px; right: 18px; bottom: 16px; display: flex; align-items: center; justify-content: space-between">
                <span class="lab" style="color: var(--c-light)">
                  {m.commitments.from}
                </span>
                <img src={markWhite} alt="" style="width: 16px; height: 18px" />
              </div>
            </div>
            {" "}
            <div aria-hidden="true" style="position: absolute; left: 0; top: 0; right: 0; bottom: 0; overflow: hidden; border-radius: 24px; pointer-events: none">
              <div class="holo" style="position: absolute; top: -20%; bottom: -20%; left: 0; width: 50%; background: linear-gradient(100deg, rgba(255,255,255,0), rgba(255,255,255,.28), rgba(255,255,255,.28), rgba(255,255,255,0))" />
            </div>
          </div>
        </div>
      </section>
      {" "}
    </>
  );
}
