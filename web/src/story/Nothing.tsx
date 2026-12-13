import markWhite from "../assets/brand/mark-white.svg";
import type { StoryModel } from "./model";
import { plural } from "./model";

/**
 * The one screen shown when a report found no decisions, in place of the cards.
 * It says what was read, so "nothing" is a result and not a blank page, and what to try next.
 */
export function Nothing({ m, channels, desk }: { m: StoryModel; channels: number; desk: boolean }) {
  const where = `${plural(channels, "channel")}, ${m.period}`;
  const read = m.read.startsWith("0 ") ? `Sovittu found no messages in ${where}.` : `Sovittu read ${m.read} from ${where}, and found no decisions in them.`;
  const tips = ["Add the channels where your team makes decisions.", "Pick a longer date range."];
  const side = desk ? 64 : 20;
  return (
    <section class="slide cover in-iris is-cur" aria-label="No decisions found" style="background: var(--c-ink); color: #ffffff">
      <div class="up" style={`--d: .35s; position: absolute; left: ${side}px; right: 64px; top: ${desk ? 40 : 30}px; display: flex; align-items: center; gap: 10px`}>
        <img src={markWhite} alt="Sovittu" style="width: 24px; height: 27px" />
        <span class="lab" style="min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
          {`${m.name} · ${m.year}`}
        </span>
      </div>
      <h1 class="k" style={`position: absolute; left: ${side - 4}px; right: ${side}px; top: ${desk ? 170 : 130}px; font-size: ${desk ? 150 : 76}px`}>
        <span class="rm">
          <span style="--d: .3s">No decisions</span>
        </span>
        <span class="rm">
          <span style="--d: .45s">found yet.</span>
        </span>
      </h1>
      <p class="up lead" style={`--d: .7s; position: absolute; left: ${side}px; width: ${desk ? 760 : 350}px; top: ${desk ? 480 : 416}px; font-size: ${desk ? 30 : 22}px; line-height: 1.25; font-weight: 600; letter-spacing: -.02em`}>
        {read}
      </p>
      <div class="up" style={`--d: .9s; position: absolute; left: ${side}px; width: ${desk ? 760 : 350}px; top: ${desk ? 640 : 560}px`}>
        <p class="lab" style="color: var(--c-accent)">
          To find more, try again and
        </p>
        {tips.map((t) => (
          <p key={t} style={`margin-top: ${desk ? 16 : 14}px; display: flex; gap: 12px; align-items: baseline; font-size: ${desk ? 22 : 18}px; line-height: 1.3`}>
            <span aria-hidden="true" style="flex: none; width: 8px; height: 8px; border-radius: 50%; background: var(--c-accent); transform: translateY(-2px)" />
            {t}
          </p>
        ))}
      </div>
    </section>
  );
}
