import { BoxerPulling } from "./BoxingRing";

/**
 * Card 07: a tug-of-war rope along the line where the two halves meet, pulled off
 * both edges of the card. A knot with a small flag marks the middle and jiggles back
 * and forth, as if each side keeps winning a little. Drawn over the whole card.
 */
type Props = {
  /** The card's size. */
  w: number;
  h: number;
  /** Where the line between the halves meets the left and right edges. */
  left: number;
  right: number;
  /** Where along the rope the knot sits. */
  knotX: number;
  /** The rope's thickness, the knot and the flag grow with this. */
  scale: number;
  delay: number;
  /** Tells the rope pattern of the phone and desktop cards apart. */
  id: string;
  /** Where the two people grip the rope, left and right. */
  grips: [number, number];
  /** How big the people are, on top of `scale`. */
  people?: number;
};

export function TugRope({
  w,
  h,
  left,
  right,
  knotX,
  scale: s,
  delay,
  id,
  grips,
  people = 1,
}: Props) {
  const yAt = (x: number) => left + ((right - left) * x) / w;
  const angle = (Math.atan2(right - left, w) * 180) / Math.PI;
  const t = 12 * s; // rope thickness: thin enough for the boxers to hold
  const x0 = -60;
  const x1 = w + 60;
  // The rope is a band, not a line, so it can carry twisted strands.
  const band = `M${x0} ${yAt(x0) - t / 2} L${x1} ${yAt(x1) - t / 2} L${x1} ${yAt(x1) + t / 2} L${x0} ${yAt(x0) + t / 2} Z`;
  const ky = yAt(knotX);
  const tx = 10 * s; // how far the knot travels each way, along the rope
  const k = (n: number) => (n * s).toFixed(1);
  return (
    <div
      class="up"
      aria-hidden="true"
      style={`--d: ${delay}s; position: absolute; left: 0; top: 0; width: ${w}px; height: ${h}px; pointer-events: none`}
    >
      <svg
        width={w}
        height={h}
        viewBox={`0 0 ${w} ${h}`}
        style="overflow: visible; display: block"
      >
        <defs>
          <pattern
            id={`rope-${id}`}
            patternUnits="userSpaceOnUse"
            width={k(8)}
            height={t}
            patternTransform={`rotate(${angle.toFixed(2)})`}
          >
            <rect width={k(8)} height={t} fill="var(--c-paper)" />
            <path
              d={`M${k(-2)} ${t} L${k(6)} 0 M${k(6)} ${t} L${k(14)} 0`}
              stroke="var(--c-soft)"
              stroke-width={k(3.4)}
            />
            <path
              d={`M${k(-0.7)} ${t} L${k(7.3)} 0 M${k(7.3)} ${t} L${k(15.3)} 0`}
              stroke="var(--c-ink)"
              stroke-opacity=".35"
              stroke-width={k(1.1)}
            />
          </pattern>
        </defs>
        <g
          class="tug"
          style={`--tx: ${tx}px; --ty: ${(tx * Math.tan((angle * Math.PI) / 180)).toFixed(2)}px`}
        >
          <path
            d={band}
            fill={`url(#rope-${id})`}
            stroke="var(--c-ink)"
            stroke-width={k(3)}
            stroke-linejoin="round"
          />
          {/* A boxer from card 08 at each end, leaning away from the middle. */}
          <g
            transform={`translate(${grips[0]} ${yAt(grips[0])}) scale(${s * people})`}
          >
            <BoxerPulling
              colour="var(--c-accent)"
              angle={angle}
              rope={t / (s * people)}
            />
          </g>
          <g
            transform={`translate(${grips[1]} ${yAt(grips[1])}) scale(${-s * people} ${s * people})`}
          >
            <BoxerPulling
              colour="var(--c-light)"
              angle={-angle}
              rope={t / (s * people)}
              second
            />
          </g>
          {/* The flag stands upright; the knot lies along the rope. */}
          <g
            transform={`translate(${knotX} ${ky})`}
            stroke="var(--c-ink)"
            stroke-width={k(4)}
            stroke-linejoin="round"
            stroke-linecap="round"
          >
            <path d={`M0 ${k(-12)} V${k(-96)}`} fill="none" />
            <path
              class="tug-flag"
              d={`M0 ${k(-96)} L${k(50)} ${k(-80)} L0 ${k(-64)} Z`}
              fill="var(--c-paper)"
            />
          </g>
          <g
            transform={`translate(${knotX} ${ky}) rotate(${angle.toFixed(2)})`}
            stroke="var(--c-ink)"
            stroke-width={k(4)}
            stroke-linejoin="round"
            stroke-linecap="round"
          >
            <rect
              x={k(-11)}
              y={k(-14)}
              width={k(22)}
              height={k(28)}
              rx={k(8)}
              fill="var(--c-paper)"
            />
            <path
              d={`M${k(-4)} ${k(-12)} V${k(12)} M${k(4)} ${k(-12)} V${k(12)}`}
              fill="none"
              stroke-width={k(3)}
            />
          </g>
        </g>
      </svg>
    </div>
  );
}
