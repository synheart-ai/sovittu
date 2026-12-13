import type { StoryModel } from "./model";

/** One digit column of a rolling number ("odometer"). */
export interface OdoCell {
  dig: boolean;
  sep: boolean;
  ch: string;
  s: string[];
  y: string;
  d: string;
}

/** Player state and handlers the cards read. Names match the design canvas. */
export interface PlayerVals {
  [key: `c${number}`]: string;
  mq: string;
  festive: boolean;
  shareLabel: string;
  tryLabel: string;
  /** The command the "try it" chip shows and copies, and whether copying worked. */
  tryCommand: string;
  tried: "" | "ok" | "fail";
  share: () => void;
  sources: () => void;
  replay: () => void;
  tryIt: () => void;
  skipAd: () => void;
}

export interface CardProps {
  v: PlayerVals;
  m: StoryModel;
}
