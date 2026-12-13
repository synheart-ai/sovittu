import markWhite from "../../assets/brand/mark-white.svg";
import type { CardProps } from "../types";

// Card 00, ported from the design canvas.
export default function Card00({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide cover in-iris ${v.c0}`} aria-label={`Your ${m.year} in decisions`} style="background: var(--c-ink); color: #ffffff">
        <div aria-hidden="true" class="fadein" style="--d: 0.4s; position: absolute; left: 840px; top: 300px; width: 900px; height: 999px">
          <i class="mark drift" style="--sp: 160s; inset: 0; color: rgba(255,255,255,.045)" />
        </div>
        {" "}
        <div class="up" style="--d: .35s; position: absolute; left: 64px; right: 64px; top: 52px; display: flex; align-items: center; gap: 12px">
          <img src={markWhite} alt="Sovittu" style="width: 26px; height: 29px" />
          {" "}
          <span class="lab" style="min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
            {m.name}
          </span>
          {" "}
          <span class="lab" style="margin-left: auto; flex: none; padding-left: 24px; color: var(--c-light)">
            {m.period}
          </span>
        </div>
        {" "}
        <h1 class="k" aria-label={m.year} style="position: absolute; left: 44px; top: 90px; margin: 0; font-size: 360px; display: flex">
          <span class="rm">
            <span style="--d: .3s">
              <span class="stripes tstripe">
                {m.year.slice(0, 2)}
              </span>
            </span>
          </span>
          {" "}
          <span class="rm">
            <span style="--d: .45s">
              <span class="stripes tstripe">
                {m.year.slice(2)}
              </span>
            </span>
          </span>
        </h1>
        {" "}
        <p class="up mono" style="--d: 1s; position: absolute; left: 64px; top: 420px; font-size: 16px; margin: 0; line-height: 1.7; color: var(--c-ink-30)">
          {m.sample ? `Sample company. ${m.read} read.` : `${m.read} read to ${m.until}.`}
          <br />
          {"Names hidden before any model saw them."}
        </p>
        {" "}
        <p class="up lead" style="--d: .7s; position: absolute; left: 1090px; right: 64px; top: 200px; font-size: 50px; line-height: 1; font-weight: 800; letter-spacing: -.04em">
          {"Your year in decisions."}
        </p>
        {" "}
        <div style="position: absolute; left: -40px; right: -40px; top: 620px; height: 64px; transform: rotate(-2.5deg)">
          <div class="fromR" style="--d: .85s; height: 64px; background: var(--c-accent); color: var(--c-ink); display: flex; align-items: center; overflow: hidden">
            <div class="mq lab" style="--sp: 26s; font-size: 18px">
              <span style="padding-right: 36px; white-space: nowrap">
                {v.mq}{v.mq}
              </span>
              <span style="padding-right: 36px; white-space: nowrap">
                {v.mq}{v.mq}
              </span>
            </div>
          </div>
        </div>
        {" "}
      </section>
      {" "}
      <div class={`tx tx-i ${v.c0}`} aria-hidden="true">
        <i style="--d: 0.00s; background: var(--c-dark)" />
        <i style="--d: 0.08s; background: var(--c-accent)" />
        <i style="--d: 0.16s; background: var(--c-light)" />
      </div>
      {" "}
    </>
  );
}
