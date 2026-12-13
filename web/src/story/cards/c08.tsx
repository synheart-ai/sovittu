import { Fragment } from "preact";
import { opens } from "../open";
import { keepHyphens } from "../keepHyphens";
import type { CardProps } from "../types";

// Card 08, ported from the design canvas.
export default function Card08({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-show ${v.c8}`} aria-label={`${m.o8.map((o) => o.ch).join("")} possible clashes in ${m.year}`} style="--t: .55s; background: var(--c-ink); color: #ffffff">
        {" "}
        {/* The number and the heading share a row, so the heading moves right if the number is wider than its
            slot. The number also gets smaller as it gets more digits, so the heading keeps room to read. */}
        <div style="position: absolute; left: 14px; right: 20px; top: 52px; display: flex; align-items: flex-start; gap: 16px">
        <div class="k" style={`flex: none; min-width: 174px; font-size: ${m.o8.length <= 2 ? 129 : m.o8.length === 3 ? 104 : 80}px; color: var(--c-light)`}>
          <span class="odo" role="img" aria-label={m.o8.map((o) => o.ch).join("")}>
            {m.o8.map((o: any, i: number) => (
              <Fragment key={i}>
                {o.dig && (
                  <>
                  <span class="oc">
                    <span class="os" style={`--y: ${o.y}; --d: ${o.d}`}>
                      {(o.s as any[]).map((n: any, i: number) => (
                        <Fragment key={i}>
                          <span>
                            {n}
                          </span>
                        </Fragment>
                      ))}
                    </span>
                  </span>
                  </>
                )}
                {o.sep && (
                  <>
                  <span>
                    {o.ch}
                  </span>
                  </>
                )}
              </Fragment>
            ))}
          </span>
        </div>
        {" "}
        <div style="flex: 1; min-width: 0; margin-top: 22px">
          <p class="up" style="--d: .8s; font-size: 24px; line-height: 1.02; font-weight: 850; letter-spacing: -.04em">
            {m.clashLine}
          </p>
          {" "}
          <p class="up mono" style="--d: .95s; margin-top: 35px; font-size: 12px; line-height: 1.4; color: var(--c-light)">
            {m.clashSub}
          </p>
        </div>
        </div>
        {" "}
        <div style="position: absolute; left: 20px; right: 20px; top: 216px; display: flex; flex-direction: column; gap: 10px">
          {m.bouts[0] && (
          <div class="fromR" style="--d: 1.0s; border-radius: 18px; background: var(--c-accent); color: var(--c-ink); padding: 14px 16px; min-height: 108px; box-sizing: border-box">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px">
              <p class="lab">
                {m.bouts[0]?.head ?? ""}
              </p>
            </div>
            <p style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; margin-top: 8px; font-size: 19px; line-height: 1.2; font-weight: 850; letter-spacing: -.02em">
              <span {...opens(m.bouts[0]?.aOpen)}>{keepHyphens(m.bouts[0]?.a ?? "")}</span>{" "}
              <span class="mono" style="display: inline-block; font-size: 11px; font-weight: 700; padding: 3px 7px; border-radius: 6px; background: var(--c-ink); color: #ffffff; vertical-align: 3px">
                {"vs"}
              </span>
              {" "}<span {...opens(m.bouts[0]?.bOpen)}>{keepHyphens(m.bouts[0]?.b ?? "")}</span>
            </p>
          </div>
          )}
          {" "}
          {m.bouts[1] && (
          <div class="fromR" style="--d: 1.12s; border-radius: 18px; background: var(--c-light); color: var(--c-ink); padding: 14px 16px; min-height: 108px; box-sizing: border-box">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px">
              <p class="lab">
                {m.bouts[1]?.head ?? ""}
              </p>
            </div>
            <p style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; margin-top: 8px; font-size: 19px; line-height: 1.2; font-weight: 850; letter-spacing: -.02em">
              <span {...opens(m.bouts[1]?.aOpen)}>{keepHyphens(m.bouts[1]?.a ?? "")}</span>{" "}
              <span class="mono" style="display: inline-block; font-size: 11px; font-weight: 700; padding: 3px 7px; border-radius: 6px; background: var(--c-ink); color: #ffffff; vertical-align: 3px">
                {"vs"}
              </span>
              {" "}<span {...opens(m.bouts[1]?.bOpen)}>{keepHyphens(m.bouts[1]?.b ?? "")}</span>
            </p>
          </div>
          )}
          {" "}
          {m.bouts[2] && (
          <div class="fromR" style="--d: 1.24s; border-radius: 18px; background: var(--c-soft); color: var(--c-ink); padding: 14px 16px; min-height: 108px; box-sizing: border-box">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px">
              <p class="lab">
                {m.bouts[2]?.head ?? ""}
              </p>
            </div>
            <p style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; margin-top: 8px; font-size: 19px; line-height: 1.2; font-weight: 850; letter-spacing: -.02em">
              <span {...opens(m.bouts[2]?.aOpen)}>{keepHyphens(m.bouts[2]?.a ?? "")}</span>{" "}
              <span class="mono" style="display: inline-block; font-size: 11px; font-weight: 700; padding: 3px 7px; border-radius: 6px; background: var(--c-ink); color: #ffffff; vertical-align: 3px">
                {"vs"}
              </span>
              {" "}<span {...opens(m.bouts[2]?.bOpen)}>{keepHyphens(m.bouts[2]?.b ?? "")}</span>
            </p>
          </div>
          )}
          {" "}
          {/* The "+ N more" pill shares the undercard's label row, so it takes no room above the controls. */}
          {(m.bouts[3] || m.clashMore) && (
            <div style="margin-top: 8px; display: flex; align-items: center; justify-content: space-between; gap: 10px">
              <p class="lab up" style="--d: 1.4s; color: var(--c-light)">
                {m.bouts[3] ? "Undercard" : ""}
              </p>
              {m.clashMore && (
                <span class="pop mono" style="--d: 1.7s; flex: none; padding: 4px 10px; border-radius: 999px; background: rgba(255,255,255,.1); color: #ffffff; font-size: 12px; font-weight: 700">
                  {m.clashMore}
                </span>
              )}
            </div>
          )}
          {" "}
          {[3, 4].map((k, i) =>
            m.bouts[k] ? (
              <div key={k} class="up" style={`--d: ${1.45 + i * 0.1}s; padding: 9px 2px; border-top: 1px solid var(--c-ink-86)`}>
                <div style="display: flex; align-items: baseline; justify-content: space-between; gap: 10px">
                  <span {...opens(m.bouts[k].aOpen)} style="min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 15px; line-height: 1.25; font-weight: 750">
                    {m.bouts[k].a}
                  </span>
                  <span class="lab" style="flex: none; max-width: 40%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--c-ink-30)">
                    {m.bouts[k].scope}
                  </span>
                </div>
                <div style="display: flex; align-items: baseline; justify-content: space-between; gap: 10px">
                  <span {...opens(m.bouts[k].bOpen)} style="min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 15px; line-height: 1.25; font-weight: 750">
                    <span style="color: var(--c-ink-42)">{"vs "}</span>
                    {m.bouts[k].b}
                  </span>
                  <span class="lab" style="flex: none; white-space: nowrap; color: var(--c-ink-30)">
                    {m.bouts[k].state}
                  </span>
                </div>
              </div>
            ) : null,
          )}
        </div>
      </section>
      {" "}
      <div class={`tx tx-b ${v.c8}`} aria-hidden="true">
        <i style="top: 0%; --d: 0s; background: var(--c-soft)" />
        <i style="top: 16.6%; --d: .04s; background: var(--c-accent)" />
        <i style="top: 33.2%; --d: .08s; background: var(--c-dark)" />
        <i style="top: 49.8%; --d: .12s; background: var(--c-light)" />
        <i style="top: 66.4%; --d: .16s; background: var(--c-mid)" />
        <i style="top: 83%; --d: .2s; background: var(--c-paper)" />
      </div>
      {" "}
    </>
  );
}
