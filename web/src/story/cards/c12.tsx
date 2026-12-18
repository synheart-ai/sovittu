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
        <div aria-hidden="true" class="fadein" style="--d: 0.6s; position: absolute; left: 150px; top: -60px; width: 380px; height: 422px">
          <i class="mark drift" style="--sp: 90s; inset: 0; color: rgba(255,255,255,.07)" />
        </div>
        {" "}
        <div class="up" style="--d: .6s; position: absolute; left: 20px; right: 20px; top: 30px; display: flex; align-items: center; gap: 10px">
          <img src={markWhite} alt="Sovittu" style="width: 20px; height: 22px" />
        </div>
        {" "}
        <h2 class="k" style="position: absolute; left: 18px; right: 18px; top: 70px; font-size: 48px; margin: 0">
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
        <div class="fromL" style="--d: .95s; position: absolute; left: 0; right: 0; top: 222px; height: 108px; background: var(--c-accent); color: var(--c-ink)">
          <span class="mono" style="position: absolute; left: 20px; top: 12px; font-size: 12px; font-weight: 700">
            {"01"}
          </span>
          <span class="lab" style="position: absolute; right: 20px; top: 12px">
            {"sovittu review"}
          </span>
          <span class="k rm" style="position: absolute; left: 16px; bottom: 12px; font-size: 26px">
            <span style="--d: 1.15s">
              {"CONFIRM WHAT’S REAL"}
            </span>
          </span>
        </div>
        {" "}
        <div class="fromR" style="--d: 1.07s; position: absolute; left: 0; right: 0; top: 330px; height: 108px; background: var(--c-light); color: var(--c-ink)">
          <span class="mono" style="position: absolute; left: 20px; top: 12px; font-size: 12px; font-weight: 700">
            {"02"}
          </span>
          <span class="lab" style="position: absolute; right: 20px; top: 12px">
            {"sovittu share"}
          </span>
          <span class="k rm" style="position: absolute; left: 16px; bottom: 12px; font-size: 26px">
            <span style="--d: 1.27s">
              {"SHARE, NO NAMES"}
            </span>
          </span>
        </div>
        {" "}
        <div class="fromL" style="--d: 1.19s; position: absolute; left: 0; right: 0; top: 438px; height: 108px; background: var(--c-warn); color: var(--c-ink)">
          <span class="mono" style="position: absolute; left: 20px; top: 12px; font-size: 12px; font-weight: 700">
            {"03"}
          </span>
          <span class="lab" style="position: absolute; right: 20px; top: 12px">
            {"with Synapse"}
          </span>
          <span class="k rm" style="position: absolute; left: 16px; bottom: 12px; font-size: 26px">
            <span style="--d: 1.39s">
              {"REMEMBER IT ALL YEAR"}
            </span>
          </span>
        </div>
        {" "}
        <p class="up" style="--d: 1.55s; position: absolute; left: 20px; right: 20px; top: 582px; font-size: 17px; line-height: 1.3; font-weight: 650; letter-spacing: -.015em">
          {SYNAPSE_PITCH}
        </p>
        {" "}
        <div class="up" style="--d: 1.7s; position: absolute; left: 20px; right: 20px; top: 644px; display: flex; flex-direction: column; gap: 8px; z-index: 9">
{/* The main ask: try Synapse. It opens in a new tab, so the story stays open. */}
          <a class="btn" href={SYNAPSE_URL} target="_blank" rel="noopener" style="height: 54px; background: #ffffff; color: var(--c-ink); font-size: 16px; text-decoration: none">
            {"Get Synapse"}
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M3 8h10M9 4l4 4-4 4" />
            </svg>
          </a>
          {" "}
          {/* Two outlined pills of the same size: the poster, and the command to try it yourself. */}
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px">
            <button class="btn" onClick={v.skipAd} style="height: 44px; border: 1.5px solid rgba(255,255,255,.45); border-radius: 22px; background: transparent; color: #ffffff; font-size: 14px; font-weight: 600">
              {"Show my poster"}
            </button>
            <CommandChip v={v} height={44} style="padding: 0 12px" />
          </div>
        </div>
      </section>
      {" "}
      <div class={`tx tx-b ${v.c12}`} aria-hidden="true">
        <i style="top: 0%; --d: 0s; background: var(--c-light)" />
        <i style="top: 16.6%; --d: .04s; background: var(--c-accent)" />
        <i style="top: 33.2%; --d: .08s; background: var(--c-warn)" />
        <i style="top: 49.8%; --d: .12s; background: var(--c-soft)" />
        <i style="top: 66.4%; --d: .16s; background: var(--c-mid)" />
        <i style="top: 83%; --d: .2s; background: var(--c-dark)" />
      </div>
      {" "}
    </>
  );
}
