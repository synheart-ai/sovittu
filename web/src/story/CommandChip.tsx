import type { PlayerVals } from "./types";

/**
 * The "try it yourself" button on card 12: it shows the command it copies,
 * in the same mono type as the command labels on the card.
 * After a tap it says "Copied", or shows the command to type if copying failed.
 */
export function CommandChip({ v, height, style = "" }: { v: PlayerVals; height: number; style?: string }) {
  const text = v.tried === "ok" ? "Copied" : v.tried === "fail" ? `Run: ${v.tryCommand}` : v.tryCommand;
  return (
    <button
      class="btn"
      onClick={v.tryIt}
      aria-label={v.tryLabel}
      style={`height: ${height}px; padding: 0 18px; gap: 10px; border: 1.5px solid rgba(255,255,255,.45); border-radius: ${height / 2}px; background: transparent; color: #ffffff; ${style}`}
    >
      <span class="mono" style="font-size: 14px; font-weight: 600; white-space: nowrap">
        {v.tried === "" && <span style="color: var(--c-ink-30)">{"$ "}</span>}
        {text}
      </span>
      <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" style="flex: none; opacity: .8">
        {v.tried === "ok" ? (
          <path d="M3 8.5l3.2 3.2L13 5" />
        ) : (
          <>
            <rect x="5.5" y="5.5" width="8" height="8" rx="1.8" />
            <path d="M10.5 3.2V3a.5.5 0 0 0-.5-.5H3.5A1 1 0 0 0 2.5 3.5V10a.5.5 0 0 0 .5.5h.2" />
          </>
        )}
      </svg>
    </button>
  );
}
