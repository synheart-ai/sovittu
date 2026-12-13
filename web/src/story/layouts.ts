import type { ComponentType } from "preact";
import type { CardProps } from "./types";
import type { StoryModel } from "./model";

type Card = ComponentType<CardProps>;
const byName = (mods: Record<string, { default: Card }>) =>
  Object.keys(mods)
    .sort()
    .map((k) => mods[k].default);

/** Two designs of the same 14 cards: a phone story and a wide desktop board. */
export const LAYOUTS = {
  phone: { cards: byName(import.meta.glob("./cards/c*.tsx", { eager: true })), W: 390, H: 844, cls: "wrapped" },
  desk: { cards: byName(import.meta.glob("./desk/c*.tsx", { eager: true })), W: 1440, H: 900, cls: "wrapped-d" },
};
export type Layout = keyof typeof LAYOUTS;
export const N = LAYOUTS.phone.cards.length;
/** How many cards are saved as images and in the PDF: all but the last, which is the share screen with its buttons. */
export const SAVED = N - 1;

/** The cards this report shows, in order: every card that has something to show. */
export const shownCards = (m: StoryModel): number[] => Array.from({ length: N }, (_, i) => i).filter((i) => !m.skip.includes(i));
/** The shown cards that are saved as images: all but the share screen. */
export const savedCards = (m: StoryModel): number[] => shownCards(m).filter((i) => i < SAVED);
