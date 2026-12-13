// Saves the cards of the story as PNGs, in one zip file or one PDF. The share screen at the end is left out.
//
// The cards are drawn again, out of view, from the safe copy of the report
// (see safe.ts): the numbers are real, the names are stand-ins. Each card is
// shown as it looks once its animations are done, then turned into an image.

import { toBlob } from "html-to-image";
import { render } from "preact";
import type { Report } from "../contract/report";
import { LAYOUTS, savedCards, type Layout } from "./layouts";
import { buildModel } from "./model";
import { safeReport } from "./safe";
import { saveBlob } from "./share";
import type { PlayerVals } from "./types";
import { makePdf } from "./pdf";
import { makeZip } from "./zip";

/**
 * What an animation can change. Their end values are written onto the element, so the image needs no animation.
 * No part of a shorthand such as "background": writing one part would wipe the rest when the shorthand uses a colour variable.
 */
const MOVING = [
  "opacity", "transform", "translate", "rotate", "scale", "clip-path", "filter", "visibility",
  "left", "top", "width", "height", "offset-distance", "stroke-dashoffset",
];

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Puts every animation at its end (looping ones where they are now) and holds it there without the animation. */
function settle(root: HTMLElement) {
  const moving = new Set<Element>();
  for (const a of root.getAnimations({ subtree: true })) {
    const t = a.effect?.getComputedTiming();
    if (t && t.iterations !== Infinity) a.finish();
    else a.pause();
    const el = (a.effect as KeyframeEffect | null)?.target;
    if (el) moving.add(el);
  }
  for (const el of moving) {
    const cs = getComputedStyle(el);
    const values = MOVING.map((p) => [p, cs.getPropertyValue(p)] as const);
    const style = (el as HTMLElement | SVGElement).style;
    for (const [p, v] of values) if (v) style.setProperty(p, v, "important");
    style.setProperty("animation", "none", "important");
    style.setProperty("transition", "none", "important");
  }
}

/**
 * The page's fonts, for the images. They are already inside the page as data, so their rules are copied
 * as they are. The library could find them itself, but that is slow: about 20 seconds before the first card.
 */
function fontCSS(): string {
  const out: string[] = [];
  for (const sheet of document.styleSheets) {
    let rules: CSSRuleList;
    try {
      rules = sheet.cssRules;
    } catch {
      continue;
    }
    for (const r of rules) if (r instanceof CSSFontFaceRule) out.push(r.cssText);
  }
  return out.join("\n");
}

/**
 * Draws each saved card from the safe report as a PNG, in either layout, whatever the screen.
 * onProgress is told how many cards are done before each new card starts.
 */
export async function makeCardImages(report: Report, layout: Layout, onProgress: (done: number, total: number) => void): Promise<File[]> {
  const m = buildModel(safeReport(report));
  const { W, H, cls } = LAYOUTS[layout];
  const cards = savedCards(m).map((i) => LAYOUTS[layout].cards[i]);

  const v = { mq: m.mq, festive: false, shareLabel: "Share safe version", tryLabel: "Copy the review command", tryCommand: "sovittu review", tried: "" } as PlayerVals;
  for (let i = 0; i < LAYOUTS[layout].cards.length; i++) v[`c${i}`] = "is-cur";
  const none = () => {};
  Object.assign(v, { share: none, sources: none, replay: none, tryIt: none, skipAd: none });

  // Out of view, but laid out at full size, so the image is as sharp as the stage.
  const host = document.createElement("div");
  host.setAttribute("aria-hidden", "true");
  host.style.cssText = `position: fixed; left: -${W * 2}px; top: 0; width: ${W}px; height: ${H}px; pointer-events: none`;
  document.body.append(host);

  const files: File[] = [];
  const fontEmbedCSS = fontCSS();
  try {
    for (let i = 0; i < cards.length; i++) {
      onProgress(i, cards.length);
      const Card = cards[i];
      render(
        <div class={`${cls} player${layout === "desk" ? " desk" : ""}`}>
          <div class="st" style={`position: relative; width: ${W}px; height: ${H}px; background: var(--c-ink); color: #ffffff; overflow: hidden`}>
            <Card v={v} m={m} />
          </div>
        </div>,
        host,
      );
      // A short pause lets the card lay out. A timer, not an animation frame: frames stop while the tab is in the background.
      await wait(60);
      const stage = host.querySelector<HTMLElement>(".st")!;
      // Wait for pictures still loading. decode() can hang on a picture drawn out of view, so it gets a time limit.
      await Promise.all(
        [...stage.querySelectorAll("img")].filter((img) => !img.complete).map((img) => Promise.race([img.decode().catch(() => undefined), wait(1000)])),
      );
      settle(stage);
      const blob = await toBlob(stage, { width: W, height: H, pixelRatio: 2, fontEmbedCSS, cacheBust: false });
      if (!blob) throw new Error("Couldn’t make an image of a card.");
      files.push(new File([blob], `sovittu-${m.year}-${layout === "desk" ? "wide" : "tall"}-${String(i + 1).padStart(2, "0")}.png`, { type: "image/png" }));
    }
  } finally {
    render(null, host);
    host.remove();
  }
  return files;
}

/** Saves the card images as one zip download. Resolves to the zip's name. */
export async function saveCardsZip(files: File[]): Promise<string> {
  const name = files[0].name.replace(/-\d+\.png$/, ".zip");
  saveBlob(await makeZip(files.map((f) => ({ name: f.name, blob: f }))), name);
  return name;
}

/** Saves the card images as one PDF, a card per page, each page the card's size. Resolves to the PDF's name. */
export async function saveCardsPdf(files: File[]): Promise<string> {
  const pages = await Promise.all(
    files.map(async (f) => {
      const bitmap = await createImageBitmap(f);
      const canvas = document.createElement("canvas");
      canvas.width = bitmap.width;
      canvas.height = bitmap.height;
      canvas.getContext("2d")!.drawImage(bitmap, 0, 0);
      const jpeg = await new Promise<Blob | null>((r) => canvas.toBlob(r, "image/jpeg", 0.92));
      if (!jpeg) throw new Error("Couldn’t make the PDF.");
      // Images are drawn at twice the stage size, so a page is the stage size in points.
      return { jpeg: new Uint8Array(await jpeg.arrayBuffer()), width: bitmap.width, height: bitmap.height, pageWidth: bitmap.width / 2, pageHeight: bitmap.height / 2 };
    }),
  );
  const name = files[0].name.replace(/-\d+\.png$/, ".pdf");
  saveBlob(makePdf(pages), name);
  return name;
}

/**
 * True on a phone or tablet that can hand several images to its share sheet, so they can go to Photos.
 * A laptop browser may share files too, but there a zip download is what people expect.
 */
export function canShareCards(): boolean {
  try {
    if (!matchMedia("(pointer: coarse)").matches || typeof navigator.canShare !== "function") return false;
    const png = () => new File([new Blob()], "x.png", { type: "image/png" });
    return navigator.canShare({ files: [png(), png()] });
  } catch {
    return false;
  }
}
