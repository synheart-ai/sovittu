import type { CardSources } from "../sources";
import { Dialog } from "./Dialog";

interface Props {
  card: number;
  sources: CardSources;
  onClose: () => void;
  onGo: (card: number) => void;
}

/** The sources that are not decisions: the channels read, and the numbers on the poster. */
export function Lists({ card, sources, onClose, onGo }: Props) {
  return (
    <Dialog card={card} label={sources.title} size="single" onClose={onClose}>
      <div class="dt-cols">
        <div class="dt-read">
          <div class="dt-panel">
            <header>
              <h2>{sources.title}</h2>
              <p>{sources.intro}</p>
            </header>
            {sources.groups.map((g) => (
              <section key={g.title}>
                <h3>
                  {g.title}
                  {g.items.some((it) => it.goTo === undefined) || !g.items.length ? ` · ${g.items.length}` : ""}
                </h3>
                <ul>
                  {g.items.map((it) => (
                    <li key={it.key}>
                      {it.goTo !== undefined ? (
                        <button type="button" class="dt-go" onClick={() => onGo(it.goTo!)}>
                          <b>{it.title}</b>
                          <span>{it.meta}</span>
                          <em>See how it was counted</em>
                        </button>
                      ) : (
                        <div class="dt-line">
                          <span>{it.title}</span>
                          <small>{it.meta}</small>
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
                {g.items.length === 0 && <p class="dt-none">None.</p>}
              </section>
            ))}
          </div>
        </div>
      </div>
    </Dialog>
  );
}
