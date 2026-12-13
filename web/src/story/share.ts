import markWhite from "../assets/brand/mark-white.svg";
import type { StoryModel } from "./model";

/**
 * The share image: the poster's eight numbers and nothing else.
 * No workspace name, no decisions, no channels, no people.
 * Drawn on a canvas, so it works offline and needs no network.
 */

const SIZE = 1080;
const PAD = 64;
const GAP = 16;

/** Tile colours by name, in poster order. Same as card 13. */
const TILES = [
  { bg: "accent", fg: "ink", span: 2 },
  { bg: "dark", fg: "#ffffff", span: 1 },
  { bg: "light", fg: "ink", span: 1 },
  { bg: "soft", fg: "ink", span: 1 },
  { bg: "warn", fg: "ink", span: 1 },
  { bg: "#ffffff", fg: "ink", span: 2 },
  { bg: "mid", fg: "#ffffff", span: 1 },
  { bg: "paper", fg: "ink", span: 1 },
];

/** A canvas cannot read CSS variables itself, so the colour is looked up on the page. */
function colourOf(name: string): string {
  if (name.startsWith("#")) return name;
  return getComputedStyle(document.documentElement).getPropertyValue(`--c-${name}`).trim();
}
// With the gaps and the header, these end the last tiles one PAD above the bottom edge.
const ROWS = [220, 154, 154, 138, 154];

/** The fonts of the set on the page, as lists a canvas can use. */
const fontOf = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(`--font-${name}`).trim();
const monoFont = () => `${fontOf("geist-mono")}, ui-monospace, monospace`;
const displayFont = () => `${fontOf("archivo")}, ${fontOf("geist")}, system-ui, sans-serif`;

export const shareFileName = (m: StoryModel) => `sovittu-${m.year}.png`;

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("image failed to load"));
    img.src = src;
  });
}

type Ctx = CanvasRenderingContext2D & { letterSpacing?: string };

function roundRect(ctx: Ctx, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  if (ctx.roundRect) ctx.roundRect(x, y, w, h, r);
  else ctx.rect(x, y, w, h);
  ctx.fill();
}

/** Largest font size, from `max` down, at which `text` fits in `width`. */
function fitFont(ctx: Ctx, text: string, width: number, max: number, display: string, weight = 900): number {
  for (let size = max; size > 18; size -= 2) {
    ctx.font = `${weight} ${size}px ${display}`;
    if (ctx.measureText(text).width <= width) return size;
  }
  return 18;
}

export async function drawPoster(canvas: HTMLCanvasElement, m: StoryModel): Promise<void> {
  const ctx = canvas.getContext("2d") as Ctx | null;
  if (!ctx) throw new Error("Canvas is not available in this browser.");
  const mono = monoFont();
  const display = displayFont();
  await Promise.all([
    document.fonts.load(`900 96px ${display}`),
    document.fonts.load(`600 20px ${mono}`),
  ]).catch(() => undefined);
  const mark = await loadImage(markWhite).catch(() => null);
  canvas.width = SIZE;
  canvas.height = SIZE;

  ctx.fillStyle = colourOf("night");
  ctx.fillRect(0, 0, SIZE, SIZE);

  // Header: mark and the year.
  if (mark) ctx.drawImage(mark, PAD, PAD - 4, 40, 44);
  ctx.fillStyle = "#ffffff";
  ctx.textBaseline = "middle";
  ctx.letterSpacing = "3px";
  ctx.font = `600 22px ${mono}`;
  ctx.fillText("SOVITTU", PAD + 56, PAD + 18);
  ctx.textAlign = "right";
  ctx.fillText(`OUR ${m.year} IN DECISIONS`, SIZE - PAD, PAD + 18);
  ctx.textAlign = "left";

  // Tiles.
  const colW = (SIZE - PAD * 2 - GAP) / 2;
  let y = PAD + 68;
  let t = 0;
  for (const h of ROWS) {
    let x = PAD;
    while (x < SIZE - PAD && t < TILES.length) {
      const tile = TILES[t];
      const stat = m.poster[t];
      const w = tile.span === 2 ? colW * 2 + GAP : colW;
      ctx.fillStyle = colourOf(tile.bg);
      roundRect(ctx, x, y, w, h, 28);
      if (stat) {
        ctx.fillStyle = colourOf(tile.fg);
        ctx.textBaseline = "top";
        ctx.letterSpacing = "2.6px";
        ctx.font = `600 19px ${mono}`;
        ctx.fillText(stat.label.toUpperCase(), x + 26, y + 24);
        ctx.textBaseline = "alphabetic";
        ctx.letterSpacing = "-1px";
        const max = t === 0 ? 150 : t === 5 ? 58 : 84;
        const size = fitFont(ctx, stat.value, w - 52, max, display);
        ctx.font = `900 ${size}px ${display}`;
        ctx.fillText(stat.value, x + 24, y + h - 24);
      }
      x += w + GAP;
      t += 1;
    }
    y += h + GAP;
  }
}

function toBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("Couldn’t make the image."))), "image/png"));
}

/** Downloads the canvas as a PNG. */
export async function savePng(canvas: HTMLCanvasElement, fileName: string): Promise<void> {
  saveBlob(await toBlob(canvas), fileName);
}

/** Downloads a file made in the browser. */
export function saveBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

/** True when this browser can hand an image to the system share sheet. */
export function canShareFiles(): boolean {
  try {
    return typeof navigator.canShare === "function" && navigator.canShare({ files: [new File([new Blob()], "x.png", { type: "image/png" })] });
  } catch {
    return false;
  }
}

/** True when this browser can put an image on the clipboard. */
export function canCopyImage(): boolean {
  return typeof ClipboardItem !== "undefined" && typeof navigator.clipboard?.write === "function";
}

/** Puts the canvas on the clipboard as a PNG, ready to paste into a post.
 *  The image is passed as a promise, so Safari still counts it as part of the click. */
export async function copyPng(canvas: HTMLCanvasElement): Promise<void> {
  await navigator.clipboard.write([new ClipboardItem({ "image/png": toBlob(canvas) })]);
}

/** Opens the system share sheet. Resolves false when the person closes it. */
export async function sharePng(canvas: HTMLCanvasElement, fileName: string, title: string): Promise<boolean> {
  const file = new File([await toBlob(canvas)], fileName, { type: "image/png" });
  try {
    await navigator.share({ files: [file], title });
    return true;
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") return false;
    throw e;
  }
}

/** Copies text. Falls back to a hidden text area where the clipboard API is blocked. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.cssText = "position:fixed;top:0;left:0;opacity:0";
    document.body.append(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {
      ok = false;
    }
    ta.remove();
    return ok;
  }
}
