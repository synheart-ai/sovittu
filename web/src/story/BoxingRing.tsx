/**
 * Card 08, desktop only: a boxing ring with two cartoon boxers.
 * They bounce on their feet and take turns jabbing, but never land a hit,
 * because none of these clashes is settled yet.
 * The phone card has no room for it once there are many clashes.
 */

const INK = "var(--c-ink)";

/*
 * The jab is one timeline shared by the arm, the glove and the body lean, so they can never drift
 * apart: rest, snap out, hold at full reach, come back, rest. It is SVG animation (not CSS) because
 * the arm is one curved line whose shape changes, and only SVG animation can change a path in every browser.
 */
const DUR = "2.6s";
const KEY_TIMES = "0;0.4;0.45;0.5;0.64;1";
// Snap out fast, hold, ease back.
const SPLINES = "0 0 1 1;0.2 0.9 0.3 1;0 0 1 1;0.4 0 0.6 1;0 0 1 1";
const steps = (rest: string, out: string) =>
  [rest, rest, out, out, rest, rest].join(";");

type Timing = { begin: string; still: boolean };

/** Plays one value list on the shared jab timeline. */
function Jab({
  attr,
  rest,
  out,
  t,
}: {
  attr: string;
  rest: string;
  out: string;
  t: Timing;
}) {
  if (t.still) return null;
  return (
    <animate
      attributeName={attr}
      dur={DUR}
      begin={t.begin}
      repeatCount="indefinite"
      calcMode="spline"
      keyTimes={KEY_TIMES}
      keySplines={SPLINES}
      values={steps(rest, out)}
    />
  );
}
function JabMove({
  rest,
  out,
  t,
  type = "translate",
}: {
  rest: string;
  out: string;
  t: Timing;
  type?: string;
}) {
  if (t.still) return null;
  return (
    <animateTransform
      attributeName="transform"
      type={type}
      dur={DUR}
      begin={t.begin}
      repeatCount="indefinite"
      calcMode="spline"
      keyTimes={KEY_TIMES}
      keySplines={SPLINES}
      values={steps(rest, out)}
    />
  );
}

/**
 * An arm as one smooth line from the shoulder to the glove: a dark outline under a light core,
 * like the ropes. With `out`, the line straightens to that shape on each jab.
 */
function Arm({ d, out, t }: { d: string; out?: string; t?: Timing }) {
  return (
    <g fill="none" stroke-linecap="round" stroke-linejoin="round">
      <path d={d} stroke={INK} stroke-width="12.5">
        {out && t && <Jab attr="d" rest={d} out={out} t={t} />}
      </path>
      <path d={d} stroke="var(--c-paper)" stroke-width="7.5">
        {out && t && <Jab attr="d" rest={d} out={out} t={t} />}
      </path>
    </g>
  );
}

/** A boxing glove centred on 0, 0, facing along +x: a round fist, a thumb and a light cuff behind it. */
function Glove({ fill }: { fill: string }) {
  return (
    <>
      <rect
        x="-15"
        y="-6"
        width="8"
        height="12"
        rx="2.5"
        fill="var(--c-paper)"
      />
      <circle r="10.5" fill={fill} />
      <path d="M-3 -6 Q3 -11 8 -5" fill="none" />
      <ellipse
        cx="-2"
        cy="2"
        rx="4"
        ry="2.2"
        fill="#ffffff"
        fill-opacity=".5"
        stroke="none"
      />
    </>
  );
}

// Arms are shoulder, elbow, hand. The jab arm is bent with the elbow down at rest and straight
// at full reach; both shapes use the same commands, so one can turn into the other.
const JAB_REST = "M14 -68 L38 -58 L56 -70";
const JAB_OUT = "M14 -68 L48 -75 L76 -82";
// The glove sits on the hand and turns with the forearm: its angle at rest and at full reach.
const JAB_TURN_REST = "-34";
const JAB_TURN_OUT = "-14";
// The guard arm comes from the shoulder, drops to the elbow, and holds its glove up by the cheek,
// in front of the face but clear of the eyes and mouth. The jab glove waits further out, so the two never bunch.
const GUARD = "M12 -60 L28 -50 L31 -72";

/** A boxer's legs and shoes, planted with the feet on y = 0. */
function Legs() {
  return (
    <>
      <rect
        x="-17"
        y="-38"
        width="12"
        height="36"
        rx="6"
        fill="var(--c-paper)"
      />
      <rect x="5" y="-38" width="12" height="36" rx="6" fill="var(--c-paper)" />
      <ellipse cx="-10" cy="-2" rx="10" ry="5" fill={INK} />
      <ellipse cx="13" cy="-2" rx="10" ry="5" fill={INK} />
    </>
  );
}

/** A boxer's body, shorts, headband and face, facing right. Card 07's rope pullers use it too. */
function Torso({ colour }: { colour: string }) {
  return (
    <>
      {/* Body and head in one bean shape. */}
      <path
        d="M-22 -44 C-28 -80 -24 -114 0 -118 C24 -114 28 -80 22 -44 Z"
        fill="var(--c-paper)"
      />
      {/* Shorts with a waistband. */}
      <path d="M-24 -56 H24 L26 -30 H4 L0 -38 L-4 -30 H-26 Z" fill={colour} />
      <path d="M-24 -51 H24" stroke-width="2" />
      {/* Headband, with its tails flying out behind. */}
      <path
        d="M-20 -98 C-26 -102 -34 -100 -40 -92 M-20 -95 C-27 -93 -31 -86 -32 -79"
        fill="none"
        stroke-width="7"
      />
      <path
        d="M-20 -98 C-26 -102 -34 -100 -40 -92 M-20 -95 C-27 -93 -31 -86 -32 -79"
        fill="none"
        stroke={colour}
        stroke-width="3.5"
      />
      <path
        d="M-20 -103 C-8 -107 8 -107 20 -103 L21 -94 C8 -98 -8 -98 -21 -94 Z"
        fill={colour}
      />
      {/* A determined face, looking at the other boxer. */}
      <ellipse cx="8" cy="-84" rx="2.3" ry="3.2" fill={INK} stroke="none" />
      <ellipse cx="17" cy="-84" rx="2.3" ry="3.2" fill={INK} stroke="none" />
      <path d="M3 -92 L11 -89 M22 -92 L14 -89" stroke-width="2.4" />
      <path d="M9 -74 Q13 -76 17 -74" fill="none" stroke-width="2.2" />
    </>
  );
}

/**
 * A boxer facing right, standing with its feet on y = 0. About 120 tall.
 * Both arms start behind the body, so no joint or seam shows.
 * `delay` sets when this boxer jabs, so the two take turns.
 */
function Boxer({
  colour,
  delay,
  still,
}: {
  colour: string;
  delay: number;
  still: boolean;
}) {
  const t: Timing = { begin: `${delay}s`, still };
  return (
    <g
      stroke={INK}
      stroke-width="2.5"
      stroke-linejoin="round"
      stroke-linecap="round"
    >
      {/* Legs and shoes stay planted. */}
      <Legs />
      {/* Everything above the legs leans into each punch. */}
      <g>
        <JabMove rest="0 0" out="4 1" t={t} />
        {/* The jab arm goes first, so the body covers its shoulder. */}
        <Arm d={JAB_REST} out={JAB_OUT} t={t} />
        <Torso colour={colour} />
        {/* Guard: the arm is drawn over the body so it shows; the glove is up by the cheek, cuff down. */}
        <Arm d={GUARD} />
        <g transform="translate(31 -75) rotate(-82)">
          <Glove fill={colour} />
        </g>
        {/* Jab glove, riding on the hand of the jab arm and turning with the forearm. */}
        <g transform="translate(56 -70)">
          <g>
            <JabMove rest="0 0" out="20 -12" t={t} />
            <g transform={`rotate(${JAB_TURN_REST})`}>
              <JabMove
                type="rotate"
                rest={JAB_TURN_REST}
                out={JAB_TURN_OUT}
                t={t}
              />
              <Glove fill={colour} />
            </g>
          </g>
        </g>
      </g>
    </g>
  );
}

/** A rope that sags a little, drawn as a dark outline under a light core so it reads on any background. */
function Rope({ d, w, dim }: { d: string; w: number; dim?: boolean }) {
  return (
    <g fill="none" stroke-linecap="round" opacity={dim ? 0.7 : 1}>
      <path d={d} stroke={INK} stroke-width={w + 3} />
      <path d={d} stroke="var(--c-paper)" stroke-width={w} />
    </g>
  );
}
const sag = (x1: number, y1: number, x2: number, y2: number, s: number) =>
  `M${x1} ${y1} Q${(x1 + x2) / 2} ${(y1 + y2) / 2 + s} ${x2} ${y2}`;

/** A post with its padded corner. */
function Post({
  x,
  top,
  bottom,
  padTop,
  padBottom,
  pad,
}: {
  x: number;
  top: number;
  bottom: number;
  padTop: number;
  padBottom: number;
  pad: string;
}) {
  return (
    <g stroke={INK} stroke-width="2.5" stroke-linejoin="round">
      <rect
        x={x - 4}
        y={top}
        width="8"
        height={bottom - top}
        rx="3"
        fill="var(--c-paper)"
      />
      <rect
        x={x - 7}
        y={padTop}
        width="14"
        height={padBottom - padTop}
        rx="6"
        fill={pad}
      />
    </g>
  );
}

/** A small four-point star, for camera flashes in the crowd. */
const star = (x: number, y: number, r: number) =>
  `M${x} ${y - r} Q${x} ${y} ${x + r} ${y} Q${x} ${y} ${x} ${y + r} Q${x} ${y} ${x - r} ${y} Q${x} ${y} ${x} ${y - r} Z`;

export function BoxingRing() {
  // With less motion asked for, the boxers stand in their guard and do not jab.
  const still =
    window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  // Rope heights at the back posts and at the front posts.
  const back = [76, 92, 108];
  const front = [110, 132, 154];
  return (
    <div
      aria-hidden="true"
      class="fadein"
      style="--d: 1.8s; position: absolute; left: 80px; top: 530px; pointer-events: none"
    >
      <svg
        width="552"
        height="314"
        viewBox="0 0 460 262"
        style="overflow: visible"
      >
        {/* Floor shadow and camera flashes. */}
        <ellipse cx="230" cy="242" rx="214" ry="11" fill="rgba(0,0,0,.4)" />
        {[
          [26, 54, 6, 0],
          [438, 66, 7, 0.9],
          [400, 10, 5, 0.4],
          [14, 150, 5, 2.3],
          [452, 170, 6, 1.2],
        ].map(([x, y, r, d]) => (
          <path
            key={`${x}`}
            class="ring-flash"
            d={star(x, y, r)}
            fill="var(--c-paper)"
            style={`animation-delay: ${d}s`}
          />
        ))}

        {/* Mat and apron. */}
        <g stroke={INK} stroke-width="2.5" stroke-linejoin="round">
          <path d="M110 122 H350 L414 180 H46 Z" fill="var(--c-soft)" />
          <path
            d="M132 130 H328 L378 172 H82 Z"
            fill="none"
            stroke-opacity=".18"
          />
          <path d="M46 180 H414 V214 H46 Z" fill="var(--c-accent)" />
          <path d="M46 204 H414" stroke-opacity=".5" />
        </g>

        {/* Back posts and the ropes behind the gloves. Blue and light corners face each other. */}
        <Post
          x={110}
          top={62}
          bottom={122}
          padTop={66}
          padBottom={114}
          pad="var(--c-paper)"
        />
        <Post
          x={350}
          top={62}
          bottom={122}
          padTop={66}
          padBottom={114}
          pad="var(--c-light)"
        />
        {back.map((y, k) => (
          <g key={`b${k}`}>
            <Rope d={sag(110, y, 350, y, 4)} w={2.5} dim />
            <Rope d={sag(110, y, 46, front[k], 3)} w={3} />
            <Rope d={sag(350, y, 414, front[k], 3)} w={3} />
          </g>
        ))}

        {/* The boxers face each other. The right one is mirrored, and jabs half a beat later. */}
        <g class="ring-bob">
          <g transform="translate(146 150)">
            <Boxer colour="var(--c-accent)" delay={0} still={still} />
          </g>
        </g>
        <g class="ring-bob" style="animation-delay: -.6s">
          <g transform="translate(314 150) scale(-1 1)">
            <Boxer colour="var(--c-light)" delay={-1.3} still={still} />
          </g>
        </g>

        {/* Front posts and front ropes, in front of the boxers. */}
        {front.map((y, k) => (
          <Rope key={`f${k}`} d={sag(46, y, 414, y, 9)} w={4} />
        ))}
        <Post
          x={46}
          top={94}
          bottom={214}
          padTop={98}
          padBottom={166}
          pad="var(--c-accent)"
        />
        <Post
          x={414}
          top={94}
          bottom={214}
          padTop={98}
          padBottom={166}
          pad="var(--c-paper)"
        />
      </svg>
    </div>
  );
}

/** A leg or arm as one smooth line: a dark outline under a light core, `w` wide inside. */
function Limb({ d, w }: { d: string; w: number }) {
  return (
    <g fill="none" stroke-linecap="round" stroke-linejoin="round">
      <path d={d} stroke={INK} stroke-width={w + 5} />
      <path d={d} stroke="var(--c-paper)" stroke-width={w} />
    </g>
  );
}

/** A bare fist closed round the rope: a plain round hand, a little wider than the rope. */
function Fist({ rope }: { rope: number }) {
  return <circle r={rope / 2 + 4} fill="var(--c-paper)" />;
}

// The puller's pose, facing right. The body leans back from the hip, the way people pull a rope:
// the front leg is straight with the heel dug in, the back knee is bent, and both arms reach out
// to the rope, the front hand further along it.
const LEAN = 42; // degrees the body leans back
const HIP = { x: -8, y: 10 }; // where the hip sits; the rope passes the waistband
const HEEL = { x: 32, y: 45 }; // the front heel, dug in
const BACK_FOOT = { x: -6, y: 48 };
const BACK_KNEE = { x: 7, y: 32 };
const FRONT_HAND = 50; // how far along the rope each hand holds it
const BACK_HAND = 44; // just behind the front hand, so it peeks out above it
const BACK_HAND_UP = 4; // how far the back hand sits above the rope line

/** A point on the leaning body: `x, y` as drawn in Torso, where the feet are on y = 0 and the hip at y = -40. */
function onBody(x: number, y: number): [number, number] {
  const r = (LEAN * Math.PI) / 180;
  const c = Math.cos(r);
  const s = Math.sin(r);
  const dy = y + 40;
  return [HIP.x + x * c + dy * s, HIP.y - x * s + dy * c];
}

/**
 * Card 07: one of these boxers in a tug of war, facing right with bare hands on the rope.
 * The rope runs through 0, 0 by the hip. `angle` is the rope's slope here, in degrees, and `rope` its thickness.
 * The body heaves back round the front hand in time with the rope: `second` marks the puller on the right,
 * who heaves while the other eases off.
 */
export function BoxerPulling({
  colour,
  angle,
  rope,
  second = false,
}: {
  colour: string;
  angle: number;
  rope: number;
  second?: boolean;
}) {
  const a = (angle * Math.PI) / 180;
  const along = (d: number): [number, number] => [d * Math.cos(a), d * Math.sin(a)];
  const pt = ([x, y]: [number, number]) => `${x.toFixed(1)} ${y.toFixed(1)}`;
  // An arm hangs a little under its own weight: the elbow sits just below the straight line.
  const arm = (from: [number, number], to: [number, number]) => {
    const elbow: [number, number] = [(from[0] + to[0]) / 2, (from[1] + to[1]) / 2 + 3];
    return `M${pt(from)} L${pt(elbow)} L${pt(to)}`;
  };
  const nearHip = onBody(6, -38);
  const farHip = onBody(-6, -38);
  const nearShoulder = onBody(-8, -60);
  const farShoulder = onBody(4, -64);
  const front = along(FRONT_HAND);
  const back = along(BACK_HAND);
  return (
    <g
      stroke={INK}
      stroke-width="2.5"
      stroke-linejoin="round"
      stroke-linecap="round"
    >
      {/* A soft shadow under the feet, so the boxer stands on something. It stays put while the body heaves. */}
      <ellipse cx="13" cy="51" rx="34" ry="4.5" fill="rgba(0,0,0,.3)" stroke="none" />
      {/* The heave turns round the front hand, so the hands stay on the rope. */}
      <g transform={`translate(${pt(front)})`}>
        <g class={second ? "tug-strain second" : "tug-strain"}>
          <g transform={`translate(${pt([-front[0], -front[1]])})`}>
            {/* The back leg: knee bent forward, foot flat behind it. */}
            <Limb d={`M${pt(farHip)} L${BACK_KNEE.x} ${BACK_KNEE.y} L${BACK_FOOT.x} ${BACK_FOOT.y - 4}`} w={9} />
            <ellipse cx={BACK_FOOT.x + 4} cy={BACK_FOOT.y} rx="10" ry="5" fill={INK} />
            {/* The front leg: straight out, the heel dug in and the toes up. */}
            <Limb d={`M${pt(nearHip)} L${HEEL.x} ${HEEL.y - 4}`} w={9} />
            <ellipse
              cx="4"
              cy="0"
              rx="10"
              ry="5"
              fill={INK}
              transform={`translate(${HEEL.x} ${HEEL.y}) rotate(-35)`}
            />
            {/* Dust kicked up where the heel digs in. */}
            <g fill="var(--c-paper)" fill-opacity=".5" stroke="none">
              <circle cx={HEEL.x + 10} cy={HEEL.y + 1} r="4.5" />
              <circle cx={HEEL.x + 17} cy={HEEL.y - 3} r="3" />
              <circle cx={HEEL.x + 19} cy={HEEL.y + 3} r="2" />
            </g>
            {/* The far arm starts behind the body and comes out of its front edge. */}
            <Limb d={arm(farShoulder, back)} w={7.5} />
            <g transform={`translate(${HIP.x} ${HIP.y}) rotate(${-LEAN}) translate(0 40)`}>
              <Torso colour={colour} />
            </g>
            {/* The near arm, from the shoulder at the back of the body, across it to the rope. */}
            <Limb d={arm(nearShoulder, front)} w={7.5} />
            {/* Both hands closed round the rope: the back one peeks out above and behind the front one. */}
            <g transform={`translate(${pt(back)}) rotate(${angle}) translate(0 ${-BACK_HAND_UP})`}>
              <Fist rope={rope} />
            </g>
            <g transform={`translate(${pt(front)}) rotate(${angle})`}>
              <Fist rope={rope} />
            </g>
          </g>
        </g>
      </g>
    </g>
  );
}
