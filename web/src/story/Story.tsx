import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "preact/hooks";
import type { Report } from "../contract/report";
import { buildModel } from "./model";
import { copyText } from "./share";
import { Lists } from "./detail/Lists";
import { Records } from "./detail/Records";
import { Share } from "./detail/Share";
import { makeCardImages } from "./cardImages";
import { ColourDots } from "./ColourDots";
import { cardSources, detailSources, type CardSources } from "./sources";
import type { PlayerVals } from "./types";
import { LAYOUTS, shownCards, type Layout } from "./layouts";
import { Nothing } from "./Nothing";
import "./story.css";
import "./desk.css";
import "./player.css";

/** Wide, landscape windows get the desktop board. `?view=phone|desk` forces one. */
function pickLayout(forced: string | null): Layout {
  if (forced === "phone" || forced === "desk") return forced;
  return window.innerWidth >= 900 && window.innerWidth >= window.innerHeight ? "desk" : "phone";
}
/** The size of the box that clips the stage: one screen pixel inside the stage's own edge. A stage that ends
    part-way across a pixel lets whatever lies under a card show there, as a thin coloured line. */
function clipSize(css: number): string {
  const dpr = window.devicePixelRatio;
  return `${Math.floor(css * dpr - 1) / dpr}px`;
}
/** Seconds each card stays up when playing. Dense cards get longer. */
const DUR = [5, 7, 7, 7, 9, 8, 8, 8, 9, 9, 9, 9, 9, 0];
/** Cards with a light background: the player controls switch to dark ink on these. */
const LIGHT = new Set([1, 4, 5, 7, 9, 11]);
/** Light cards whose bottom edge is dark (card 07's lower half), so the bottom controls keep light ink. */
const DARK_FOOT = new Set([7]);
const REVIEW_COMMAND = "sovittu review";

function params() {
  const q = new URLSearchParams(location.search);
  const card = Math.max(0, parseInt(q.get("card") ?? "0", 10) || 0);
  return { card, autoplay: q.get("autoplay") === "1", festive: q.get("festive"), view: q.get("view") };
}

/** The box over the story: the current card's sources, one item's details, or the share image. */
type BoxState = { kind: "sources" } | { kind: "share" } | { kind: "detail"; s: CardSources } | null;

/**
 * The year-in-decisions story: 14 cards. Items on a card open their details.
 * Arrow keys move on both layouts; the desktop board adds back and next buttons,
 * and the phone story moves on a tap on an empty spot or a swipe.
 */
export function Story({ report }: { report: Report }) {
  const m = useMemo(() => buildModel(report), [report]);
  const start = useMemo(params, []);
  const festive = start.festive === null ? report.generatedAt.slice(5, 7) === "12" : start.festive !== "0";
  const coarse = useMemo(() => window.matchMedia?.("(pointer: coarse)").matches ?? false, []);

  // Cards with nothing to show are left out; with no decisions at all, one screen stands in for the cards.
  const shown = useMemo(() => (m.empty ? [0] : shownCards(m)), [m]);
  const end = shown[shown.length - 1];
  const [cur, setCur] = useState(() => shown.find((i) => i >= start.card) ?? end);
  const [prev, setPrev] = useState(-1);
  const [origin, setOrigin] = useState({ ox: "50%", oy: "50%" });
  const [tried, setTried] = useState<"" | "ok" | "fail">("");
  const [scale, setScale] = useState(1);
  const [layout, setLayout] = useState<Layout>(() => pickLayout(start.view));
  const [playing, setPlaying] = useState(start.autoplay);
  const [run, setRun] = useState(0);
  const [holding, setHolding] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [moves, setMoves] = useState(0);
  const [box, setBox] = useState<BoxState>(null);
  const [picking, setPicking] = useState(false); // the colour dots are open
  const root = useRef<HTMLDivElement>(null);
  const clearPrev = useRef<number | undefined>(undefined);
  const holdTimer = useRef<number | undefined>(undefined);
  const held = useRef(false);
  const press = useRef<{ x: number; y: number; touch: boolean } | null>(null);
  const swiped = useRef(false);

  const sources = useMemo(() => cardSources(cur, report, m), [cur, report, m]);
  const paused = holding || hidden || picking || box !== null;

  const { cards: CARDS, W, H, cls } = LAYOUTS[layout];
  const desk = layout === "desk";

  // Pick the design for the window, then fit its fixed stage into it.
  useLayoutEffect(() => {
    const fitStage = () => {
      const next = pickLayout(start.view);
      const L = LAYOUTS[next];
      setLayout(next);
      setScale(Math.min(window.innerWidth / L.W, window.innerHeight / L.H));
    };
    fitStage();
    window.addEventListener("resize", fitStage);
    return () => window.removeEventListener("resize", fitStage);
  }, []);

  useEffect(() => {
    root.current?.focus({ preventScroll: true });
    const onVis = () => setHidden(document.hidden);
    document.addEventListener("visibilitychange", onVis);
    return () => {
      document.removeEventListener("visibilitychange", onVis);
      clearTimeout(clearPrev.current);
      clearTimeout(holdTimer.current);
    };
  }, []);

  function go(i: number, ox = "50%", oy = "50%", byUser = true) {
    if (!shown.includes(i) || i === cur) return;
    // Focus on an item of the card that is leaving would be lost with it.
    if ((document.activeElement as Element | null)?.closest?.(".slide")) root.current?.focus({ preventScroll: true });
    clearTimeout(clearPrev.current);
    setPrev(cur);
    setCur(i);
    setOrigin({ ox, oy });
    setTried("");
    setPicking(false);
    if (byUser) setMoves((k) => k + 1);
    if (i === end) setPlaying(false);
    clearPrev.current = window.setTimeout(() => setPrev(-1), 1000);
  }

  /** Moves `d` shown cards on (1) or back (-1). */
  function step(d: number, ox?: string, oy?: string, byUser = true) {
    const i = shown[shown.indexOf(cur) + d];
    if (i !== undefined) go(i, ox, oy, byUser);
  }

  function togglePlay() {
    if (!playing && cur === end) return;
    setPlaying(!playing);
    setRun((k) => k + 1);
  }

  // Press and hold anywhere on the card to pause.
  function holdStart() {
    held.current = false;
    clearTimeout(holdTimer.current);
    holdTimer.current = window.setTimeout(() => {
      held.current = true;
      setHolding(true);
    }, 260);
  }
  function holdEnd() {
    clearTimeout(holdTimer.current);
    setHolding(false);
  }

  function onPress(e: PointerEvent) {
    if (!e.isPrimary || picking || (e.target as Element).closest(".ctl")) return;
    press.current = { x: e.clientX, y: e.clientY, touch: e.pointerType !== "mouse" };
    swiped.current = false;
    holdStart();
  }
  function onDrag(e: PointerEvent) {
    const p = press.current;
    // A finger on the move is a swipe, not a hold.
    if (p && Math.hypot(e.clientX - p.x, e.clientY - p.y) > 10) clearTimeout(holdTimer.current);
  }
  function onRelease(e: PointerEvent) {
    holdEnd();
    const p = press.current;
    press.current = null;
    if (!p?.touch) return;
    const dx = e.clientX - p.x;
    const dy = e.clientY - p.y;
    // A sideways swipe: to the left for the next card, to the right for the one before.
    if (Math.abs(dx) > 40 && Math.abs(dx) > 1.5 * Math.abs(dy)) {
      swiped.current = true;
      if (dx < 0) step(1, "84%", "52%");
      else step(-1, "16%", "52%");
    }
  }
  function onCancel() {
    press.current = null;
    holdEnd();
  }

  /** A "card:" key moves to that card; any other key opens its details. */
  function openItem(key: string) {
    if (key.startsWith("card:")) return go(Number(key.slice(5)), "50%", "50%");
    const s = detailSources(key, report);
    if (!s) return;
    setPicking(false);
    setBox({ kind: "detail", s });
  }

  function onStageClick(e: MouseEvent) {
    if (held.current || swiped.current) {
      held.current = false;
      swiped.current = false;
      return;
    }
    const t = e.target as Element;
    if (t.closest(".colour-pop, .colour")) return;
    // While the dots are open, a click elsewhere only closes them.
    if (picking) return setPicking(false);
    const item = t.closest<HTMLElement>("[data-open]");
    if (item && !item.closest(".is-prev")) return openItem(item.dataset.open!);
    // Buttons handle their own clicks. On the desktop board an empty spot does nothing.
    if (t.closest("button, a") || desk || !root.current) return;
    // Phone: a tap on the left part goes back, anywhere else goes on.
    const r = root.current.getBoundingClientRect();
    const fx = (e.clientX - r.left) / r.width;
    const ox = (fx * 100).toFixed(1) + "%";
    const oy = (((e.clientY - r.top) / r.height) * 100).toFixed(1) + "%";
    step(cur === 0 || fx >= 0.3 ? 1 : -1, ox, oy);
  }

  // Keys work wherever focus is, so moving on never depends on what was clicked last.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (box || e.altKey || e.ctrlKey || e.metaKey) return;
      const t = e.target instanceof Element ? e.target : null;
      if (picking && e.key === "Escape") {
        e.preventDefault();
        if (t?.closest(".colour-pop")) root.current?.querySelector<HTMLElement>(".ctl .colour")?.focus();
        return setPicking(false);
      }
      // Inside the dots, the arrow keys choose a colour; they do not move the story.
      if (t?.closest(".colour-pop")) return;
      const item = t?.closest<HTMLElement>("[data-open]");
      if (item && (e.key === "Enter" || e.key === " ")) {
        e.preventDefault();
        openItem(item.dataset.open!);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        step(1, "84%", "52%");
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        step(-1, "16%", "52%");
      } else if (e.key === " " && (t === root.current || t === document.body)) {
        e.preventDefault();
        togglePlay();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  // A press beside the story closes the dots too.
  useEffect(() => {
    if (!picking) return;
    const onDown = (e: PointerEvent) => {
      if (!root.current?.contains(e.target as Node)) setPicking(false);
    };
    document.addEventListener("pointerdown", onDown);
    return () => document.removeEventListener("pointerdown", onDown);
  }, [picking]);

  const v = { mq: m.mq + (festive ? "happy holidays / " : ""), festive } as PlayerVals;
  for (let i = 0; i < CARDS.length; i++) v[`c${i}`] = i === cur ? "is-cur" : "is-prev";
  Object.assign(v, {
    shareLabel: "Share safe version",
    tryLabel: tried === "ok" ? "Command copied" : tried === "fail" ? `Couldn’t copy. Run: ${REVIEW_COMMAND}` : "Copy the review command",
    tryCommand: REVIEW_COMMAND,
    tried,
    share: () => setBox({ kind: "share" }),
    sources: () => setBox({ kind: "sources" }),
    tryIt: () => void copyText(REVIEW_COMMAND).then((ok) => setTried(ok ? "ok" : "fail")),
    skipAd: () => go(end, "50%", "85%"),
    replay: () => go(0, "50%", "50%"),
  });

  const last = cur === end;
  const pos = shown.indexOf(cur);
  const light = LIGHT.has(cur) ? " light" : "";
  const footLight = LIGHT.has(cur) && !DARK_FOOT.has(cur) ? " light" : "";
  const opened = box?.kind === "sources" ? sources : box?.kind === "detail" ? box.s : null;
  const close = () => setBox(null);

  return (
    <>
      <div class={`${cls} player${desk ? " desk" : ""}`} style={{ position: "fixed", inset: "0", display: "grid", placeItems: "center", background: "var(--c-ink)", overflow: "clip" }}>
        {/* Sizes need "px": Preact 11 no longer adds it to plain numbers. */}
        <div style={{ width: clipSize(W * scale), height: clipSize(H * scale), overflow: "clip" }}>
          <div
            ref={root}
            class="st"
            tabIndex={0}
            onClick={onStageClick}
            onPointerDown={onPress}
            onPointerMove={onDrag}
            onPointerUp={onRelease}
            onPointerCancel={onCancel}
            aria-label={`${m.name} ${m.year} in decisions, a story in ${shown.length} ${shown.length === 1 ? "card" : "cards"}. Arrow keys move between cards, Space plays or pauses, and Tab reaches the items you can open.`}
            style={`width: ${W}px; height: ${H}px; transform: scale(${scale}); transform-origin: 0 0; background: var(--c-ink); color: #ffffff; --ox: ${origin.ox}; --oy: ${origin.oy}`}
          >
            {m.empty ? <Nothing m={m} channels={report.input.channels.length} desk={desk} /> : CARDS.map((Card, i) => (i === cur || i === prev ? <Card key={i} v={v} m={m} /> : null))}

            {/* Progress: one quiet, unbroken line along the very top edge. It is full up to the current card;
                the current card's share fills while the story plays, or shows full when it is paused. */}
            {!m.empty && (
              <div class={`prog${light}`} aria-hidden="true">
              <span class="done" style={`width: ${((pos + (playing ? 0 : 1)) / shown.length) * 100}%`} />
              {playing && (
                <i key={`${cur}-${run}`} class={paused ? "paused" : undefined} style={`left: ${(pos / shown.length) * 100}%; width: ${100 / shown.length}%; --dur: ${DUR[cur]}s`} />
              )}
            </div>
            )}

            {/* Colour sits alone in the top corner; moving and sources sit along the bottom. */}
            <div class={`ctl ctl-top${light}`}>
              <button type="button" class="icon colour" aria-label="Change colour" title="Colour" aria-expanded={picking} onClick={() => setPicking(!picking)}>
                <span aria-hidden="true" />
              </button>
              {picking && (
                <div class="colour-pop">
                  <ColourDots />
                </div>
              )}
            </div>
            <div class={`ctl ctl-bot${footLight}`}>
              <div class="ctl-c" style={m.empty ? "visibility: hidden" : undefined}>
                {desk && (
                  <button type="button" class="icon" aria-label="Previous card" title="Previous card (←)" disabled={cur === 0} onClick={() => step(-1, "16%", "52%")}>
                    <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
                      <path d="M7.5 2.2 3.7 6l3.8 3.8" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
                    </svg>
                  </button>
                )}
                {!last && (
                  <button type="button" class="icon play" aria-label={playing ? "Pause" : "Play"} title={playing ? "Pause (Space)" : "Play (Space)"} onClick={togglePlay}>
                    {playing && (
                      <svg key={`${cur}-${run}`} class="timer" viewBox="0 0 28 28" aria-hidden="true">
                        <circle
                          class={`timer-fill${paused ? " paused" : ""}`}
                          cx="14"
                          cy="14"
                          r="12.5"
                          pathLength={100}
                          style={{ "--dur": `${DUR[cur]}s` }}
                          onAnimationEnd={() => step(1, "84%", "52%", false)}
                        />
                      </svg>
                    )}
                    {playing ? (
                      <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
                        <path d="M3.5 2v8M8.5 2v8" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
                      </svg>
                    ) : (
                      <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
                        <path d="M3 1.8v8.4L10 6z" fill="currentColor" />
                      </svg>
                    )}
                  </button>
                )}
                {desk && (
                  <button type="button" class="icon" aria-label="Next card" title="Next card (→)" disabled={last} onClick={() => step(1, "84%", "52%")}>
                    <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
                      <path d="M4.5 2.2 8.3 6 4.5 9.8" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
                    </svg>
                  </button>
                )}
                {!last && (
                  <button type="button" class="icon" onClick={() => go(end, "50%", "50%")} aria-label="Skip to the end" title="Skip to the end">
                    <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
                      <path d="M1.5 1.8v8.4L7.5 6z" fill="currentColor" />
                      <path d="M9.6 2v8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
                    </svg>
                  </button>
                )}
              </div>
              <div class="ctl-r">
                {(!last || m.empty) && sources && (
                  <button type="button" class={desk ? undefined : "icon"} aria-label="Sources" title="Sources" onClick={() => setBox({ kind: "sources" })}>
                    <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
                      <path d="M4.6 2.8h6M4.6 6h6M4.6 9.2h6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
                      <path d="M1.5 2.8h.01M1.5 6h.01M1.5 9.2h.01" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
                    </svg>
                    {desk && "Sources"}
                  </button>
                )}
              </div>
            </div>

            {cur >= 1 && cur <= 2 && moves < 3 && !playing && !box && !picking && (
              <div key={cur} class="hint" aria-hidden="true">
                {coarse ? "Swipe for next, or tap an item to open it" : "Press → for next, or click an item to open it"}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Outside the player, so the cards' styles do not reach into the box. */}
      {box?.kind === "share" && <Share card={cur} m={m} onClose={close} layout={layout} makeCards={(format, onProgress) => makeCardImages(report, format, onProgress)} />}
      {opened &&
        (opened.groups.some((g) => g.items.some((i) => i.entry)) ? (
          <Records card={cur} sources={opened} report={report} onClose={close} />
        ) : (
          <Lists
            card={cur}
            sources={opened}
            onClose={close}
            onGo={(card) => {
              close();
              go(card);
            }}
          />
        ))}
    </>
  );
}
