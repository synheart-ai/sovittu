import { Fragment } from "preact";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 02, ported from the design canvas.
export default function Card02({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-show ${v.c2}`} aria-label={`${m.peakMonth} was your busiest month`} style="--t: .55s; background: var(--c-night); color: #ffffff">
        {" "}
        <div class="up mono" aria-hidden="true" style="--d: .6s; position: absolute; right: 64px; top: 30px; display: flex; align-items: center; gap: 3px; font-size: 11px; color: var(--c-ink-42)">
          <span style="margin-right: 4px">
            {"less"}
          </span>
          <i style="width: 10px; height: 10px; border-radius: 2px; background: var(--c-cal-0)" />
          <i style="width: 10px; height: 10px; border-radius: 2px; background: var(--c-cal-1)" />
          <i style="width: 10px; height: 10px; border-radius: 2px; background: var(--c-cal-2)" />
          <i style="width: 10px; height: 10px; border-radius: 2px; background: var(--c-cal-3)" />
          <i style="width: 10px; height: 10px; border-radius: 2px; background: var(--c-cal-4)" />
          <i style="width: 10px; height: 10px; border-radius: 2px; background: var(--c-cal-5)" />
          <span style="margin-left: 4px">
            {"more"}
          </span>
        </div>
        {" "}
        <p class="up lead" style="--d: .64s; position: absolute; left: 20px; top: 58px; font-size: 24px; font-weight: 750; letter-spacing: -.03em">
          {m.peakIntro}
        </p>
        {" "}
        <p class="k" {...opens(m.peakOpen)} style={`position: absolute; left: 14px; top: 96px; font-size: ${m.peakSize}px; color: var(--c-light)`}>
          <span class="rm">
            <span style="--d: .7s">
              {m.peakMonth}
            </span>
          </span>
        </p>
        {" "}
        <div style="position: absolute; left: 22px; top: 198px; width: 346px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px 18px">
          {m.cal.map((mo: any, i: number) => (
            <Fragment key={i}>
              {" "}
              <div {...opens(mo.open)}>
                <p class="mono" style={`font-size: 11px; font-weight: 600; letter-spacing: .1em; color: ${mo.lc}`}>
                  {mo.name}
                </p>
                {" "}
                <div style="margin-top: 6px; display: grid; grid-template-columns: repeat(7, 12px); gap: 2px">
                  {(mo.cells as any[]).map((ce: any, i: number) => (
                    <Fragment key={i}>
                      <i class={ce.cls} style={`display: block; width: 12px; height: 12px; background: ${ce.bg}; --d: ${ce.d}`} />
                    </Fragment>
                  ))}
                </div>
              </div>
              {" "}
            </Fragment>
          ))}
        </div>
        {" "}
        <div style="position: absolute; left: 20px; right: 20px; top: 656px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px">
          <div class="up" {...opens(m.busiest.open)} style="--d: 1.9s; border-top: 2px solid var(--c-light); padding-top: 10px">
            <p class="k" style="font-size: 34px">
              {m.busiest.n}
            </p>
            <p style="margin-top: 6px; font-size: 12.5px; line-height: 1.35; color: var(--c-ink-18)">
              {m.busiest.text}
            </p>
          </div>
          {" "}
          <div class="up" {...opens(m.weekday.open)} style="--d: 2s; border-top: 2px solid var(--c-accent); padding-top: 10px">
            <p class="k" style="font-size: 34px">
              {m.weekday.n}
            </p>
            <p style="margin-top: 6px; font-size: 12.5px; line-height: 1.35; color: var(--c-ink-18)">
              {m.weekday.text}
            </p>
          </div>
          {" "}
          <div class="up" {...opens(m.quiet.open)} style="--d: 2.1s; border-top: 2px solid var(--c-dark-92-ink); padding-top: 10px">
            <p class="k" style="font-size: 34px">
              {m.quiet.n}
            </p>
            <p style="margin-top: 6px; font-size: 12.5px; line-height: 1.35; color: var(--c-ink-18)">
              {m.quiet.text}
            </p>
          </div>
        </div>
        {" "}
        <p class="up mono" style="--d: 2.3s; position: absolute; left: 20px; right: 20px; top: 770px; font-size: 11px; color: var(--c-ink-42)">
          {m.calNote}
        </p>
      </section>
      {" "}
      <div class={`tx tx-b ${v.c2}`} aria-hidden="true">
        <i style="top: 0%; --d: 0s; background: var(--c-accent)" />
        <i style="top: 16.6%; --d: .04s; background: var(--c-dark)" />
        <i style="top: 33.2%; --d: .08s; background: var(--c-light)" />
        <i style="top: 49.8%; --d: .12s; background: var(--c-mid)" />
        <i style="top: 66.4%; --d: .16s; background: var(--c-soft)" />
        <i style="top: 83%; --d: .2s; background: var(--c-accent-84)" />
      </div>
      {" "}
    </>
  );
}
