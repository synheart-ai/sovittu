import { useId, useState } from "preact/hooks";
import { COLOURS, currentColour, pickColour, type ColourId } from "./colours";
import "./colour-dots.css";

/** The colour sets as dots, with the name of the one pointed at, or else the chosen one. The player's controls and the share box both use it. */
export function ColourDots({ onPick }: { onPick?: (id: ColourId) => void }) {
  const [colour, setColour] = useState(currentColour);
  const [over, setOver] = useState<ColourId | null>(null); // the dot under the pointer
  const group = useId();

  return (
    <div class="colour-dots">
      <div role="radiogroup" aria-label="Colour for your story and share image">
        {COLOURS.map((c) => (
          <input
            key={c.id}
            type="radio"
            name={group}
            data-colour={c.id}
            aria-label={c.name}
            title={c.name}
            checked={c.id === colour}
            onPointerEnter={() => setOver(c.id)}
            onPointerLeave={() => setOver(null)}
            onChange={() => {
              pickColour(c.id);
              setColour(c.id);
              onPick?.(c.id);
            }}
          />
        ))}
      </div>
      <p>{COLOURS.find((c) => c.id === (over ?? colour))!.name}</p>
    </div>
  );
}
