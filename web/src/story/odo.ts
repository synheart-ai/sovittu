import type { OdoCell } from "./types";

/** Splits a formatted number into rolling digit columns, as in the design. */
export function odo(str: string, d0: number): OdoCell[] {
  let k = 0;
  return str.split("").map((ch) => {
    if (/[0-9]/.test(ch)) {
      k++;
      return { dig: true, sep: false, ch, s: "01234567890123456789".split(""), y: -(10 + Number(ch)) + "em", d: (d0 + k * 0.14).toFixed(2) + "s" };
    }
    return { dig: false, sep: true, ch, s: [], y: "0em", d: "0s" };
  });
}
