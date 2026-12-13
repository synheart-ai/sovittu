import { Fit } from "../Fit";
import { opens } from "../open";
import { TugRope } from "../TugRope";
import type { CardProps } from "../types";

// Card 07, ported from the design canvas.
export default function Card07({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-show ${v.c7}`} aria-label="Your biggest possible clash" style="--t: 0s; background: transparent; color: var(--c-ink)">
        <div class="shake" style="--d: .62s; position: absolute; left: 0; top: 0; width: 390px; height: 844px">
          <div class="fromL grad" style="--d: .05s; position: absolute; left: 0; top: 0; width: 390px; height: 844px; background: var(--c-accent); clip-path: polygon(0 0, 100% 0, 100% 44%, 0 56%)">
            {" "}
            <p class="lab" style="position: absolute; left: 20px; top: 88px; right: 20px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--c-dark-42-ink)">
              {m.clash?.a.meta ?? ""}
            </p>
            {" "}
            <Fit class="k clamp" text={m.clash?.a.text ?? ""} short={m.clash?.a.short} {...opens(m.clash?.a.open)} style={`display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; position: absolute; left: 18px; right: 18px; top: 112px; font-size: ${m.clash?.a.size ?? 41}px; line-height: .92`} />
            {" "}
            <p style="position: absolute; left: 20px; right: 20px; top: 212px; display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--c-dark-42-ink)">
              <span>
                {m.clash?.a.note ?? ""}
              </span>
            </p>
          </div>
          {" "}
          <div class="fromR" style="--d: .05s; position: absolute; left: 0; top: 0; width: 390px; height: 844px; background: var(--c-dark); color: #ffffff; clip-path: polygon(0 56%, 100% 44%, 100% 100%, 0 100%)">
            <p class="lab" style="position: absolute; left: 20px; top: 548px; right: 20px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--c-ink-10)">
              {m.clash?.b.meta ?? ""}
            </p>
            {" "}
            <Fit class="k clamp" text={m.clash?.b.text ?? ""} short={m.clash?.b.short} {...opens(m.clash?.b.open)} style={`display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; position: absolute; left: 18px; right: 18px; top: 572px; font-size: ${m.clash?.b.size ?? 41}px; line-height: .92`} />
            {" "}
            <p style="position: absolute; left: 20px; right: 20px; top: 672px; display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--c-ink-10)">
              <span>
                {m.clash?.b.note ?? ""}
              </span>
            </p>
            {" "}
            <div class="up" style="--d: 1.3s; position: absolute; left: 20px; right: 20px; top: 714px; display: flex; flex-wrap: wrap; gap: 6px">
              <span class="lab" style="max-width: 100%; box-sizing: border-box; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 7px 10px; border-radius: 999px; background: #ffffff; color: var(--c-ink)">
                {m.clash?.scope ?? ""}
              </span>
              <span class="lab" style="padding: 7px 10px; border-radius: 999px; border: 1.5px solid #ffffff">
                {"Possible clash"}
              </span>
              <span class="lab" style="padding: 7px 10px; border-radius: 999px; border: 1.5px solid #ffffff">
                {m.clash?.state ?? ""}
              </span>
            </div>
          </div>
          {" "}
          {/* A tug-of-war rope along the line where the two halves meet. */}
          <TugRope w={390} h={844} left={473} right={371} knotX={195} scale={1} delay={0.5} id="phone" grips={[90, 300]} people={0.85} />
        </div>
        {" "}
        <div class="flash" aria-hidden="true" style="--d: .58s; position: absolute; left: 0; top: 0; width: 390px; height: 844px; background: #ffffff; pointer-events: none" />
      </section>
      {" "}
    </>
  );
}
