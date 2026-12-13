import { Fragment } from "preact";
import { fit } from "../model";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 02, ported from the design canvas.
export default function Card02({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-show ${v.c2}`} aria-label={`${m.peakMonth} was your busiest month`} style="--t: .55s; background: var(--c-night); color: #ffffff">
        {" "}
        <div class="up mono" aria-hidden="true" style="--d: .6s; position: absolute; right: 64px; top: 104px; display: flex; align-items: center; gap: 3px; font-size: 12px; color: var(--c-ink-42)">
          <span style="margin-right: 4px">
            {"less"}
          </span>
          <i style="width: 13px; height: 13px; border-radius: 2px; background: var(--c-cal-0)" />
          <i style="width: 13px; height: 13px; border-radius: 2px; background: var(--c-cal-1)" />
          <i style="width: 13px; height: 13px; border-radius: 2px; background: var(--c-cal-2)" />
          <i style="width: 13px; height: 13px; border-radius: 2px; background: var(--c-cal-3)" />
          <i style="width: 13px; height: 13px; border-radius: 2px; background: var(--c-cal-4)" />
          <i style="width: 13px; height: 13px; border-radius: 2px; background: var(--c-cal-5)" />
          <span style="margin-left: 4px">
            {"more"}
          </span>
        </div>
        {" "}
        <p class="up lead" style="--d: .64s; position: absolute; left: 64px; top: 120px; font-size: 36px; font-weight: 750; letter-spacing: -.03em">
          {m.peakIntro}
        </p>
        {" "}
        <p class="k" {...opens(m.peakOpen)} style={`position: absolute; left: 56px; top: 176px; font-size: ${fit(m.peakMonth, 640, 151)}px; color: var(--c-light)`}>
          <span class="rm">
            <span style="--d: .7s">
              {m.peakMonth}
            </span>
          </span>
        </p>
        {" "}
        <div style="position: absolute; left: 64px; width: 560px; top: 420px; display: flex; flex-direction: column; gap: 22px">
          <div class="up" {...opens(m.busiest.open)} style="--d: 1.9s; display: grid; grid-template-columns: 150px minmax(0, 1fr); align-items: end; gap: 18px; border-top: 2px solid var(--c-light); padding-top: 14px">
            <p class="k" style="font-size: 55px">
              {m.busiest.n}
            </p>
            <p style="font-size: 17px; line-height: 1.35; color: var(--c-ink-18)">
              {m.busiest.text}
            </p>
          </div>
          {" "}
          <div class="up" {...opens(m.weekday.open)} style="--d: 2s; display: grid; grid-template-columns: 150px minmax(0, 1fr); align-items: end; gap: 18px; border-top: 2px solid var(--c-accent); padding-top: 14px">
            <p class="k" style="font-size: 55px">
              {m.weekday.n}
            </p>
            <p style="font-size: 17px; line-height: 1.35; color: var(--c-ink-18)">
              {m.weekday.text}
            </p>
          </div>
          {" "}
          <div class="up" {...opens(m.quiet.open)} style="--d: 2.1s; display: grid; grid-template-columns: 150px minmax(0, 1fr); align-items: end; gap: 18px; border-top: 2px solid var(--c-dark-92-ink); padding-top: 14px">
            <p class="k" style="font-size: 55px">
              {m.quiet.n}
            </p>
            <p style="font-size: 17px; line-height: 1.35; color: var(--c-ink-18)">
              {m.quiet.text}
            </p>
          </div>
        </div>
        {" "}
        <div style="position: absolute; left: 716px; top: 150px; width: 660px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 30px 34px">
          {m.cal.map((mo: any, i: number) => (
            <Fragment key={i}>
              {" "}
              <div {...opens(mo.open)}>
                <p class="mono" style={`font-size: 12px; font-weight: 600; letter-spacing: .1em; color: ${mo.lc}`}>
                  {mo.name}
                </p>
                {" "}
                <div style="margin-top: 8px; display: grid; grid-template-columns: repeat(7, 17px); gap: 3px">
                  {(mo.cells as any[]).map((ce: any, i: number) => (
                    <Fragment key={i}>
                      <i class={ce.cls} style={`display: block; width: 17px; height: 17px; background: ${ce.bg}; --d: ${ce.d}`} />
                    </Fragment>
                  ))}
                </div>
              </div>
              {" "}
            </Fragment>
          ))}
        </div>
        {" "}
        <p class="up mono" style="--d: 2.3s; position: absolute; left: 64px; top: 800px; font-size: 13px; color: var(--c-ink-42)">
          {m.calNote}
        </p>
      </section>
      {" "}
      <div class={`tx tx-b ${v.c2}`} aria-hidden="true">
        <i style="top: 0.0%; --d: 0.00s; background: var(--c-accent)" />
        <i style="top: 16.6%; --d: 0.04s; background: var(--c-dark)" />
        <i style="top: 33.2%; --d: 0.08s; background: var(--c-light)" />
        <i style="top: 49.8%; --d: 0.12s; background: var(--c-mid)" />
        <i style="top: 66.4%; --d: 0.16s; background: var(--c-soft)" />
        <i style="top: 83.0%; --d: 0.20s; background: var(--c-accent-84)" />
      </div>
      {" "}
    </>
  );
}
