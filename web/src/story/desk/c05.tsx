import markWhite from "../../assets/brand/mark-white.svg";
import { keepHyphens } from "../keepHyphens";
import { clashSize, fit } from "../model";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 05, ported from the design canvas.
export default function Card05({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide pale in-show ${v.c5}`} aria-label="The decision with the clearest trail" style="--t: .58s; background: var(--c-soft); color: var(--c-ink)">
        {" "}
        {/* The quote and its source sit together, so the channel reads as where the quote was said. */}
        <div style="position: absolute; left: 64px; width: 620px; top: 110px">
          <p class="up" {...opens(m.trail?.open)} style={`display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 4; overflow: hidden; overflow-wrap: anywhere; --d: .66s; font-size: ${clashSize(m.trail?.quoteLong ?? "", 3400, 44, 64)}px; line-height: 1; font-weight: 850; letter-spacing: -.04em`}>
            {keepHyphens(m.trail?.quoteLong ?? "")}
          </p>
          <p class="up" style="--d: .72s; margin-top: 22px; display: flex; align-items: center; gap: 10px; font-size: 16px; font-weight: 600; color: var(--c-ink-84)">
            <i aria-hidden="true" style="flex: none; width: 28px; height: 2px; border-radius: 1px; background: var(--c-dark)" />
            <span style="min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
              {m.trail?.byline ?? ""}
            </span>
          </p>
        </div>
        {" "}
        <div class="print" {...opens(m.trail?.open)} style="--d: .7s; position: absolute; z-index: 2; left: 780px; width: 560px; top: 110px; border-radius: 22px; background: #ffffff; overflow: hidden; isolation: isolate; box-shadow: 0 24px 50px color-mix(in srgb, var(--c-ink-86) 35%, transparent)">
          <div style="height: 46px; background: var(--c-ink); color: #ffffff; display: flex; align-items: center; gap: 10px; padding: 0 16px">
            <img src={markWhite} alt="" style="width: 18px; height: 20px" />
            <span class="lab">
              {"Decision pass"}
            </span>
            <span class="mono" style="margin-left: auto; font-size: 11px; color: var(--c-light)">
              {m.trail ? `No. ${m.trail.footer.split(" ")[0]}` : ""}
            </span>
          </div>
          {" "}
          <div style="padding: 18px 20px 0; position: relative">
            <div style="display: flex; justify-content: space-between; gap: 16px">
              <div style="min-width: 0; flex: 1">
                <p class="lab" style="color: var(--c-ink-60)">
                  {"From"}
                </p>
                <p class="k" style="margin-top: 8px; font-size: 65px">
                  {m.trail?.fromCode ?? ""}
                </p>
                <p class="mono" style="margin-top: 8px; font-size: 11px; color: var(--c-ink-66); white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.fromName ?? ""}
                </p>
                <p class="mono" style="margin-top: 2px; font-size: 11px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.fromDate ?? ""}
                </p>
              </div>
              {" "}
              <div style="min-width: 0; flex: 1; text-align: right">
                <p class="lab" style="color: var(--c-ink-60)">
                  {"To"}
                </p>
                <p class="k" style="margin-top: 8px; font-size: 65px">
                  {m.trail?.toCode ?? ""}
                </p>
                <p class="mono" style="margin-top: 8px; font-size: 11px; color: var(--c-ink-66); white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.toName ?? ""}
                </p>
                <p class="mono" style="margin-top: 2px; font-size: 11px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.toDate ?? ""}
                </p>
              </div>
            </div>
            {" "}
            <div aria-hidden="true" style="position: absolute; left: 170px; right: 166px; top: 62px; height: 18px">
              <div style="position: absolute; left: 0; right: 0; top: 8px; border-top: 2px dashed var(--c-soft)" />
              {" "}
              <svg class="fly" width="18" height="18" viewBox="0 0 16 16" style="position: absolute; top: 0; margin-left: -9px; --d: 1.4s">
                <path d="M2 2l12 6-12 6 3-6z" fill="var(--c-dark)" />
              </svg>
            </div>
            {" "}
            <div class="up" style="--d: 1.2s; margin-top: 16px; border-radius: 12px; background: var(--c-dark-6); padding: 10px 12px; display: flex; align-items: center; gap: 10px">
              <span class="lab" style="color: var(--c-dark)">
                {"Via"}
              </span>
              <span style="font-size: 13px; font-weight: 600; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                {m.trail?.via ?? ""}
              </span>
            </div>
            {" "}
            <div style="margin-top: 16px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px 12px">
              <div>
                <p class="lab" style="color: var(--c-ink-60)">
                  {m.trail?.grid[0].label ?? ""}
                </p>
                <p style="margin-top: 5px; font-size: 22px; font-weight: 850; letter-spacing: -.03em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.grid[0].value ?? ""}
                </p>
              </div>
              {" "}
              <div>
                <p class="lab" style="color: var(--c-ink-60)">
                  {m.trail?.grid[1].label ?? ""}
                </p>
                <p style="margin-top: 5px; font-size: 22px; font-weight: 850; letter-spacing: -.03em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.grid[1].value ?? ""}
                </p>
              </div>
              {" "}
              <div>
                <p class="lab" style="color: var(--c-ink-60)">
                  {m.trail?.grid[2].label ?? ""}
                </p>
                <p style="margin-top: 5px; font-size: 22px; font-weight: 850; letter-spacing: -.03em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.grid[2].value ?? ""}
                </p>
              </div>
              {" "}
              <div>
                <p class="lab" style="color: var(--c-ink-60)">
                  {m.trail?.grid[3].label ?? ""}
                </p>
                <p style="margin-top: 5px; font-size: 22px; font-weight: 850; letter-spacing: -.03em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.trail?.grid[3].value ?? ""}
                </p>
              </div>
            </div>
          </div>
          {" "}
          <div style="position: relative; margin: 16px 0 14px; border-top: 2px dashed var(--c-dark-14)">
            <i style="position: absolute; left: -12px; top: -12px; width: 22px; height: 22px; border-radius: 50%; background: var(--c-soft)" />
            <i style="position: absolute; right: -12px; top: -12px; width: 22px; height: 22px; border-radius: 50%; background: var(--c-soft)" />
          </div>
          {" "}
          <span class="stamp lab" style="--d: 2.5s; --r: -9deg; position: absolute; right: 18px; bottom: 22px; z-index: 1; padding: 8px 12px; border: 3px solid var(--c-mid); border-radius: 8px; color: var(--c-mid); background: rgba(255,255,255,.7); font-size: 20px">
            {"Landed"}
          </span>
          {" "}
          <div style="padding: 0 20px 16px">
            <div aria-hidden="true" style="height: 40px; background: repeating-linear-gradient(90deg, var(--c-ink) 0 2px, transparent 2px 4px, var(--c-ink) 4px 7px, transparent 7px 9px, var(--c-ink) 9px 10px, transparent 10px 14px, var(--c-ink) 14px 17px, transparent 17px 19px)" />
            <p class="mono" style="margin-top: 8px; font-size: 11px; color: var(--c-ink-66); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-right: 110px">
              {m.trail?.footer ?? ""}
            </p>
          </div>
        </div>
        {" "}
        <div class="up" style="--d: 2.6s; position: absolute; left: 64px; width: 640px; top: 480px; display: flex; align-items: center; gap: 20px">
          <span class="k" style={`font-size: ${fit(m.trail?.days ?? "", 460, 103)}px; white-space: nowrap`}>
            {m.trail?.days ?? ""}
          </span>
          <span style="font-size: 19px; line-height: 1.3; font-weight: 700">
            {m.trail?.daysText ?? ""}
          </span>
        </div>
        {" "}
        <div class="up" style="--d: 2.8s; position: absolute; left: 64px; width: 600px; top: 660px; display: flex; flex-direction: column; gap: 14px">
          <div>
            <p class="mono" style="font-size: 13px; font-weight: 600; display: flex; justify-content: space-between">
              <span>
                {m.trail?.bars[0].label ?? ""}
              </span>
              <span>
                {m.trail?.bars[0].value ?? ""}
              </span>
            </p>
            <div style="margin-top: 6px; height: 12px; border-radius: 6px; background: color-mix(in srgb, var(--c-ink) 10%, transparent)">
              <i class="fill" style={`display: block; width: ${m.trail?.bars[0].width ?? "0%"}; height: 12px; border-radius: 6px; background: var(--c-ink); --d: 3s; --fd: 1s`} />
            </div>
          </div>
          {" "}
          <div>
            <p class="mono" style="font-size: 13px; font-weight: 600; display: flex; justify-content: space-between">
              <span>
                {m.trail?.bars[1].label ?? ""}
              </span>
              <span>
                {m.trail?.bars[1].value ?? ""}
              </span>
            </p>
            <div style="margin-top: 6px; height: 12px; border-radius: 6px; background: color-mix(in srgb, var(--c-ink) 10%, transparent)">
              <i class="fill" style={`display: block; width: ${m.trail?.bars[1].width ?? "0%"}; height: 12px; border-radius: 6px; background: var(--c-dark); --d: 3.1s; --fd: 1.2s`} />
            </div>
          </div>
        </div>
        {" "}
        <div aria-hidden="true" class="fadein" style="--d: 2.2s; position: absolute; left: 800px; top: 566px; width: 540px; height: 270px; pointer-events: none; --sw: -540px">
          <svg class="ilx" aria-hidden="true" width="540" height="270" viewBox="0 0 540 270" style="left: 0; top: 0; overflow: hidden; -webkit-mask-image: linear-gradient(to right, transparent 0, #000 12%, #000 88%, transparent 100%); mask-image: linear-gradient(to right, transparent 0, #000 12%, #000 88%, transparent 100%)">
            <g stroke="var(--c-ink)" stroke-width="2" stroke-linejoin="round">
              <g style="transform: translate(0, 34px); opacity: 0.55">
                <g class="i-cl" style="--cd: 23s; --cdl: -3s; --cw: 600px">
                  <path d="M0 0 q-16 0 -14 -12 q2 -12 16 -8 q6 -14 22 -8 q10 -10 22 0 q14 -2 14 10 q0 12 -14 12 z" transform="scale(0.8)" fill="#ffffff" />
                </g>
              </g>
              <g style="transform: translate(0, 62px); opacity: 0.8">
                <g class="i-cl" style="--cd: 17s; --cdl: -11s; --cw: 600px">
                  <path d="M0 0 q-16 0 -14 -12 q2 -12 16 -8 q6 -14 22 -8 q10 -10 22 0 q14 -2 14 10 q0 12 -14 12 z" transform="scale(1.1)" fill="#ffffff" />
                </g>
              </g>
              <g style="transform: translate(0, 150px); opacity: 0.95">
                <g class="i-cl" style="--cd: 13s; --cdl: -2s; --cw: 600px">
                  <path d="M0 0 q-16 0 -14 -12 q2 -12 16 -8 q6 -14 22 -8 q10 -10 22 0 q14 -2 14 10 q0 12 -14 12 z" transform="scale(1.25)" fill="#ffffff" />
                </g>
              </g>
              <g style="transform: translate(0, 176px); opacity: 0.5">
                <g class="i-cl" style="--cd: 29s; --cdl: -19s; --cw: 600px">
                  <path d="M0 0 q-16 0 -14 -12 q2 -12 16 -8 q6 -14 22 -8 q10 -10 22 0 q14 -2 14 10 q0 12 -14 12 z" transform="scale(0.7)" fill="#ffffff" />
                </g>
              </g>
              <g style="transform: translate(0, 112px); opacity: 0.7">
                <g class="i-cl" style="--cd: 19s; --cdl: -14s; --cw: 600px">
                  <path d="M0 0 q-16 0 -14 -12 q2 -12 16 -8 q6 -14 22 -8 q10 -10 22 0 q14 -2 14 10 q0 12 -14 12 z" transform="scale(0.9)" fill="#ffffff" />
                </g>
              </g>
              <g style="transform: translate(0, 44px); opacity: 0.45">
                <g class="i-cl" style="--cd: 31s; --cdl: -25s; --cw: 600px">
                  <path d="M0 0 q-16 0 -14 -12 q2 -12 16 -8 q6 -14 22 -8 q10 -10 22 0 q14 -2 14 10 q0 12 -14 12 z" transform="scale(0.6)" fill="#ffffff" />
                </g>
              </g>
            </g>
          </svg>
          <div class="i-float" style="position: absolute; left: 118px; top: 44px">
            <svg class="ilx" aria-hidden="true" width="360" height="180" viewBox="0 0 320 160">
              <defs>
                <clipPath id="plane-body">
                  <path d="M32 80 Q30 75 40 74 L86 69 H262 C285 69 300 78 305 88 C308 96 302 104 288 107 Q275 110 262 110 H108 Q80 110 56 100 L36 88 Q30 85 32 80 Z" />
                </clipPath>
              </defs>
              <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M-130 82 H30" stroke="#ffffff" stroke-width="6" stroke-opacity=".5" />
                <path d="M-100 92 H40" stroke="#ffffff" stroke-width="3" stroke-opacity=".3" />
                {/* The fin sits behind the body, so the body hides where it joins. */}
                <path d="M42 76 L30 32 Q29.5 30 32 30 H44 Q47 30 49 33 L78 62 Q83 67 92 70 Z" fill="var(--c-dark)" />
                <path d="M32.5 41 H57 L62 46 H33.9 Z M35.6 52 H68 L73 57 H37 Z" fill="var(--c-accent)" stroke="none" />
                {/* The body: light on top, blue below, a dark line between. */}
                <path d="M32 80 Q30 75 40 74 L86 69 H262 C285 69 300 78 305 88 C308 96 302 104 288 107 Q275 110 262 110 H108 Q80 110 56 100 L36 88 Q30 85 32 80 Z" fill="var(--c-paper)" />
                <g clip-path="url(#plane-body)" stroke="none">
                  <rect x="0" y="91" width="320" height="30" fill="var(--c-mid)" />
                  <rect x="0" y="89" width="320" height="2.6" fill="var(--c-dark)" />
                </g>
                <path d="M32 80 Q30 75 40 74 L86 69 H262 C285 69 300 78 305 88 C308 96 302 104 288 107 Q275 110 262 110 H108 Q80 110 56 100 L36 88 Q30 85 32 80 Z" fill="none" />
                <rect x="102.0" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="115.7" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="129.4" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="143.1" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="156.8" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="170.5" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="184.2" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="197.9" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="211.6" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="225.3" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <rect x="239.0" y="81" width="4.6" height="6.4" rx="2" fill="var(--c-ink)" stroke="none" />
                <path d="M272.5 79 H281 L282 85 H274 Q271.5 85 271.5 83 Z" fill="var(--c-accent)" stroke-width="1.4" />
                <path d="M284 79 H290 Q293.5 79 296 84.5 L296.2 85 H285 Z" fill="var(--c-accent)" stroke-width="1.4" />
                {/* The tail wing: a thin swept blade across the tail. */}
                <path d="M20 77 Q18 75 22 75 L44 78 Q66 81 70 86 Q66 90 54 89 L36 85 Q24 82 20 77 Z" fill="var(--c-light)" />
                {/* The engine hangs from the wing on a short pylon. */}
                <path d="M168 104 L192 105.6 L188 112 H172 Z" fill="var(--c-light)" />
                <path d="M162 116 H155 Q151 116 151 120 V127 Q151 130 155 130 H162 Z" fill="var(--c-mid)" />
                <rect x="160" y="111" width="34" height="22" rx="8" fill="var(--c-dark)" />
                <ellipse cx="194" cy="122" rx="4" ry="11" fill="var(--c-night)" />
                <path d="M167 115.5 h20" stroke="rgba(255,255,255,.5)" stroke-width="2" />
                {/* The main wing: wide at the root, tapering to a clean tip. */}
                <path d="M86 91 L224 99.5 Q228 100 227 103 L226.2 105 Q225.4 107 222 106.8 L112 103.5 Q94 102.5 86 91 Z" fill="var(--c-light)" />
              </g>
            </svg>
            <i class="mark" style="left: 55px; top: 65px; width: 11px; height: 12px; color: #ffffff" />
          </div>
        </div>
      </section>
      {" "}
      <div class={`tx tx-s ${v.c5}`} aria-hidden="true">
        <i style="--d: 0.00s; background: var(--c-accent)" />
        <i style="--d: 0.05s; background: var(--c-night)" />
        <i style="--d: 0.10s; background: var(--c-light)" />
        <i style="--d: 0.15s; background: var(--c-dark)" />
        <i style="--d: 0.20s; background: var(--c-soft)" />
      </div>
      {" "}
    </>
  );
}
