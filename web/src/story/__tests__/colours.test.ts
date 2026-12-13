import { readdirSync, readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { COLOURS, DEFAULT_COLOUR, savedColour } from "../colours";

const story = new URL("../", import.meta.url);
const read = (file: string) => readFileSync(new URL(file, story), "utf8");

const NEEDED = [
  ...["ink", "night", "dark", "mid", "accent", "light", "soft", "paper", "warn"],
  ...[0, 1, 2, 3, 4, 5].map((i) => `cal-${i}`),
  ...["dot-a", "dot-b"],
];

/** These look the same in every set, so they may be typed straight into a card. */
const NEUTRAL = new Set(["#000", "#fff", "#ffffff", "#fffaf1", "#f2f7fb", "#f5f8fa", "#f6f9fb", "#e5484d"]);

describe("colour sets", () => {
  it("gives every set in the list all of its colours", () => {
    const css = read("colours.css");
    for (const { id } of COLOURS) {
      const block = css.match(new RegExp(`\\[data-colour="${id}"\\] \\{([^}]*)\\}`))?.[1] ?? "";
      for (const name of NEEDED) expect(block, `${id} --c-${name}`).toContain(`--c-${name}:`);
    }
  });

  it("is where colours are typed, so every card follows the chosen set", () => {
    const files = readdirSync(story, { recursive: true, encoding: "utf8" }).filter(
      (f) => /\.(tsx?|css)$/.test(f) && !f.includes("__tests__") && f !== "colours.css",
    );
    const typed = files.flatMap((f) =>
      (read(f).match(/#(?:[0-9a-f]{6}|[0-9a-f]{3})(?![0-9a-z_-])/gi) ?? [])
        .filter((c) => !NEUTRAL.has(c.toLowerCase()))
        .map((c) => `${f}: ${c}`),
    );
    expect(files.length).toBeGreaterThan(30);
    expect(typed).toEqual([]);
  });
});

describe("savedColour", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("uses the stored set, and the default when nothing usable is stored", () => {
    const blocked = () => {
      throw new Error("blocked");
    };
    for (const getItem of [() => null, () => "pink", blocked]) {
      vi.stubGlobal("localStorage", { getItem });
      expect(savedColour()).toBe(DEFAULT_COLOUR);
    }
    vi.stubGlobal("localStorage", { getItem: () => "red" });
    expect(savedColour()).toBe("red");
  });
});
