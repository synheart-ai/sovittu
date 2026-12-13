import type { ComponentChildren } from "preact";

/**
 * Keeps hyphenated words such as "Remote-first" on one line. Browsers may break a line
 * after a hyphen, which leaves "Remote-" at the end of one line and "first" on the next.
 */
export function keepHyphens(text: string): ComponentChildren {
  const parts = text.split(/(\S*[\p{L}\p{N}]-[\p{L}\p{N}]\S*)/u);
  if (parts.length === 1) return text;
  return parts.map((p, i) => (i % 2 === 1 ? <span key={i} style="white-space: nowrap">{p}</span> : p));
}
