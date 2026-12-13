/**
 * Card 09 (desktop): a big pile of open decisions, drawn as cardboard boxes.
 *
 * There are two layers. The back layer sits further back on the floor, so it is drawn higher,
 * further right and a little darker. Each box rests on the highest box under it: the
 * stacking is worked out here, so no box ever floats. As the card opens the boxes drop in
 * one by one, and a "?" tag swings from one of the front boxes.
 */

const D = 9; // how far a box's top and side go back
const FLOOR = 192;
const BACK = { x: 20, y: -16 }; // where the back layer sits, against the front one

type Spec = { x: number; w: number; h: number; label?: boolean; arrows?: boolean; tag?: boolean };
type Box = Spec & { y: number; back: boolean; i: number };

// Each layer goes bottom row first. A box rests on the boxes listed before it in its layer.
const BACK_ROWS: Spec[][] = [
  [{ x: 6, w: 40, h: 34 }, { x: 50, w: 44, h: 38, label: true }, { x: 98, w: 40, h: 32 }, { x: 142, w: 44, h: 36, arrows: true }, { x: 190, w: 36, h: 30 }],
  [{ x: 24, w: 40, h: 34, arrows: true }, { x: 70, w: 42, h: 34 }, { x: 118, w: 40, h: 32, label: true }, { x: 164, w: 36, h: 30 }],
  [{ x: 50, w: 40, h: 32 }, { x: 96, w: 38, h: 30, label: true }, { x: 140, w: 34, h: 28 }],
  [{ x: 76, w: 38, h: 30 }],
];
const FRONT_ROWS: Spec[][] = [
  [{ x: 0, w: 44, h: 38, label: true }, { x: 48, w: 38, h: 32, arrows: true }, { x: 90, w: 48, h: 42, label: true }, { x: 142, w: 38, h: 32, tag: true }, { x: 196, w: 30, h: 24 }, { x: 230, w: 24, h: 20 }],
  [{ x: 14, w: 40, h: 36, label: true, arrows: true }, { x: 58, w: 38, h: 32 }, { x: 100, w: 44, h: 38, label: true }, { x: 150, w: 32, h: 28 }],
  [{ x: 32, w: 40, h: 34 }, { x: 78, w: 38, h: 32, arrows: true }, { x: 122, w: 36, h: 30, label: true }],
  [{ x: 56, w: 38, h: 32, label: true }, { x: 98, w: 34, h: 28 }],
  [{ x: 76, w: 36, h: 30, label: true }], // the top box, on top of the whole pile
];

function stack(rows: Spec[][], back: boolean, start: number): Box[] {
  const out: Box[] = [];
  for (const row of rows) {
    for (const s of row) {
      const under = out.filter((b) => Math.min(b.x + b.w, s.x + s.w) - Math.max(b.x, s.x) > 4);
      const bottom = under.length ? Math.min(...under.map((b) => b.y)) : FLOOR;
      out.push({ ...s, y: bottom - s.h, back, i: start + out.length });
    }
  }
  return out;
}

const backBoxes = stack(BACK_ROWS, true, 0);
const BOXES = [...backBoxes, ...stack(FRONT_ROWS, false, backBoxes.length)];

const shade = (back: boolean, c: string) => (back ? `color-mix(in srgb, ${c} 80%, var(--c-ink))` : c);

function BoxShape({ b }: { b: Box }) {
  const { x, y, w, h } = b;
  const tx = x + w / 2 - 4; // the tape, down the middle
  return (
    <>
      <path d={`M${x} ${y} l${D} -${D} h${w} l-${D} ${D} z`} fill={shade(b.back, "var(--c-paper)")} />
      <path d={`M${x + w} ${y} l${D} -${D} v${h} l-${D} ${D} z`} fill={shade(b.back, "var(--c-mid)")} />
      <rect x={x} y={y} width={w} height={h} fill={shade(b.back, "var(--c-soft)")} />
      <path d={`M${x + 2} ${y + h - 5} h${w - 4}`} stroke="var(--c-mid)" stroke-opacity=".35" stroke-width="3" />
      <path d={`M${tx + 9} ${y - D} l-${D} ${D} h8 l${D} -${D} z`} fill="var(--c-dark)" stroke-width="1.2" />
      <rect x={tx} y={y} width="8" height={Math.round(h * 0.4)} fill="var(--c-dark)" stroke-width="1.4" />
      {b.label && (
        <g stroke-width="1.2">
          <rect x={x + 5} y={y + h - 17} width="17" height="10" fill="#ffffff" />
          <path d={`M${x + 8} ${y + h - 14.5} v5 M${x + 11} ${y + h - 14.5} v5 M${x + 14} ${y + h - 14.5} v5 M${x + 17} ${y + h - 14.5} v5`} />
        </g>
      )}
      {b.arrows && (
        <path d={`M${x + w - 12} ${y + h - 8} v-7 m-2.5 2.5 l2.5 -2.5 l2.5 2.5 M${x + w - 6} ${y + h - 8} v-7 m-2.5 2.5 l2.5 -2.5 l2.5 2.5`} stroke-width="1.3" />
      )}
      {b.tag && (
        // A luggage tag tied to the top edge, hanging down the front. It swings from its knot.
        <g class="i-sway">
          <path d={`M${x + w - 9} ${y} q-3 5 0 10`} fill="none" stroke-width="1.6" />
          <path d={`M${x + w - 20} ${y + 9} h22 v18 l-11 8 l-11 -8 z`} fill="#ffffff" />
          <circle cx={x + w - 9} cy={y + 13} r="2" fill="var(--c-warn)" stroke="none" />
          <text x={x + w - 9} y={y + 30} text-anchor="middle" font-family="var(--font-archivo), sans-serif" font-size="15" font-weight="900" fill="var(--c-ink)" stroke="none">
            {"?"}
          </text>
        </g>
      )}
    </>
  );
}

export function BoxPile() {
  return (
    <svg class="ilx" aria-hidden="true" width="266" height="212" viewBox="0 0 266 212">
      <g stroke="var(--c-ink)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
        <ellipse cx="132" cy="200" rx="130" ry="8" fill="color-mix(in srgb, var(--c-ink) 22%, transparent)" stroke="none" />
        {BOXES.map((b) => (
          <g key={b.i} transform={b.back ? `translate(${BACK.x} ${BACK.y})` : undefined}>
            <g class="pile-drop" style={`--i: ${b.i}`}>
              <BoxShape b={b} />
            </g>
          </g>
        ))}
      </g>
    </svg>
  );
}
