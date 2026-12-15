import { bandType, headType } from "../model";
import { useFitWidth } from "../Fit";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 06, ported from the design canvas.
export default function Card06({ v, m }: CardProps) {
  const tracks = m.repeat?.tracks ?? [];
  // The headline wraps to two lines before it shrinks; it must end above the record (top 152).
  const head = headType(m.repeat?.subject ?? "", " was", 354, 44, 84, 24);
  const [headRef, headSize] = useFitWidth(head.size, 24, head.lines.join("\n"));
  // A long scope name takes two lines on the cover rather than shrinking to nothing.
  const cover = bandType(m.repeat?.word ?? "", 198, 45, 46, 16);
  // With few tracks there is room for each title to wrap onto a second line.
  const lines = tracks.length <= 4 ? 2 : 1;
  const row = lines === 2 ? 56 : 38;
  return (
    <>
      {" "}
      <section class={`slide in-iris ${v.c6}`} aria-label={`${m.repeat?.subject ?? ""} was on repeat`} style="background: var(--c-mid); color: #ffffff">
        {" "}
        <h2 ref={headRef} class="k" style={`position: absolute; left: 18px; right: 18px; top: 56px; font-size: ${headSize}px; line-height: .92`}>
          {head.lines.map((l, k) => (
            <span class="rm" key={k}>
              <span class="fit-line" style={`--d: ${(0.65 + k * 0.1).toFixed(2)}s; white-space: nowrap; overflow: hidden; text-overflow: ellipsis`}>
                {l}
              </span>
            </span>
          ))}
          <span class="rm">
            <span style={`--d: ${(0.65 + head.lines.length * 0.1).toFixed(2)}s`}>
              {"on repeat."}
            </span>
          </span>
        </h2>
        {" "}
        <div class="slideout" style="--d: 1s; position: absolute; left: 150px; top: 160px; width: 214px; height: 214px; z-index: 1">
          <div class="spin" style="--sp: 3.2s; width: 214px; height: 214px; border-radius: 50%; background: radial-gradient(circle, var(--c-ink) 0 3%, var(--c-light) 3.5% 28%, var(--c-ink) 28.5% 30%, transparent 30.5%), repeating-radial-gradient(circle, var(--c-ink-98) 0 2px, var(--c-ink-90) 2px 3.5px); box-shadow: 0 18px 40px color-mix(in srgb, var(--c-ink) 45%, transparent); display: flex; align-items: center; justify-content: center">
            <i class="mark" style="position: relative; width: 36px; height: 40px; color: var(--c-night)" />
          </div>
          {" "}
          <div aria-hidden="true" style="position: absolute; left: 0; top: 0; width: 214px; height: 214px; border-radius: 50%; background: conic-gradient(from 20deg, rgba(255,255,255,0) 0 12%, rgba(255,255,255,.16) 16%, rgba(255,255,255,0) 22% 62%, rgba(255,255,255,.12) 66%, rgba(255,255,255,0) 72%)" />
        </div>
        {" "}
        <div class="up" style="--d: .7s; position: absolute; left: 20px; top: 152px; width: 226px; height: 226px; z-index: 2; transform: rotate(-2deg); background: var(--c-paper); color: var(--c-ink); border-radius: 8px; overflow: hidden; box-shadow: 0 18px 40px color-mix(in srgb, var(--c-ink) 35%, transparent)">
          <p class="lab" style="position: absolute; left: 16px; top: 16px; color: var(--c-dark-92)">
            {`Single · ${m.year}`}
          </p>
          {" "}
          <p class="k" style={`position: absolute; left: 14px; right: 14px; top: 44px; font-size: ${cover.size}px; line-height: 1`}>
            {cover.lines.map((l, k) => (
              <span key={k} style="display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                {l}
              </span>
            ))}
          </p>
          {" "}
          <p class="k" style="position: absolute; left: 14px; top: 96px; font-size: 45px; color: var(--c-mid)">
            {m.repeat?.plays ?? ""}
          </p>
          {" "}
          <p class="mono" style="position: absolute; left: 16px; top: 154px; font-size: 11px; color: var(--c-dark-96)">
            {`${m.name} · On repeat`}
          </p>
          {" "}
          <div class="stripes" style="position: absolute; left: 0; right: 0; bottom: 0; height: 30px" />
        </div>
        {" "}
        <div style="position: absolute; left: 20px; right: 20px; top: 402px">
          <div class="up" style="--d: 1.2s; display: flex; justify-content: space-between; gap: 16px; padding: 0 12px">
            <span class="lab" style="min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--c-paper)">
              {`Side A · ${m.repeat?.side ?? ""}`}
            </span>
            <span class="lab" style="flex: none; white-space: nowrap; color: var(--c-paper)">
              {m.repeat?.count ?? ""}
            </span>
          </div>
          {" "}
          <div style={`position: relative; margin-top: 10px; --row: ${row}px`}>
            {/* The first track is the one "playing": its bar stays put, only the sound bars move. */}
            {tracks.length > 0 && (
              <div aria-hidden="true" style="position: absolute; left: 0; right: 0; top: 0; height: var(--row); border-radius: 10px; background: rgba(255,255,255,.16)">
                <span class="eq" style="position: absolute; right: 50px; top: calc(var(--row) / 2 - 7px); color: var(--c-light)">
                  <i />
                  <i style="animation-delay: -.3s" />
                  <i style="animation-delay: -.5s" />
                </span>
              </div>
            )}
            <ol class="up" style="--d: 1.3s; position: relative">
              {tracks.map((t) => (
                <li key={t.no} {...opens(t.open)} style="height: var(--row); display: grid; grid-template-columns: 30px minmax(0, 1fr) 14px 30px; column-gap: 8px; align-items: center; padding: 0 12px">
                  <span class="mono" style="font-size: 12px; color: var(--c-dark-12)">
                    {t.no}
                  </span>
                  <span style={`font-size: 15px; font-weight: 700; line-height: 1.2; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: ${lines}`}>
                    {t.text}
                  </span>
                  <span class="mono" style="grid-column: 4; justify-self: end; font-size: 12px; color: var(--c-dark-12)">
                    {t.mon}
                  </span>
                </li>
              ))}
            </ol>
          </div>
        </div>
        {" "}
        <p class="up" style="--d: 1.6s; position: absolute; left: 20px; right: 20px; top: 748px; font-size: 14px; line-height: 1.45; color: var(--c-dark-6)">
          {m.repeat?.note ?? ""}
        </p>
      </section>
      {" "}
      <div class={`tx tx-i ${v.c6}`} aria-hidden="true">
        <i style="--d: 0s; background: var(--c-soft)" />
        <i style="--d: .08s; background: var(--c-light)" />
        <i style="--d: .16s; background: var(--c-paper)" />
      </div>
      {" "}
    </>
  );
}
