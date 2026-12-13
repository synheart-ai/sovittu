import markWhite from "../../assets/brand/mark-white.svg";
import { fit } from "../model";
import { opens } from "../open";
import { TileWord } from "../TileWord";
import type { CardProps } from "../types";

// Card 13, ported from the design canvas.
export default function Card13({ v, m }: CardProps) {
  const at = m.poster[5].value.indexOf(", ");
  const commitLines = at > 0 ? [m.poster[5].value.slice(0, at + 1), m.poster[5].value.slice(at + 2)] : [m.poster[5].value];
  const commitSize = Math.min(26, Math.floor(302 / (Math.max(...commitLines.map((l) => l.length)) * 0.55)));
  return (
    <>
      {" "}
      <section class={`slide in-iris ${v.c13}`} aria-label={`Your ${m.year} poster`} style="background: var(--c-night); color: #ffffff">
        {/* The poster comes in as the gift's walls fall; its tiles pop once the box is gone. */}
        <div class="tilt" style="--d: 2.6s; position: absolute; left: 20px; top: 24px; width: 350px; border-radius: 26px; background: var(--c-ink); padding: 10px; box-sizing: border-box; box-shadow: 0 30px 60px rgba(0,0,0,.45)">
          <div style="height: 34px; display: flex; align-items: center; gap: 8px; padding: 0 6px">
            <img src={markWhite} alt="Sovittu" style="width: 16px; height: 18px" />
            <span class="lab">
              {m.name}
            </span>
            <span class="lab" style="margin-left: auto; color: var(--c-light)">
              {m.year}
            </span>
          </div>
          {" "}
          <div style="margin-top: 8px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px">
            <div class="pop" {...opens(m.poster[0].open)} style="--d: 3.60s; grid-column: span 2; height: 130px; border-radius: 18px; background: var(--c-accent); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[0].label}
              </span>
              <span class="k" style="font-size: 76px">
                {m.poster[0].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[1].open)} style="--d: 3.70s; height: 104px; border-radius: 18px; background: var(--c-dark); color: #ffffff; padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[1].label}
              </span>
              <span class="k" style="font-size: 46px">
                {m.poster[1].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[2].open)} style="--d: 3.78s; height: 104px; border-radius: 18px; background: var(--c-light); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[2].label}
              </span>
              <TileWord text={m.poster[2].value} width={150} max={33} height={58} min={20} />
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[3].open)} style="--d: 3.86s; height: 104px; border-radius: 18px; background: var(--c-soft); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[3].label}
              </span>
              <span class="k" style={`font-size: ${fit(m.poster[3].value, 150, 33)}px; white-space: nowrap`}>
                {m.poster[3].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[4].open)} style="--d: 3.94s; height: 104px; border-radius: 18px; background: var(--c-warn); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[4].label}
              </span>
              <span class="k" style={`font-size: ${fit(m.poster[4].value, 150, 46)}px; white-space: nowrap`}>
                {m.poster[4].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[5].open)} style="--d: 4.02s; grid-column: span 2; height: 98px; border-radius: 18px; background: #ffffff; color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab" style="color: var(--c-dark-92)">
                {m.poster[5].label}
              </span>
              {/* Always two lines on phone ("37 made," / "25 with evidence"), so every report lines up the same way. */}
              <span class="k" style={`font-size: ${commitSize}px; line-height: .95; white-space: nowrap`}>
                {commitLines[0]}
                {commitLines[1] && <br />}
                {commitLines[1]}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[6].open)} style="--d: 4.10s; height: 96px; border-radius: 18px; background: var(--c-mid); color: #ffffff; padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[6].label}
              </span>
              <span class="k" style={`font-size: ${fit(m.poster[6].value, 150, 45)}px; white-space: nowrap`}>
                {m.poster[6].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[7].open)} style="--d: 4.18s; height: 96px; border-radius: 18px; background: var(--c-paper); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[7].label}
              </span>
              <span class="k" style={`font-size: ${fit(m.poster[7].value, 150, 29)}px; white-space: nowrap`}>
                {m.poster[7].value}
              </span>
            </div>
          </div>
        </div>
        {" "}
        {" "}
        <div class="up" style="--d: 3s; position: absolute; left: 20px; right: 20px; top: 668px; display: flex; flex-direction: column; gap: 10px">
          <button class="btn" onClick={v.share} style="border: 0; background: #ffffff; color: var(--c-ink)">
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M8 10V2M4.5 5.5 8 2l3.5 3.5M3 9v4.5h10V9" />
            </svg>
            {v.shareLabel}
          </button>
          {" "}
          <div style="display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px">
            <button class="btn" onClick={v.sources} style="height: 46px; border: 1.5px solid rgba(255,255,255,.35); background: transparent; color: #ffffff; font-size: 14px">
              {"See sources"}
            </button>
            {" "}
            <button class="btn" onClick={v.replay} style="height: 46px; border: 1.5px solid rgba(255,255,255,.35); background: transparent; color: #ffffff; font-size: 14px">
              <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M2.5 8a5.5 5.5 0 1 0 1.6-3.9M2.5 2.5v3h3" />
              </svg>
              {"Watch again"}
            </button>
          </div>
        </div>
        {" "}
        <p class="up mono" style="--d: 3.1s; position: absolute; left: 20px; right: 20px; top: 782px; text-align: center; font-size: 11px; line-height: 1.5; color: var(--c-ink-30)">
          {m.counted}
        </p>
        {" "}
        {/* The gift. Lid ribbon, bow knot and box ribbon all share the box's centre line. */}
        <div aria-hidden="true" class="gx gx-gone" style="left: 60px; top: 215px; width: 270px; height: 230px">
          <div class="gx-in" style="position: absolute; inset: 0">
            <div class="gx-shake" style="position: absolute; inset: 0; transform-origin: 50% 100%">
              <div class="gx-L" style="position: absolute; left: 0; top: 28px; width: 135px; height: 202px; background: var(--c-accent); border: 3px solid var(--c-ink); box-sizing: border-box; box-shadow: inset 0 -28px 0 var(--c-mid); border-right: 0">
                <i style="position: absolute; right: 0; top: 0; bottom: 0; width: 16px; background: var(--c-paper); border-left: 3px solid var(--c-ink)" />
                <i style="position: absolute; left: 14px; top: 30px; width: 49px; height: 6px; border-radius: 3px; background: rgba(255,255,255,.55)" />
              </div>
              <div class="gx-R" style="position: absolute; left: 134px; top: 28px; width: 136px; height: 202px; background: var(--c-accent); border: 3px solid var(--c-ink); box-sizing: border-box; box-shadow: inset 0 -28px 0 var(--c-mid); border-left: 0">
                <i style="position: absolute; left: 0; top: 0; bottom: 0; width: 17px; background: var(--c-paper); border-right: 3px solid var(--c-ink)" />
              </div>
              <div class="gx-lid" style="position: absolute; left: -16px; top: 0; width: 302px; height: 46px; background: var(--c-accent); border: 3px solid var(--c-ink); border-radius: 6px; box-sizing: border-box; box-shadow: inset 0 -8px 0 var(--c-mid)">
                <i style="position: absolute; left: 129px; top: -3px; bottom: -3px; width: 32px; background: var(--c-paper); border-left: 3px solid var(--c-ink); border-right: 3px solid var(--c-ink)" />
                <i style="position: absolute; left: 16px; top: 10px; width: 59px; height: 6px; border-radius: 3px; background: rgba(255,255,255,.55)" />
                <svg width="135" height="70" viewBox="0 0 120 62" style="position: absolute; left: 80.5px; top: -59px; overflow: visible">
                  <g stroke="var(--c-ink)" stroke-width="3.5" stroke-linejoin="round">
                    <path d="M60 50 C40 10 4 6 8 30 C10 46 40 50 60 50 Z" fill="var(--c-light)" />
                    <path d="M60 50 C80 10 116 6 112 30 C110 46 80 50 60 50 Z" fill="var(--c-light)" />
                    <path d="M22 26 q14 2 28 18 M98 26 q-14 2 -28 18" fill="none" stroke="var(--c-mid)" stroke-width="2.5" />
                    <circle cx="60" cy="50" r="10" fill="var(--c-paper)" />
                  </g>
                </svg>
              </div>
            </div>
          </div>
        </div>
        <div aria-hidden="true" class="gx" style="left: 60px; top: 215px; width: 270px; height: 230px">
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 5px; border-radius: 2px; background: var(--c-accent); --x: -117px; --y: -218px; --r: -68deg; --cd: 1.57s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 8px; height: 5px; border-radius: 2px; background: var(--c-light); --x: 179px; --y: -210px; --r: -395deg; --cd: 1.53s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-soft); --x: -139px; --y: -146px; --r: -511deg; --cd: 1.65s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 10px; height: 6px; border-radius: 2px; background: #ffffff; --x: 163px; --y: -108px; --r: 354deg; --cd: 1.64s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 8px; height: 6px; border-radius: 2px; background: var(--c-paper); --x: 143px; --y: -139px; --r: 339deg; --cd: 1.57s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 5px; border-radius: 2px; background: var(--c-warn); --x: 189px; --y: -210px; --r: 168deg; --cd: 1.60s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 6px; border-radius: 2px; background: var(--c-accent); --x: 145px; --y: -273px; --r: -264deg; --cd: 1.51s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-light); --x: 111px; --y: -191px; --r: -173deg; --cd: 1.53s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 6px; border-radius: 2px; background: var(--c-soft); --x: -120px; --y: -177px; --r: 270deg; --cd: 1.62s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 5px; border-radius: 2px; background: #ffffff; --x: 38px; --y: -193px; --r: -142deg; --cd: 1.58s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 6px; border-radius: 2px; background: var(--c-paper); --x: -179px; --y: -171px; --r: 258deg; --cd: 1.40s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 8px; height: 5px; border-radius: 2px; background: var(--c-warn); --x: -37px; --y: -252px; --r: 479deg; --cd: 1.60s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 8px; height: 14px; border-radius: 2px; background: var(--c-accent); --x: 164px; --y: -210px; --r: 306deg; --cd: 1.58s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-light); --x: -121px; --y: -232px; --r: 227deg; --cd: 1.53s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 14px; border-radius: 2px; background: var(--c-soft); --x: 76px; --y: -258px; --r: -54deg; --cd: 1.58s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 12px; height: 14px; border-radius: 2px; background: #ffffff; --x: -140px; --y: -206px; --r: -461deg; --cd: 1.49s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-paper); --x: 111px; --y: -155px; --r: -204deg; --cd: 1.60s" />
          <i class="gx-conf" style="left: 135px; top: 46px; width: 8px; height: 5px; border-radius: 2px; background: var(--c-warn); --x: 27px; --y: -258px; --r: 338deg; --cd: 1.56s" />
        </div>
      </section>
      {" "}
      <div class={`tx tx-i ${v.c13}`} aria-hidden="true">
        <i style="--d: 0s; background: var(--c-light)" />
        <i style="--d: .08s; background: var(--c-soft)" />
        <i style="--d: .16s; background: var(--c-accent)" />
      </div>
      {" "}
    </>
  );
}
