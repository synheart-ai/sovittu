import type { ComponentChildren } from "preact";
import { useEffect, useRef } from "preact/hooks";
import "./dialog.css";

// What the box borrows from the card it was opened on: number, name and colour.
// It is always bright, so the ink, navy and deep cards lend the story's sky blue.
const SKY = "var(--c-soft)";
export interface Face {
  no: string;
  name: string;
  bg: string;
  dark?: boolean;
}
const FACES: Face[] = [
  { no: "00", name: "Your year", bg: SKY },
  { no: "01", name: "You decided", bg: "var(--c-accent)" },
  { no: "02", name: "Your rhythm", bg: SKY },
  { no: "03", name: "What you decided about", bg: SKY },
  { no: "04", name: "Evidence it happened", bg: "var(--c-light)" },
  { no: "05", name: "Clearest trail", bg: SKY },
  { no: "06", name: "On repeat", bg: "var(--c-mid)", dark: true },
  { no: "07", name: "Biggest possible clash", bg: "var(--c-accent)" },
  { no: "08", name: "Possible clashes", bg: SKY },
  { no: "09", name: "Still open", bg: "var(--c-warn)" },
  { no: "10", name: "Commitments", bg: SKY },
  { no: "11", name: "Three to settle", bg: "var(--c-paper)" },
  { no: "12", name: "Next", bg: SKY },
  { no: "13", name: "Your poster", bg: SKY },
];

/** The 12px strokes the story's own controls use. */
export const Chevron = ({ d }: { d: "left" | "up" | "down" }) => (
  <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true">
    <path
      d={d === "left" ? "M7.5 2.2 3.7 6l3.8 3.8" : d === "up" ? "M2.2 7.5 6 3.7l3.8 3.8" : "M2.2 4.5 6 8.3l3.8-3.8"}
      fill="none"
      stroke="currentColor"
      stroke-width="1.9"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
  </svg>
);

/** The box grows out of what was clicked, so it is clear where it came from. */
function grow(frame: HTMLElement, from: Element | null) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const to = frame.getBoundingClientRect();
  const a = from && from !== document.body ? from.getBoundingClientRect() : to;
  const transformOrigin = `${a.left + a.width / 2 - to.left}px ${a.top + a.height / 2 - to.top}px`;
  frame.animate(
    [
      { transformOrigin, transform: "scale(.94)", opacity: 0 },
      { transformOrigin, transform: "none", opacity: 1 },
    ],
    { duration: 300, easing: "cubic-bezier(.2,.85,.25,1)" },
  );
}

interface Props {
  card: number;
  /** Shown instead of the card's number and name, outside the story (the explorer). */
  face?: Face;
  label: string;
  /** "split" holds a list beside what you read; "single" is one narrow column; "wide" sizes to its content. */
  size: "split" | "single" | "wide";
  /** On a phone: whether the list has given way to what was picked from it. */
  reading?: boolean;
  /** Shows a button back to the list (phones only). */
  onBack?: () => void;
  /** Extra controls beside Close. */
  controls?: ComponentChildren;
  onClose: () => void;
  children: ComponentChildren;
}

/** A modal box over the story. Esc, Close or a click outside closes it. */
export function Dialog({ card, face: own, label, size, reading, onBack, controls, onClose, children }: Props) {
  const box = useRef<HTMLDialogElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const pressedOutside = useRef(false);
  const face = own ?? FACES[card];

  useEffect(() => {
    const dialog = box.current!;
    const back = document.activeElement as HTMLElement | null;
    dialog.showModal();
    frame.current!.focus({ preventScroll: true });
    grow(frame.current!, back);
    return () => {
      dialog.close();
      back?.focus?.({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      ref={box}
      class={`dt dt-${size} ${face.dark ? "on-dark" : "on-light"}${reading ? " reading" : ""}`}
      style={{ "--bg": face.bg }}
      aria-label={label}
      // Esc goes the same way as Close; the browser's own "close" can lag a frame behind.
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      // A box already taken off the page must not close the one opened after it.
      onClose={(e) => e.currentTarget.isConnected && onClose()}
      // A text selection that merely ends outside the box does not close it.
      onPointerDown={(e) => (pressedOutside.current = e.target === e.currentTarget)}
      onClick={(e) => pressedOutside.current && e.target === e.currentTarget && onClose()}
    >
      <div ref={frame} class="dt-frame" tabIndex={-1}>
        <div class="dt-top">
          {onBack && (
            <button type="button" class="dt-pill icon dt-back" aria-label="Back to the list" title="Back to the list" onClick={onBack}>
              <Chevron d="left" />
            </button>
          )}
          <div class="dt-kick">
            {face.no && <b>{face.no}</b>}
            <span>{face.name}</span>
          </div>
          {controls}
          <button type="button" class="dt-pill" onClick={onClose}>
            Close
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
