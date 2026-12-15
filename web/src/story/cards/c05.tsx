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
        <div style="position: absolute; left: 20px; right: 20px; top: 54px">
          <p class="up" {...opens(m.trail?.open)} style={`display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; overflow-wrap: anywhere; --d: .66s; font-size: ${clashSize(m.trail?.quote ?? "", 1500, 20, 30)}px; line-height: 1.04; font-weight: 850; letter-spacing: -.04em`}>
            {keepHyphens(m.trail?.quote ?? "")}
          </p>
          <p class="up" style="--d: .72s; margin-top: 10px; display: flex; align-items: center; gap: 10px; font-size: 13px; font-weight: 600; color: var(--c-ink-84)">
            <i aria-hidden="true" style="flex: none; width: 18px; height: 2px; border-radius: 1px; background: var(--c-dark)" />
            <span style="min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
              {m.trail?.byline ?? ""}
            </span>
          </p>
        </div>
        {" "}
        <div class="print" {...opens(m.trail?.open)} style="--d: .7s; position: absolute; left: 20px; right: 20px; top: 160px; border-radius: 22px; background: #ffffff; overflow: hidden; isolation: isolate; box-shadow: 0 24px 50px color-mix(in srgb, var(--c-ink-86) 35%, transparent)">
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
                <p class="k" style="margin-top: 8px; font-size: 50px">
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
                <p class="k" style="margin-top: 8px; font-size: 50px">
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
            <div aria-hidden="true" style="position: absolute; left: 128px; right: 124px; top: 52px; height: 18px">
              <div style="position: absolute; left: 0; right: 0; top: 8px; border-top: 2px dashed var(--c-soft)" />
              {" "}
              <svg class="fly" width="18" height="18" viewBox="0 0 16 16" style="position: absolute; top: 0; margin-left: -9px; --d: 1.4s">
                <path d="M2 2l12 6-12 6 3-6z" fill="var(--c-dark)" />
              </svg>
            </div>
            {" "}
            <div class="up" style="--d: 1.2s; margin-top: 12px; border-radius: 12px; background: var(--c-dark-6); padding: 10px 12px; display: flex; align-items: center; gap: 10px">
              <span class="lab" style="color: var(--c-dark)">
                {"Via"}
              </span>
              <span style="font-size: 13px; font-weight: 600; min-width: 0; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden">
                {m.trail?.via ?? ""}
              </span>
            </div>
            {" "}
            <div style="margin-top: 12px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 12px">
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
          <div style="position: relative; margin: 12px 0 12px; border-top: 2px dashed var(--c-dark-14)">
            <i style="position: absolute; left: -12px; top: -12px; width: 22px; height: 22px; border-radius: 50%; background: var(--c-soft)" />
            <i style="position: absolute; right: -12px; top: -12px; width: 22px; height: 22px; border-radius: 50%; background: var(--c-soft)" />
          </div>
          {" "}
          <span class="stamp lab" style="--d: 2.5s; --r: -9deg; position: absolute; right: 18px; bottom: 22px; z-index: 1; padding: 8px 12px; border: 3px solid var(--c-mid); border-radius: 8px; color: var(--c-mid); background: rgba(255,255,255,.7); font-size: 20px">
            {"Landed"}
          </span>
          {" "}
          <div style="padding: 0 20px 16px">
            <div aria-hidden="true" style="height: 32px; background: repeating-linear-gradient(90deg, var(--c-ink) 0 2px, transparent 2px 4px, var(--c-ink) 4px 7px, transparent 7px 9px, var(--c-ink) 9px 10px, transparent 10px 14px, var(--c-ink) 14px 17px, transparent 17px 19px)" />
            <p class="mono" style="margin-top: 8px; font-size: 11px; color: var(--c-ink-66); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-right: 124px">
              {m.trail?.footer ?? ""}
            </p>
          </div>
        </div>
        {" "}
        <div class="up" style="--d: 2.6s; position: absolute; left: 20px; right: 20px; top: 622px; display: flex; align-items: center; gap: 14px">
          <span class="k" style={`font-size: ${fit(m.trail?.days ?? "", 210, 65)}px; white-space: nowrap`}>
            {m.trail?.days ?? ""}
          </span>
          <span style="font-size: 15px; line-height: 1.3; font-weight: 700">
            {m.trail?.daysText ?? ""}
          </span>
        </div>
        {" "}
        <div class="up" style="--d: 2.8s; position: absolute; left: 20px; right: 20px; top: 702px; display: flex; flex-direction: column; gap: 9px">
          <div>
            <p class="mono" style="font-size: 11px; font-weight: 600; display: flex; justify-content: space-between">
              <span>
                {m.trail?.bars[0].label ?? ""}
              </span>
              <span>
                {m.trail?.bars[0].value ?? ""}
              </span>
            </p>
            <div style="margin-top: 4px; height: 10px; border-radius: 5px; background: color-mix(in srgb, var(--c-ink) 10%, transparent)">
              <i class="fill" style={`display: block; width: ${m.trail?.bars[0].width ?? "0%"}; height: 10px; border-radius: 5px; background: var(--c-ink); --d: 3s; --fd: 1s`} />
            </div>
          </div>
          {" "}
          <div>
            <p class="mono" style="font-size: 11px; font-weight: 600; display: flex; justify-content: space-between">
              <span>
                {m.trail?.bars[1].label ?? ""}
              </span>
              <span>
                {m.trail?.bars[1].value ?? ""}
              </span>
            </p>
            <div style="margin-top: 4px; height: 10px; border-radius: 5px; background: color-mix(in srgb, var(--c-ink) 10%, transparent)">
              <i class="fill" style={`display: block; width: ${m.trail?.bars[1].width ?? "0%"}; height: 10px; border-radius: 5px; background: var(--c-dark); --d: 3.1s; --fd: 1.2s`} />
            </div>
          </div>
        </div>
      </section>
      {" "}
      <div class={`tx tx-s ${v.c5}`} aria-hidden="true">
        <i style="--d: 0s; background: var(--c-accent)" />
        <i style="--d: .05s; background: var(--c-night)" />
        <i style="--d: .1s; background: var(--c-light)" />
        <i style="--d: .15s; background: var(--c-dark)" />
        <i style="--d: .2s; background: var(--c-soft)" />
      </div>
      {" "}
    </>
  );
}
