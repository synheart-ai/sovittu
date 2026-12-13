import type { JSX } from "preact";
import { useLayoutEffect, useRef, useState } from "preact/hooks";

/**
 * Text that must fit its box: shows `text`, and when the box clamps it (more lines
 * than it has room for, in the fonts as loaded), shows `short` instead: the title the
 * model wrote to fit (contract TITLE). Measured, not guessed from character counts,
 * so it holds at every screen size and font.
 */
export function Fit({ text, short, ...rest }: { text: string; short?: string } & Omit<JSX.IntrinsicElements["p"], "ref">) {
  const ref = useRef<HTMLParagraphElement>(null);
  const [shown, setShown] = useState(text);
  useLayoutEffect(() => {
    setShown(text);
  }, [text]);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || !short || shown === short) return;
    const check = () => {
      // A clamped line hides at least half a line; descenders alone overflow by a pixel or two.
      const cs = getComputedStyle(el);
      const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize);
      if (el.scrollHeight - el.clientHeight > lh / 2) setShown(short);
    };
    check();
    document.fonts?.ready.then(check);
  }, [shown, short]);
  return (
    <p ref={ref} {...rest}>
      {shown}
    </p>
  );
}
