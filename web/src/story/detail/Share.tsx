import { useEffect, useRef, useState } from "preact/hooks";
import { canShareCards, saveCardsPdf, saveCardsZip } from "../cardImages";
import { ColourDots } from "../ColourDots";
import { currentColour } from "../colours";
import { LAYOUTS, savedCards, type Layout } from "../layouts";
import type { StoryModel } from "../model";
import { canCopyImage, canShareFiles, copyPng, drawPoster, savePng, shareFileName, sharePng } from "../share";
import { Dialog } from "./Dialog";

type Status = { kind: "idle" | "done" | "error"; text?: string };
type CardsStatus = Status | { kind: "making"; done: number };

const FORMATS: { id: Layout; name: string; use: string }[] = [
  { id: "desk", name: "Wide", use: "Slides and laptops" },
  { id: "phone", name: "Tall", use: "Phones and stories" },
];

/** The pixel size of a saved card. Images are drawn at twice the stage size. */
const pixels = (id: Layout) => `${LAYOUTS[id].W * 2}×${LAYOUTS[id].H * 2}`;

/**
 * Two ways to share, side by side: the poster, and every card as an image.
 * Both are shown before anything is saved, so the person sees what leaves.
 */
export function Share({
  card,
  m,
  layout,
  onClose,
  makeCards,
}: {
  card: number;
  m: StoryModel;
  /** The layout on screen. The card images start in it, but either can be picked. */
  layout: Layout;
  onClose: () => void;
  /** Draws every card as an image, with stand-ins for channels, links, quotes and the workspace. */
  makeCards: (layout: Layout, onProgress: (done: number, total: number) => void) => Promise<File[]>;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [ready, setReady] = useState(false);
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const [colour, setColour] = useState(currentColour);
  const [format, setFormat] = useState<Layout>(layout);
  const [cards, setCards] = useState<CardsStatus>({ kind: "idle" });
  // Images already made, per format, so a second press shares or saves at once.
  const made = useRef<Partial<Record<Layout, File[]>>>({});
  const share = canShareFiles();
  const copy = canCopyImage();
  const shareCards = canShareCards();
  const file = shareFileName(m);
  const busy = cards.kind === "making";
  const SAVED = savedCards(m).length;

  useEffect(() => {
    if (!canvas.current) return;
    drawPoster(canvas.current, m)
      .then(() => setReady(true))
      .catch((e: Error) => setStatus({ kind: "error", text: e.message }));
  }, [m, colour]);

  // The colour changes the cards too, so images made before it are stale.
  useEffect(() => {
    made.current = {};
  }, [colour]);

  // Making the image takes a moment. The buttons and the message stay as they are
  // meanwhile (greying them out made the dialog flicker); a second press is ignored.
  const working = useRef(false);
  async function runPoster(action: "save" | "share" | "copy") {
    if (!canvas.current || working.current) return;
    working.current = true;
    try {
      if (action === "copy") {
        // The browser's own error here is technical, so say what to do instead.
        const copied = await copyPng(canvas.current).then(() => true, () => false);
        setStatus(copied ? { kind: "done", text: "Copied. Paste it into your post." } : { kind: "error", text: "Couldn’t copy the image. Use Save image instead." });
      } else if (action === "save") {
        await savePng(canvas.current, file);
        setStatus({ kind: "done", text: `Saved ${file} to your downloads.` });
      } else {
        const done = await sharePng(canvas.current, file, `Our ${m.year} in decisions`);
        setStatus(done ? { kind: "done", text: "Shared." } : { kind: "idle" });
      }
    } catch (e) {
      setStatus({ kind: "error", text: (e as Error).message || "Something went wrong." });
    } finally {
      working.current = false;
    }
  }

  async function runCards(as: "images" | "pdf" = "images") {
    try {
      let files = made.current[format];
      if (!files) {
        setCards({ kind: "making", done: 0 });
        files = await makeCards(format, (done) => setCards({ kind: "making", done }));
        made.current[format] = files;
      }
      if (as === "pdf") {
        const name = await saveCardsPdf(files);
        setCards({ kind: "done", text: `Saved ${name} to your downloads.` });
        return;
      }
      if (!shareCards) {
        const name = await saveCardsZip(files);
        setCards({ kind: "done", text: `Saved ${name} to your downloads.` });
        return;
      }
      try {
        await navigator.share({ files, title: `Our ${m.year} in decisions` });
        setCards({ kind: "done", text: "Shared." });
      } catch (e) {
        const name = e instanceof DOMException ? e.name : "";
        if (name === "AbortError") setCards({ kind: "idle" });
        // Making the images took too long for the browser to count the tap. The next tap shares at once.
        else if (name === "NotAllowedError") setCards({ kind: "done", text: "The images are ready. Tap again to share them." });
        else throw e;
      }
    } catch (e) {
      setCards({ kind: "error", text: (e as Error).message || "Something went wrong." });
    }
  }

  const verb = shareCards ? "Share" : "Save";
  return (
    <Dialog card={card} label="Share your year" size="wide" onClose={onClose}>
      <div class="dt-cols">
        <div class="dt-read">
          <div class="dt-share">
            <section class="dt-panel sh-poster" aria-labelledby="sh-poster">
              <header>
                <h2 id="sh-poster">Poster</h2>
                <p>Your year on one square image: eight numbers and your top scope. No messages, no channels.</p>
              </header>
              <canvas ref={canvas} role="img" aria-label={`Poster: ${m.poster.map((p) => `${p.label} ${p.value}`).join(", ")}`} />
              <ColourDots onPick={setColour} />
              <div class="dt-actions">
                {share && (
                  <button type="button" class="dt-btn primary" disabled={!ready} onClick={() => runPoster("share")}>
                    Share image
                  </button>
                )}
                {copy && (
                  <button type="button" class="dt-btn" disabled={!ready} onClick={() => runPoster("copy")}>
                    Copy image
                  </button>
                )}
                <button type="button" class={`dt-btn ${share ? "" : "primary"}`} disabled={!ready} onClick={() => runPoster("save")}>
                  Save image
                </button>
              </div>
              <p class={`dt-status ${status.kind}`} role="status">
                {status.text ?? ""}
              </p>
            </section>

            <section class="dt-panel sh-cards" aria-labelledby="sh-cards">
              <header>
                <h2 id="sh-cards">Every card</h2>
                <p>All {SAVED} cards as images, the way they look in the story.</p>
              </header>

              <fieldset class="sh-formats" disabled={busy}>
                <legend>Format</legend>
                {FORMATS.map((f) => (
                  <label key={f.id} class={`sh-format ${f.id}`}>
                    <input type="radio" name="sh-format" checked={format === f.id} onChange={() => setFormat(f.id)} />
                    <i aria-hidden="true" />
                    <b>{f.name}</b>
                    <span>{f.use}</span>
                    <small>{pixels(f.id)}</small>
                  </label>
                ))}
              </fieldset>

              <dl class="sh-what">
                <div>
                  <dt>Shows</dt>
                  <dd>Decisions, scopes and every number</dd>
                </div>
                <div>
                  <dt>Hidden</dt>
                  <dd>Channels, links, quotes and the workspace name, swapped for stand-ins</dd>
                </div>
              </dl>

              {/* One row of buttons, on the same line as the poster's buttons. */}
              <div class="dt-actions sh-go-row">
              <button
                type="button"
                class="dt-btn primary sh-go"
                disabled={busy}
                style={busy ? { "--p": `${(cards.done / SAVED) * 100}%` } : undefined}
                onClick={() => runCards()}
              >
                {busy ? `Card ${cards.done + 1} of ${SAVED}` : `${verb} ${SAVED} cards`}
              </button>
              <button type="button" class="dt-btn sh-pdf" disabled={busy} onClick={() => runCards("pdf")}>
                Save as PDF
              </button>
              </div>
              <p class={`dt-status ${cards.kind}`} role="status">
                {"text" in cards ? (cards.text ?? "") : ""}
              </p>
            </section>
          </div>
        </div>
      </div>
    </Dialog>
  );
}
