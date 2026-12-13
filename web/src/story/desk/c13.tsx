import markWhite from "../../assets/brand/mark-white.svg";
import { opens } from "../open";
import { TileWord } from "../TileWord";
import type { CardProps } from "../types";

// Card 13, ported from the design canvas.
export default function Card13({ v, m }: CardProps) {
  return (
    <>
      {" "}
      <section class={`slide in-iris ${v.c13}`} aria-label={`Your ${m.year} poster`} style="background: var(--c-night); color: #ffffff">
        {" "}
        <h2 class="k" style="position: absolute; left: 60px; width: 640px; top: 120px; margin: 0; font-size: 89px; line-height: .9">
          <span class="rm">
            <span style="--d: .6s">
              {`Your ${m.year},`}
            </span>
          </span>
          <span class="rm">
            <span style="--d: .7s">
              {"on one"}
            </span>
          </span>
          <span class="rm">
            <span style="--d: .8s; color: var(--c-light)">
              {"poster."}
            </span>
          </span>
        </h2>
        {" "}
        <p class="up" style="--d: 1s; position: absolute; left: 64px; width: 520px; top: 440px; font-size: 22px; line-height: 1.35; color: var(--c-ink-18)">
          {"Share the safe version with your team, or keep it for next December."}
        </p>
        {" "}
        {/* The poster comes in as the gift's walls fall; its tiles pop once the box is gone. */}
        <div class="tilt" style="--d: 2.6s; position: absolute; left: 780px; top: 96px; width: 580px; border-radius: 26px; background: var(--c-ink); padding: 10px; box-sizing: border-box; box-shadow: 0 30px 60px rgba(0,0,0,.45)">
          <div style="height: 34px; display: flex; align-items: center; gap: 8px; padding: 0 6px">
            <img src={markWhite} alt="Sovittu" style="width: 16px; height: 18px" />
            <span class="lab">
              {m.name}
            </span>
            <span class="lab" style="margin-left: auto; color: var(--c-light)">
              {`${m.year} in decisions`}
            </span>
          </div>
          {" "}
          <div style="margin-top: 8px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px">
            <div class="pop" {...opens(m.poster[0].open)} style="--d: 3.60s; grid-column: span 2; height: 150px; border-radius: 18px; background: var(--c-accent); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[0].label}
              </span>
              <span class="k" style="font-size: 95px">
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
              <TileWord text={m.poster[2].value} width={280} max={33} height={58} min={22} />
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[3].open)} style="--d: 3.86s; height: 104px; border-radius: 18px; background: var(--c-soft); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[3].label}
              </span>
              <span class="k" style="font-size: 33px">
                {m.poster[3].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[4].open)} style="--d: 3.94s; height: 104px; border-radius: 18px; background: var(--c-warn); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[4].label}
              </span>
              <span class="k" style="font-size: 46px">
                {m.poster[4].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[5].open)} style="--d: 4.02s; grid-column: span 2; height: 98px; border-radius: 18px; background: #ffffff; color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab" style="color: var(--c-dark-92)">
                {m.poster[5].label}
              </span>
              <span class="k" style="font-size: 26px; line-height: .95; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
                {m.poster[5].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[6].open)} style="--d: 4.10s; height: 96px; border-radius: 18px; background: var(--c-mid); color: #ffffff; padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[6].label}
              </span>
              <span class="k" style="font-size: 45px">
                {m.poster[6].value}
              </span>
            </div>
            {" "}
            <div class="pop" {...opens(m.poster[7].open)} style="--d: 4.18s; height: 96px; border-radius: 18px; background: var(--c-paper); color: var(--c-ink); padding: 12px 14px; box-sizing: border-box; display: flex; flex-direction: column; justify-content: space-between">
              <span class="lab">
                {m.poster[7].label}
              </span>
              <span class="k" style="font-size: 29px">
                {m.poster[7].value}
              </span>
            </div>
          </div>
        </div>
        {" "}
        {" "}
        <div class="up" style="--d: 3s; position: absolute; left: 64px; width: 460px; top: 580px; display: flex; flex-direction: column; gap: 12px; z-index: 9">
          <button class="btn" onClick={v.share} style="height: 56px; border: 0; border-radius: 28px; background: #ffffff; color: var(--c-ink); font-size: 16px">
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M8 10V2M4.5 5.5 8 2l3.5 3.5M3 9v4.5h10V9" />
            </svg>
            {v.shareLabel}
          </button>
          {" "}
          <div style="display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px">
            <button class="btn" onClick={v.sources} style="height: 50px; border: 1.5px solid rgba(255,255,255,.35); border-radius: 25px; background: transparent; color: #ffffff; font-size: 15px">
              {"See sources"}
            </button>
            {" "}
            <button class="btn" onClick={v.replay} style="height: 50px; border: 1.5px solid rgba(255,255,255,.35); border-radius: 25px; background: transparent; color: #ffffff; font-size: 15px">
              <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M2.5 8a5.5 5.5 0 1 0 1.6-3.9M2.5 2.5v3h3" />
              </svg>
              {"Watch again"}
            </button>
          </div>
        </div>
        {" "}
        <p class="up mono" style="--d: 3.1s; position: absolute; left: 64px; width: 460px; top: 790px; font-size: 13px; line-height: 1.5; color: var(--c-ink-30)">
          {m.counted}
        </p>
        {" "}
        {/* The gift. Lid ribbon, bow knot and box ribbon all share the box's centre line. */}
        <div aria-hidden="true" class="gx gx-gone" style="left: 870px; top: 265px; width: 400px; height: 330px">
          <div class="gx-in" style="position: absolute; inset: 0">
            <div class="gx-shake" style="position: absolute; inset: 0; transform-origin: 50% 100%">
              <div class="gx-L" style="position: absolute; left: 0; top: 40px; width: 200px; height: 290px; background: var(--c-accent); border: 3px solid var(--c-ink); box-sizing: border-box; box-shadow: inset 0 -40px 0 var(--c-mid); border-right: 0">
                <i style="position: absolute; right: 0; top: 0; bottom: 0; width: 24px; background: var(--c-paper); border-left: 3px solid var(--c-ink)" />
                <i style="position: absolute; left: 14px; top: 40px; width: 72px; height: 6px; border-radius: 3px; background: rgba(255,255,255,.55)" />
              </div>
              <div class="gx-R" style="position: absolute; left: 199px; top: 40px; width: 201px; height: 290px; background: var(--c-accent); border: 3px solid var(--c-ink); box-sizing: border-box; box-shadow: inset 0 -40px 0 var(--c-mid); border-left: 0">
                <i style="position: absolute; left: 0; top: 0; bottom: 0; width: 25px; background: var(--c-paper); border-right: 3px solid var(--c-ink)" />
              </div>
              <div class="gx-lid" style="position: absolute; left: -16px; top: 0; width: 432px; height: 66px; background: var(--c-accent); border: 3px solid var(--c-ink); border-radius: 6px; box-sizing: border-box; box-shadow: inset 0 -8px 0 var(--c-mid)">
                <i style="position: absolute; left: 186px; top: -3px; bottom: -3px; width: 48px; background: var(--c-paper); border-left: 3px solid var(--c-ink); border-right: 3px solid var(--c-ink)" />
                <i style="position: absolute; left: 16px; top: 10px; width: 88px; height: 6px; border-radius: 3px; background: rgba(255,255,255,.55)" />
                <svg width="200" height="104" viewBox="0 0 120 62" style="position: absolute; left: 113px; top: -88px; overflow: visible">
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
        <div aria-hidden="true" class="gx" style="left: 870px; top: 265px; width: 400px; height: 330px">
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 5px; border-radius: 2px; background: var(--c-accent); --x: -174px; --y: -313px; --r: -68deg; --cd: 1.57s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 8px; height: 5px; border-radius: 2px; background: var(--c-light); --x: 266px; --y: -301px; --r: -395deg; --cd: 1.53s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-soft); --x: -206px; --y: -210px; --r: -511deg; --cd: 1.65s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 10px; height: 6px; border-radius: 2px; background: #ffffff; --x: 241px; --y: -154px; --r: 354deg; --cd: 1.64s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 8px; height: 6px; border-radius: 2px; background: var(--c-paper); --x: 212px; --y: -200px; --r: 339deg; --cd: 1.57s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 5px; border-radius: 2px; background: var(--c-warn); --x: 280px; --y: -301px; --r: 168deg; --cd: 1.60s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 6px; border-radius: 2px; background: var(--c-accent); --x: 215px; --y: -392px; --r: -264deg; --cd: 1.51s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-light); --x: 165px; --y: -273px; --r: -173deg; --cd: 1.53s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 6px; border-radius: 2px; background: var(--c-soft); --x: -178px; --y: -253px; --r: 270deg; --cd: 1.62s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 5px; border-radius: 2px; background: #ffffff; --x: 56px; --y: -277px; --r: -142deg; --cd: 1.58s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 6px; border-radius: 2px; background: var(--c-paper); --x: -266px; --y: -246px; --r: 258deg; --cd: 1.40s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 8px; height: 5px; border-radius: 2px; background: var(--c-warn); --x: -54px; --y: -361px; --r: 479deg; --cd: 1.60s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 8px; height: 14px; border-radius: 2px; background: var(--c-accent); --x: 243px; --y: -301px; --r: 306deg; --cd: 1.58s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-light); --x: -179px; --y: -333px; --r: 227deg; --cd: 1.53s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 14px; border-radius: 2px; background: var(--c-soft); --x: 113px; --y: -370px; --r: -54deg; --cd: 1.58s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 12px; height: 14px; border-radius: 2px; background: #ffffff; --x: -208px; --y: -295px; --r: -461deg; --cd: 1.49s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 10px; height: 5px; border-radius: 2px; background: var(--c-paper); --x: 164px; --y: -222px; --r: -204deg; --cd: 1.60s" />
          <i class="gx-conf" style="left: 200px; top: 66px; width: 8px; height: 5px; border-radius: 2px; background: var(--c-warn); --x: 40px; --y: -370px; --r: 338deg; --cd: 1.56s" />
        </div>
      </section>
      {" "}
      <div class={`tx tx-i ${v.c13}`} aria-hidden="true">
        <i style="--d: 0.00s; background: var(--c-light)" />
        <i style="--d: 0.08s; background: var(--c-soft)" />
        <i style="--d: 0.16s; background: var(--c-accent)" />
      </div>
      {" "}
    </>
  );
}
