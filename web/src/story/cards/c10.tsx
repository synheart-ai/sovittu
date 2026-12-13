import markWhite from "../../assets/brand/mark-white.svg";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 10, ported from the design canvas.
export default function Card10({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-zoom ${v.c10}`} aria-label={`${m.commitments.title} ${m.commitments.sub}`} style="background: var(--c-ink); color: #ffffff">
        <div style="position: absolute; left: 20px; right: 20px; top: 28px; display: flex; justify-content: space-between">
        </div>
        {" "}
        <div aria-hidden="true" style="position: absolute; left: 0; right: 0; top: 52px; overflow: hidden">
          <div class="mq k" style="--sp: 26s; font-size: 36px; line-height: 1.1; color: transparent; -webkit-text-stroke: 1px var(--c-ink-78)">
            <span style="padding-right: 20px; white-space: nowrap">
              {m.commitments.marqueeA}
            </span>
            <span style="padding-right: 20px; white-space: nowrap">
              {m.commitments.marqueeA}
            </span>
          </div>
        </div>
        {" "}
        <div class="flip" style="--d: .55s; position: absolute; left: 30px; top: 104px; width: 330px; height: 580px">
          <div class="face" style="transform: rotateY(180deg)">
            <div class="stripes" style="position: absolute; left: 0; top: 0; right: 0; bottom: 0" />
            <div class="cardback" style="position: absolute; left: 8px; top: 8px; right: 8px; bottom: 8px; border-radius: 18px" />
          </div>
          {" "}
          <div class="face" style="box-shadow: 0 30px 60px rgba(0,0,0,.5)">
            <div class="stripes" style="position: absolute; left: 0; top: 0; right: 0; bottom: 0" />
            {" "}
            {/* A column that reaches down to the footer: the headline box takes whatever height is spare,
                so the card never ends in an empty gap. */}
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
              <div style="position: relative; flex: 1; margin-top: 12px; min-height: 176px; border-radius: 14px; background: var(--c-dark); padding: 16px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
                <p class="k morph" style="--d: 1.4s; transform-origin: 0 100%; font-size: 33px; line-height: .92">
                  {m.commitments.title}
                  <br />
                  <span style="color: var(--c-light)">
                    {m.commitments.sub}
                  </span>
                </p>
              </div>
              {" "}
              <p class="lab" style="margin-top: 16px; color: var(--c-light)">
                {"What happened to them"}
              </p>
              {" "}
<p style="margin-top: 8px; font-size: 14px; line-height: 1.4; color: var(--c-ink-18)">
                {m.commitments.about}
              </p>
              {" "}
              {/* What happened to them: one split bar, what each colour means, then the past-due line. */}
              <div class="up" style="--d: 1.8s; margin-top: 14px; display: flex; gap: 3px; height: 12px">
                {m.commitments.split.filter((p) => p.value !== "0").map((p) => (
                  <span key={p.kind} style={`width: ${p.width}; min-width: 4px; border-radius: 3px; background: ${p.colour}`} />
                ))}
              </div>
              {" "}
              <div style="margin-top: 16px; display: flex; flex-direction: column; gap: 10px">
                {m.commitments.split.map((p, i) => (
                  <div key={p.kind} class="up" {...opens(p.open)} style={`--d: ${1.9 + i * 0.08}s; display: grid; grid-template-columns: 12px minmax(0, 1fr) auto; align-items: center; gap: 10px`}>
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
              <p class="up" {...opens(m.commitments.checkOpen)} style="--d: 2.2s; margin-top: 18px; font-size: 15px; line-height: 1.4; font-weight: 700; color: var(--c-light)">
                {m.commitments.check}
              </p>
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
        {" "}
        <div aria-hidden="true" style="position: absolute; left: 0; right: 0; top: 700px; overflow: hidden">
          <div class="mq rev k" style="--sp: 26s; font-size: 36px; line-height: 1.1; color: transparent; -webkit-text-stroke: 1px var(--c-ink-78)">
            <span style="padding-right: 20px; white-space: nowrap">
              {m.commitments.marqueeB}
            </span>
            <span style="padding-right: 20px; white-space: nowrap">
              {m.commitments.marqueeB}
            </span>
          </div>
        </div>
      </section>
      {" "}
    </>
  );
}
