import markWhite from "../../assets/brand/mark-white.svg";
import { CommandChip } from "../CommandChip";
import type { CardProps } from "../types";

/** Card 12 asks people to try Synapse. */
const SYNAPSE_URL = "https://synapse.work";
const SYNAPSE_PITCH = "Synapse remembers what you decided, so your team stops reopening it.";

// Card 12, ported from the design canvas.
export default function Card12({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-show ${v.c12}`} aria-label="Keep it going all year" style="--t: .55s; background: var(--c-dark); color: #ffffff">
        <div aria-hidden="true" class="fadein" style="--d: 0.6s; position: absolute; left: -220px; top: 430px; width: 760px; height: 844px">
          <i class="mark drift" style="--sp: 110s; inset: 0; color: rgba(255,255,255,.06)" />
        </div>
        {" "}
        <div class="up" style="--d: .6s; position: absolute; left: 64px; right: 64px; top: 46px; display: flex; align-items: center; gap: 12px">
          <img src={markWhite} alt="Sovittu" style="width: 22px; height: 24px" />
        </div>
        {" "}
        <h2 class="k" style="position: absolute; left: 60px; width: 700px; top: 120px; margin: 0; font-size: 89px">
          <span class="rm">
            <span style="--d: .65s">
              {"Next year,"}
            </span>
          </span>
          <span class="rm">
            <span style="--d: .75s">
              {"settle"}
            </span>
          </span>
          <span class="rm">
            <span style="--d: .85s; color: var(--c-light)">
              {"sooner."}
            </span>
          </span>
        </h2>
        {" "}
        <p class="up" style="--d: 1.55s; position: absolute; left: 64px; width: 600px; top: 500px; font-size: 24px; line-height: 1.3; font-weight: 650; letter-spacing: -.015em">
          {SYNAPSE_PITCH}
        </p>
        {" "}
        <p class="up" style="--d: 1.65s; position: absolute; left: 64px; top: 600px; display: flex; align-items: center; gap: 10px; font-size: 16px; color: var(--c-ink-10)">
          <span>
          </span>
        </p>
        {" "}
        {/* Same order as on phone: "Get Synapse" across the full width, then the poster and the command side by side. */}
        <div style="position: absolute; left: 64px; top: 680px; width: 460px; display: flex; flex-direction: column; gap: 12px; z-index: 9">
          {/* The main ask: try Synapse. It opens in a new tab, so the story stays open. */}
          <a class="btn up" href={SYNAPSE_URL} target="_blank" rel="noopener" style="--d: 1.7s; height: 58px; border-radius: 29px; background: #ffffff; color: var(--c-ink); font-size: 17px; text-decoration: none">
            {"Get Synapse"}
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M3 8h10M9 4l4 4-4 4" />
            </svg>
          </a>
          <div class="up" style="--d: 1.8s; display: grid; grid-template-columns: 1fr 1fr; gap: 12px">
            <button class="btn" onClick={v.skipAd} style="height: 50px; border: 1.5px solid rgba(255,255,255,.45); border-radius: 25px; background: transparent; color: #ffffff; font-size: 15px; font-weight: 600">
              {"Show my poster"}
            </button>
            <CommandChip v={v} height={50} />
          </div>
        </div>
        {" "}
        <div class="fromR" style="--d: 0.95s; position: absolute; left: 760px; right: 0; top: 170px; height: 150px; background: var(--c-accent); color: var(--c-ink)">
          <span class="mono" style="position: absolute; left: 36px; top: 18px; font-size: 14px; font-weight: 700">
            {"01"}
          </span>
          <span class="lab" style="position: absolute; right: 64px; top: 18px">
            {"sovittu review"}
          </span>
          <span class="k rm" style="position: absolute; left: 32px; bottom: 18px; font-size: 43px">
            <span style="--d: 1.15s">
              {"CONFIRM WHAT’S REAL"}
            </span>
          </span>
        </div>
        {" "}
        <div class="fromR" style="--d: 1.07s; position: absolute; left: 760px; right: 0; top: 330px; height: 150px; background: var(--c-light); color: var(--c-ink)">
          <span class="mono" style="position: absolute; left: 36px; top: 18px; font-size: 14px; font-weight: 700">
            {"02"}
          </span>
          <span class="lab" style="position: absolute; right: 64px; top: 18px">
            {"sovittu cards"}
          </span>
          <span class="k rm" style="position: absolute; left: 32px; bottom: 18px; font-size: 43px">
            <span style="--d: 1.27s">
              {"SHARE, NO NAMES"}
            </span>
          </span>
        </div>
        {" "}
        <div class="fromR" style="--d: 1.19s; position: absolute; left: 760px; right: 0; top: 490px; height: 150px; background: var(--c-warn); color: var(--c-ink)">
          <span class="mono" style="position: absolute; left: 36px; top: 18px; font-size: 14px; font-weight: 700">
            {"03"}
          </span>
          <span class="lab" style="position: absolute; right: 64px; top: 18px">
            {"with Synapse"}
          </span>
          <span class="k rm" style="position: absolute; left: 32px; bottom: 18px; font-size: 43px">
            <span style="--d: 1.39s">
              {"REMEMBER IT ALL YEAR"}
            </span>
          </span>
        </div>
        {" "}
        <div class="pop" aria-hidden="true" style="--d: 1.5s; position: absolute; left: 1210px; top: 640px; width: 150px; height: 150px">
          <svg class="spin" style="--sp: 14s; position: absolute; inset: 0" width="150" height="150" viewBox="0 0 108 108">
            <polygon fill="var(--c-warn)" stroke="var(--c-ink)" stroke-width="2" points="54,0 63,20 83,8 82,31 106,32 91,50 108,66 85,72 92,95 70,88 62,108 50,90 33,104 30,81 7,84 18,63 0,50 19,38 9,16 32,20" />
          </svg>
          <span class="k" style="position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; text-align: center; font-size: 22px; line-height: .9; color: var(--c-ink); transform: rotate(-10deg)">
            {"Made"}
            <br />
            {`for ${Number(m.year) + 1}`}
          </span>
        </div>
      </section>
      {" "}
      <div class={`tx tx-b ${v.c12}`} aria-hidden="true">
        <i style="top: 0.0%; --d: 0.00s; background: var(--c-light)" />
        <i style="top: 16.6%; --d: 0.04s; background: var(--c-accent)" />
        <i style="top: 33.2%; --d: 0.08s; background: var(--c-warn)" />
        <i style="top: 49.8%; --d: 0.12s; background: var(--c-soft)" />
        <i style="top: 66.4%; --d: 0.16s; background: var(--c-mid)" />
        <i style="top: 83.0%; --d: 0.20s; background: var(--c-dark)" />
      </div>
      {" "}
    </>
  );
}
