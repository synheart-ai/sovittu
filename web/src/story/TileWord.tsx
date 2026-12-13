import { bandType } from "./model";

/**
 * A word or short name in a poster tile, such as the top scope.
 * Short names keep the tile's full size on one line. Longer ones get smaller,
 * but never under `min`, and wrap to two lines at most, then end in "…".
 */
export function TileWord({ text, width, max, height, min }: { text: string; width: number; max: number; height: number; min: number }) {
  const { size } = bandType(text, width, max, height, min);
  return (
    <span
      class="k"
      style={`font-size: ${size}px; line-height: 1; padding-bottom: .1em; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; overflow-wrap: anywhere`}
    >
      {text}
    </span>
  );
}
