import { Fragment } from "preact";
import { opens } from "../open";
import type { CardProps } from "../types";

// Card 09, ported from the design canvas.
export default function Card09({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide bright in-slam ${v.c9}`} aria-label={`${m.o9.map((o) => o.ch).join("")} decisions are still open`} style="background: var(--c-warn); color: var(--c-ink)">
        {" "}
        {/* The number and the heading share a row, so the heading moves right if the number is wider than its
            slot. The number also gets smaller as it gets more digits, so the heading keeps room to read. */}
        <div style="position: absolute; left: 14px; right: 18px; top: 48px; display: flex; align-items: flex-start; gap: 16px">
        <div class="k" style={`flex: none; min-width: 188px; font-size: ${m.o9.length <= 2 ? 144 : m.o9.length === 3 ? 104 : 72}px`}>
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
        <p class="k up" style="--d: .7s; flex: 1; min-width: 0; margin-top: 26px; font-size: 29px; line-height: .95">
          {"decisions still open."}
        </p>
        </div>
        {" "}
        <p class="up" style="--d: .8s; position: absolute; left: 20px; right: 20px; top: 228px; font-size: 17px; line-height: 1.3; font-weight: 650">
          {"Reopened or in a possible clash, and not settled since."}
        </p>
        {" "}
        <div>
          {m.openRows[0] && (
            <div class="drop" style="--r: -1deg; --d: .55s; position: absolute; left: 20px; top: 700px; width: 320px">
              <div class="bob" {...opens(m.openRows[0]?.open)} style="--b: -.2s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-soft); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[0]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[0]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[1] && (
            <div class="drop" style="--r: 2.5deg; --d: .64s; position: absolute; left: 30px; top: 650px; width: 310px">
              <div class="bob" {...opens(m.openRows[1]?.open)} style="--b: -.9s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-light); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[1]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[1]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[2] && (
            <div class="drop" style="--r: -3.5deg; --d: .73s; position: absolute; left: 12px; top: 600px; width: 326px">
              <div class="bob" {...opens(m.openRows[2]?.open)} style="--b: -1.6s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-accent); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[2]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[2]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[3] && (
            <div class="drop" style="--r: 1.5deg; --d: .82s; position: absolute; left: 46px; top: 550px; width: 304px">
              <div class="bob" {...opens(m.openRows[3]?.open)} style="--b: -2.3s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-dark); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[3]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[3]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[4] && (
            <div class="drop" style="--r: -2.5deg; --d: .91s; position: absolute; left: 22px; top: 500px; width: 320px">
              <div class="bob" {...opens(m.openRows[4]?.open)} style="--b: -.5s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-mid); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[4]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[4]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[5] && (
            <div class="drop" style="--r: 3deg; --d: 1s; position: absolute; left: 34px; top: 450px; width: 300px">
              <div class="bob" {...opens(m.openRows[5]?.open)} style="--b: -1.2s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-soft); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[5]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[5]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[6] && (
            <div class="drop" style="--r: -1.5deg; --d: 1.09s; position: absolute; left: 10px; top: 400px; width: 330px">
              <div class="bob" {...opens(m.openRows[6]?.open)} style="--b: -2s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-light); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[6]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[6]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[7] && (
            <div class="drop" style="--r: 2deg; --d: 1.18s; position: absolute; left: 40px; top: 350px; width: 316px">
              <div class="bob" {...opens(m.openRows[7]?.open)} style="--b: -.8s; height: 52px; border-radius: 14px 14px 6px 6px; background: #fffaf1; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-accent); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[7]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[7]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
          {" "}
          {m.openRows[8] && (
            <div class="drop" style="--r: -3deg; --d: 1.27s; position: absolute; left: 16px; top: 296px; width: 324px">
              <div class="bob" {...opens(m.openRows[8]?.open)} style="--b: -1.5s; height: 52px; border-radius: 14px 14px 6px 6px; background: #ffffff; border: 2px solid var(--c-ink); box-shadow: 4px 5px 0 var(--c-ink); display: flex; align-items: center; gap: 10px; padding: 0 12px; box-sizing: border-box">
                <i style="width: 14px; height: 14px; border-radius: 4px; background: var(--c-ink); flex: none" />
                <span style="flex: 1; font-size: 15px; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                  {m.openRows[8]?.text ?? ""}
                </span>
                <span class="mono" style="flex: none; white-space: nowrap; font-size: 12px; font-weight: 700">
                  {m.openRows[8]?.count ?? ""}
                </span>
              </div>
            </div>
          )}
        </div>
        {" "}
        {m.openMore && (
          <span class="pop mono" style="--d: 1.45s; position: absolute; right: 20px; top: 766px; padding: 7px 12px; border-radius: 999px; background: var(--c-ink); color: #ffffff; font-size: 13px; font-weight: 700">
            {m.openMore}
          </span>
        )}
      </section>
      {" "}
    </>
  );
}
