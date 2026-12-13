import type { Open } from "./model";

/**
 * Marks a card item as clickable. The player handles the click, or Enter or Space
 * when the item has focus (see Story.tsx), so cards only add these attributes.
 * A "card:" key moves to that card; every other key opens the detail box.
 */
export function opens(o: Open | null | undefined): {
  "data-open"?: string;
  role?: "button";
  tabIndex?: number;
  "aria-label"?: string;
  "aria-haspopup"?: "dialog";
} {
  if (!o) return {};
  return {
    "data-open": o.key,
    role: "button",
    tabIndex: 0,
    "aria-label": o.label,
    ...(o.key.startsWith("card:") ? {} : { "aria-haspopup": "dialog" as const }),
  };
}
