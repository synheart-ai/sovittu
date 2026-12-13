import markWhite from "../../assets/brand/mark-white.svg";
import type { CardProps } from "../types";

// Card 00, ported from the design canvas.
export default function Card00({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide cover in-iris ${v.c0}`} aria-label={`Your ${m.year} in decisions`} style="background: var(--c-ink); color: #ffffff">
        <div aria-hidden="true" class="fadein" style="--d: 0.4s; position: absolute; left: -170px; top: 450px; width: 600px; height: 666px">
          <i class="mark drift" style="--sp: 140s; inset: 0; color: rgba(255,255,255,.05)" />
        </div>
        {" "}
        <div class="up" style="--d: .35s; position: absolute; left: 20px; right: 64px; top: 30px; display: flex; align-items: center; gap: 10px">
          <img src={markWhite} alt="Sovittu" style="width: 24px; height: 27px" />
          {" "}
          <span class="lab" style="min-width: 0; line-height: 1.35; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere">
            {m.name}
          </span>
        </div>
        {" "}
        <h1 class="k" aria-label={m.year} style="position: absolute; left: 12px; top: 86px; font-size: 241px">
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
        <p class="up mono" style="--d: 1s; position: absolute; left: 20px; right: 20px; top: 522px; font-size: 13px; margin: 0; line-height: 1.7; color: var(--c-ink-30)">
          {m.sample ? `Sample company. ${m.read} read.` : `${m.read} read to ${m.until}.`}
          <br />
          {"Names hidden before any model saw them."}
        </p>
        {" "}
        <p class="up lead" style="--d: .7s; position: absolute; left: 20px; right: 20px; top: 588px; font-size: 34px; line-height: 1.02; font-weight: 800; letter-spacing: -.04em">
          {"Your year in decisions."}
        </p>
        {" "}
        <div style="position: absolute; left: -30px; right: -30px; top: 684px; height: 50px; transform: rotate(-4deg)">
          <div class="fromR" style="--d: .85s; height: 50px; background: var(--c-accent); color: var(--c-ink); display: flex; align-items: center; overflow: hidden">
            <div class="mq lab" style="--sp: 18s; font-size: 15px">
              <span style="padding-right: 28px; white-space: nowrap">
                {v.mq}
              </span>
              <span style="padding-right: 28px; white-space: nowrap">
                {v.mq}
              </span>
            </div>
          </div>
        </div>
        {" "}
        <div class="up mono" style="--d: 1.15s; position: absolute; left: 20px; right: 20px; bottom: 68px; display: flex; align-items: center; justify-content: flex-end; font-size: 13px; color: var(--c-ink-30)">
          <span style="display: inline-flex; align-items: center; gap: 8px; color: #ffffff">
            {"Tap to unwrap"}
            <svg class="nudge" width="18" height="18" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="var(--c-light)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M3 9h12M10 4l5 5-5 5" />
            </svg>
          </span>
        </div>
      </section>
      {" "}
      <div class={`tx tx-i ${v.c0}`} aria-hidden="true">
        <i style="--d: 0s; background: var(--c-dark)" />
        <i style="--d: .08s; background: var(--c-accent)" />
        <i style="--d: .16s; background: var(--c-light)" />
      </div>
      {" "}
    </>
  );
}
