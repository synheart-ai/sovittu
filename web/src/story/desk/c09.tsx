import { Fragment } from "preact";
import { BoxPile } from "../BoxPile";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 09, ported from the design canvas.
export default function Card09({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide bright in-slam ${v.c9}`} aria-label={`${m.o9.map((o) => o.ch).join("")} decisions are still open`} style="background: var(--c-warn); color: var(--c-ink)">
        {" "}
        <div class="k" style="position: absolute; left: 54px; top: 96px; font-size: 258px">
          <span class="odo" role="img" aria-label={m.o9.map((o) => o.ch).join("")}>
            {m.o9.map((o: any, i: number) => (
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
        <p class="k up" style="--d: .7s; position: absolute; left: 64px; width: 600px; top: 380px; font-size: 62px; line-height: .95">
          {"decisions still open."}
        </p>
        {" "}
        <p class="up" style="--d: .8s; position: absolute; left: 64px; width: 520px; top: 508px; font-size: 24px; line-height: 1.3; font-weight: 650">
          {"Reopened or in a possible clash, and not settled since."}
        </p>
        {" "}
        {m.openMore && (
          <span class="pop mono" style="--d: 1.45s; position: absolute; right: 140px; top: 786px; padding: 10px 16px; border-radius: 999px; background: var(--c-ink); color: #ffffff; font-size: 15px; font-weight: 700">
            {m.openMore}
          </span>
        )}
        {" "}
        {/* The oldest open decision, as a ticket like the ones on the right: a label, then its title on one line. */}
        {m.oldest && (
          <div class="up" {...opens(m.oldestOpen)} style="--d: 1.55s; position: absolute; left: 64px; width: 400px; top: 768px; padding: 12px 18px 13px; border-radius: 14px; background: #fffaf1; color: var(--c-ink); border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); box-sizing: border-box">
            <p class="lab" style="opacity: .6">
              {m.oldest.since}
            </p>
            <p style="margin-top: 7px; font-size: 18px; line-height: 1.25; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
              {m.oldest.title}
            </p>
          </div>
        )}
        {" "}
        <div>
          {m.openRows[0] && (
            <div class="drop" style="--r: -1deg; --d: .55s; position: absolute; left: 800px; top: 700px; width: 500px">
              <div class="bob" {...opens(m.openRows[0]?.open)} style="--b: -.2s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-soft); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[0]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[0]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[1] && (
            <div class="drop" style="--r: 2.5deg; --d: .64s; position: absolute; left: 830px; top: 630px; width: 480px">
              <div class="bob" {...opens(m.openRows[1]?.open)} style="--b: -.9s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-light); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[1]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[1]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[2] && (
            <div class="drop" style="--r: -3.5deg; --d: .73s; position: absolute; left: 780px; top: 560px; width: 520px">
              <div class="bob" {...opens(m.openRows[2]?.open)} style="--b: -1.6s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-accent); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[2]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[2]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[3] && (
            <div class="drop" style="--r: 1.5deg; --d: .82s; position: absolute; left: 860px; top: 490px; width: 470px">
              <div class="bob" {...opens(m.openRows[3]?.open)} style="--b: -2.3s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-dark); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[3]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[3]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[4] && (
            <div class="drop" style="--r: -2.5deg; --d: .91s; position: absolute; left: 800px; top: 420px; width: 500px">
              <div class="bob" {...opens(m.openRows[4]?.open)} style="--b: -.5s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-mid); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[4]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[4]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[5] && (
            <div class="drop" style="--r: 3deg; --d: 1s; position: absolute; left: 840px; top: 350px; width: 470px">
              <div class="bob" {...opens(m.openRows[5]?.open)} style="--b: -1.2s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-soft); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[5]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[5]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[6] && (
            <div class="drop" style="--r: -1.5deg; --d: 1.09s; position: absolute; left: 770px; top: 280px; width: 520px">
              <div class="bob" {...opens(m.openRows[6]?.open)} style="--b: -2s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-light); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[6]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[6]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[7] && (
            <div class="drop" style="--r: 2deg; --d: 1.18s; position: absolute; left: 850px; top: 210px; width: 480px">
              <div class="bob" {...opens(m.openRows[7]?.open)} style="--b: -.8s; height: 62px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-accent); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[7]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[7]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[8] && (
            <div class="drop" style="--r: -3deg; --d: 1.27s; position: absolute; left: 790px; top: 140px; width: 510px">
              <div class="bob" {...opens(m.openRows[8]?.open)} style="--b: -1.5s; height: 62px; border-radius: 14px 14px 6px 6px; background: #ffffff; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 18px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-ink); flex: none" />
                <span style="flex: 1; font-size: 19px; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[8]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 14px; font-weight: 700">
                  {m.openRows[8]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
        </div>
        {" "}
        <div aria-hidden="true" class="fadein " style="--d: 1.4s; position: absolute; left: 470px; top: 540px; pointer-events: none; ">
          <div style="transform: scale(1.15); transform-origin: 0 0">
            <BoxPile />
          </div>
        </div>
      </section>
      {" "}
    </>
  );
}
