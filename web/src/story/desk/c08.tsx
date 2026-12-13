import { Fragment } from "preact";
import { opens } from "../open";
import { keepHyphens } from "../keepHyphens";
import type { CardProps } from "../types";
import { BoxingRing } from "../BoxingRing";

// Card 08, ported from the design canvas.
export default function Card08({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-show ${v.c8}`} aria-label={`${m.o8.map((o) => o.ch).join("")} possible clashes in ${m.year}`} style="--t: .55s; background: var(--c-ink); color: #ffffff">
        {" "}
        {/* The number and the heading share a row, so the heading moves right as the number gets more digits. */}
        <div style="position: absolute; left: 54px; width: 700px; top: 96px; display: flex; align-items: flex-start; gap: 30px">
          {/* Thousands get a smaller number, so the heading and the scoreboard keep their room. */}
          <div class="k" style={`flex: none; font-size: ${m.o8.length <= 3 ? 206 : 120}px; color: var(--c-light)`}>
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
          {/* The heading and, under it, the scoreboard. They stack, so the board follows the heading wherever it wraps. */}
          <div style="flex: 1; min-width: 0; max-width: 330px; margin-top: 34px; display: flex; flex-direction: column; gap: 22px">
            <p class="up" style="--d: .8s; font-size: 40px; line-height: 1; font-weight: 850; letter-spacing: -.04em; white-space: nowrap">
              {m.clashLine}
            </p>
            {/* A fight-night scoreboard: open, settled, scopes. "Open" is lit, because those still need a winner. */}
            <div style="display: flex; gap: 10px">
              {m.clashBoard.map((c, i) => (
                <div key={c.label} class="up" style={`--d: ${1 + i * 0.08}s; flex: 1; padding: 14px 16px 13px; border-radius: 14px; background: ${i === 0 ? "var(--c-accent)" : "rgba(255,255,255,.07)"}; color: ${i === 0 ? "var(--c-ink)" : "#ffffff"}`}>
                  <p class="k" style="font-size: 40px; line-height: .9">
                    {c.value}
                  </p>
                  <p class="lab" style={`margin-top: 9px; opacity: ${i === 0 ? 0.8 : 0.6}`}>
                    {c.label}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
        {" "}
        {/* High enough that two rows and "+ N more" end above the boxing ring (top: 530px). */}
        <div style="position: absolute; left: 64px; width: 600px; top: 310px; display: flex; flex-direction: column">
          {m.bouts[3] && (
            <p class="lab up" style="--d: 1.4s; margin-bottom: 8px; color: var(--c-light)">
              {"Undercard"}
            </p>
          )}
          {" "}
          {[3, 4].map((k, i) =>
            m.bouts[k] ? (
              <div key={k} class="up" style={`--d: ${1.45 + i * 0.1}s; padding: 12px 2px; border-top: 1px solid var(--c-ink-86)`}>
                <div style="display: flex; align-items: baseline; justify-content: space-between; gap: 12px">
                  <span {...opens(m.bouts[k].aOpen)} style="min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 20px; line-height: 1.25; font-weight: 750">
                    {m.bouts[k].a}
                  </span>
                  <span class="lab" style="flex: none; max-width: 40%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--c-ink-30)">
                    {m.bouts[k].scope}
                  </span>
                </div>
                <div style="display: flex; align-items: baseline; justify-content: space-between; gap: 12px">
                  <span {...opens(m.bouts[k].bOpen)} style="min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 20px; line-height: 1.25; font-weight: 750">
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
          {m.clashMore && (
            <span class="pop mono" style="--d: 1.7s; align-self: flex-start; margin-top: 8px; padding: 7px 14px; border-radius: 999px; background: rgba(255,255,255,.1); color: #ffffff; font-size: 14px; font-weight: 700">
              {m.clashMore}
            </span>
          )}
        </div>
        {" "}
        <div style="position: absolute; left: 780px; right: 64px; top: 150px; display: flex; flex-direction: column; gap: 16px">
          {m.bouts[0] && (
          <div class="fromR" style="--d: 1.0s; border-radius: 20px; background: var(--c-accent); color: var(--c-ink); padding: 20px 26px; min-height: 150px; box-sizing: border-box">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px">
              <p class="lab">
                {m.bouts[0]?.head ?? ""}
              </p>
            </div>
            <p style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; margin-top: 14px; font-size: 32px; line-height: 1.15; font-weight: 850; letter-spacing: -.02em">
              <span {...opens(m.bouts[0]?.aOpen)}>{keepHyphens(m.bouts[0]?.a ?? "")}</span>{" "}
              <span class="mono" style="display: inline-block; font-size: 14px; font-weight: 700; padding: 4px 9px; border-radius: 6px; background: var(--c-ink); color: #ffffff; vertical-align: 6px">
                {"vs"}
              </span>
              {" "}<span {...opens(m.bouts[0]?.bOpen)}>{keepHyphens(m.bouts[0]?.b ?? "")}</span>
            </p>
          </div>
          )}
          {" "}
          {m.bouts[1] && (
          <div class="fromR" style="--d: 1.12s; border-radius: 20px; background: var(--c-light); color: var(--c-ink); padding: 20px 26px; min-height: 150px; box-sizing: border-box">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px">
              <p class="lab">
                {m.bouts[1]?.head ?? ""}
              </p>
            </div>
            <p style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; margin-top: 14px; font-size: 32px; line-height: 1.15; font-weight: 850; letter-spacing: -.02em">
              <span {...opens(m.bouts[1]?.aOpen)}>{keepHyphens(m.bouts[1]?.a ?? "")}</span>{" "}
              <span class="mono" style="display: inline-block; font-size: 14px; font-weight: 700; padding: 4px 9px; border-radius: 6px; background: var(--c-ink); color: #ffffff; vertical-align: 6px">
                {"vs"}
              </span>
              {" "}<span {...opens(m.bouts[1]?.bOpen)}>{keepHyphens(m.bouts[1]?.b ?? "")}</span>
            </p>
          </div>
          )}
          {" "}
          {m.bouts[2] && (
          <div class="fromR" style="--d: 1.24s; border-radius: 20px; background: var(--c-soft); color: var(--c-ink); padding: 20px 26px; min-height: 150px; box-sizing: border-box">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px">
              <p class="lab">
                {m.bouts[2]?.head ?? ""}
              </p>
            </div>
            <p style="display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; overflow-wrap: anywhere; margin-top: 14px; font-size: 32px; line-height: 1.15; font-weight: 850; letter-spacing: -.02em">
              <span {...opens(m.bouts[2]?.aOpen)}>{keepHyphens(m.bouts[2]?.a ?? "")}</span>{" "}
              <span class="mono" style="display: inline-block; font-size: 14px; font-weight: 700; padding: 4px 9px; border-radius: 6px; background: var(--c-ink); color: #ffffff; vertical-align: 6px">
                {"vs"}
              </span>
              {" "}<span {...opens(m.bouts[2]?.bOpen)}>{keepHyphens(m.bouts[2]?.b ?? "")}</span>
            </p>
          </div>
          )}
        </div>
        {" "}
        <BoxingRing />
      </section>
      {" "}
      <div class={`tx tx-b ${v.c8}`} aria-hidden="true">
        <i style="top: 0.0%; --d: 0.00s; background: var(--c-soft)" />
        <i style="top: 16.6%; --d: 0.04s; background: var(--c-accent)" />
        <i style="top: 33.2%; --d: 0.08s; background: var(--c-dark)" />
        <i style="top: 49.8%; --d: 0.12s; background: var(--c-light)" />
        <i style="top: 66.4%; --d: 0.16s; background: var(--c-mid)" />
        <i style="top: 83.0%; --d: 0.20s; background: var(--c-paper)" />
      </div>
      {" "}
    </>
  );
}
