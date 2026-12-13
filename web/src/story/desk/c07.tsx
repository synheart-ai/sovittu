import { Fit } from "../Fit";
import { clashSize } from "../model";
import { opens } from "../open";
import { TugRope } from "../TugRope";
import type { CardProps } from "../types";

// Card 07, ported from the design canvas.
export default function Card07({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-show ${v.c7}`} aria-label="Your biggest possible clash" style="--t: 0s; background: transparent; color: var(--c-ink)">
        <div class="shake" style="--d: .62s; position: absolute; left: 0; top: 0; width: 1440px; height: 900px">
          <div class="fromL grad" style="--d: .05s; position: absolute; left: 0; top: 0; width: 1440px; height: 900px; background: var(--c-accent); clip-path: polygon(0 0, 100% 0, 100% 34%, 0 66%)">
            {" "}
            <p class="lab" style="position: absolute; left: 64px; width: 640px; top: 120px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--c-dark-42-ink)">
              {m.clash?.a.meta ?? ""}
            </p>
            {" "}
            <Fit class="k clamp" text={m.clash?.a.text ?? ""} short={m.clash?.a.short} {...opens(m.clash?.a.open)} style={`display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 4; overflow: hidden; overflow-wrap: anywhere; position: absolute; left: 60px; width: 640px; top: 150px; font-size: ${clashSize(m.clash?.a.text ?? "", 1500, 40, 64)}px; line-height: .92`} />
            {" "}
            <p style="position: absolute; left: 64px; top: 326px; display: flex; align-items: center; gap: 10px; font-size: 16px; color: var(--c-dark-42-ink)">
              <span>
                {m.clash?.a.note ?? ""}
              </span>
            </p>
          </div>
          {" "}
          <div class="fromR" style="--d: .05s; position: absolute; left: 0; top: 0; width: 1440px; height: 900px; background: var(--c-dark); color: #ffffff; clip-path: polygon(0 66%, 100% 34%, 100% 100%, 0 100%)">
            <p class="lab" style="position: absolute; right: 64px; width: 640px; top: 470px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: right; color: var(--c-ink-10)">
              {m.clash?.b.meta ?? ""}
            </p>
            {" "}
            <Fit class="k clamp" text={m.clash?.b.text ?? ""} short={m.clash?.b.short} {...opens(m.clash?.b.open)} style={`display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 4; overflow: hidden; overflow-wrap: anywhere; position: absolute; right: 64px; width: 640px; top: 500px; text-align: right; font-size: ${clashSize(m.clash?.b.text ?? "", 1500, 40, 64)}px; line-height: .92`} />
            {" "}
            <p style="position: absolute; right: 64px; top: 674px; display: flex; align-items: center; gap: 10px; font-size: 16px; color: var(--c-ink-10)">
              <span>
                {m.clash?.b.note ?? ""}
              </span>
            </p>
            {" "}
            <div class="up" style="--d: 1.3s; position: absolute; right: 64px; width: 640px; top: 718px; display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px">
              <span class="lab" style="max-width: 100%; box-sizing: border-box; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 8px 12px; border-radius: 999px; background: #ffffff; color: var(--c-ink)">
                {m.clash?.scope ?? ""}
              </span>
              <span class="lab" style="padding: 8px 12px; border-radius: 999px; border: 1.5px solid #ffffff">
                {"Possible clash"}
              </span>
              <span class="lab" style="padding: 8px 12px; border-radius: 999px; border: 1.5px solid #ffffff">
                {m.clash?.state ?? ""}
              </span>
            </div>
          </div>
          {" "}
          {/* A tug-of-war rope along the line where the two halves meet. */}
          <TugRope w={1440} h={900} left={594} right={306} knotX={600} scale={1.25} delay={0.5} id="desk" grips={[170, 1280]} people={1.1} />
        </div>
        {" "}
        <div class="flash" aria-hidden="true" style="--d: .58s; position: absolute; left: 0; top: 0; width: 1440px; height: 900px; background: #ffffff; pointer-events: none" />
      </section>
      {" "}
    </>
  );
}
