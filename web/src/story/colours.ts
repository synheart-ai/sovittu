import "./colours.css";
import "./font.css";
import "./synapse.css";

/** The colour sets a person can pick when sharing. The values for each id are in colours.css. */
export const COLOURS = [
  { id: "synapse", name: "Synapse" },
  { id: "blue", name: "Voltage" },
  { id: "blue-orange", name: "Dusk" },
  { id: "orange", name: "Ember" },
  { id: "yellow", name: "Solar" },
  { id: "red", name: "Redline" },
  { id: "green", name: "Aurora" },
] as const;

export type ColourId = (typeof COLOURS)[number]["id"];

export const DEFAULT_COLOUR: ColourId = "synapse";
const KEY = "sovittu-colour";

const isColour = (id: unknown): id is ColourId => COLOURS.some((c) => c.id === id);

/** The set picked last time. Storage can be missing or blocked, and that must never stop the page. */
export function savedColour(): ColourId {
  try {
    const id = localStorage.getItem(KEY);
    if (isColour(id)) return id;
  } catch {
    // Storage is blocked: start with the default.
  }
  return DEFAULT_COLOUR;
}

/** The set the page is showing now. */
export function currentColour(): ColourId {
  const id = document.documentElement.dataset.colour;
  return isColour(id) ? id : DEFAULT_COLOUR;
}

export function applyColour(id: ColourId): void {
  document.documentElement.dataset.colour = id;
}

/** Shows the set and remembers it for the next time the report is opened. */
export function pickColour(id: ColourId): void {
  applyColour(id);
  try {
    localStorage.setItem(KEY, id);
  } catch {
    // Not remembered, but the page still shows it.
  }
}
