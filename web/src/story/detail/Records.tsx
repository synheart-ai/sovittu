import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "preact/hooks";
import type { Report } from "../../contract/report";
import type { CardSources } from "../sources";
import { Chevron, Dialog, type Face } from "./Dialog";
import { isPromise, listGroups, shortDate, status, textOf, type Entry, type Jump } from "./facts";
import { Pass } from "./Pass";
import { authorNames } from "./said";
import { Names, Thread } from "./Thread";
import { statusOf } from "../status";

const FILTERS = (promises: boolean): { label: string; keep: (x: Entry) => boolean }[] => [
  { label: "All", keep: () => true },
  promises
    ? { label: "Past due", keep: (x) => isPromise(x) && x.overdueNoEvidence }
    : { label: "Open", keep: (x) => !isPromise(x) && x.state === "open" },
  { label: promises ? "Dropped" : "Reversed", keep: (x) => statusOf(x) === "reversed" },
  { label: "No proof", keep: (x) => statusOf(x) === "not_found" },
];

/** A row of the list. The key tells apart one item listed under two headings. */
interface Row {
  key: string;
  x: Entry;
}

interface Props {
  card: number;
  face?: Face;
  sources: CardSources;
  report: Report;
  onClose: () => void;
}

/** Decisions or commitments: a list to pick from, and the one picked with its messages. */
export function Records({ card, face, sources, report, onClose }: Props) {
  const groups = useMemo(() => listGroups(sources.groups), [sources]);
  const all = useMemo(() => [...new Map(groups.flatMap((g) => g.items).map((x) => [x.id, x])).values()], [groups]);
  const notes = useMemo(() => new Map(sources.groups.flatMap((g) => g.items).map((i) => [i.key, i.note])), [sources]);
  const names = useMemo(() => authorNames(report), [report]);
  const promises = isPromise(all[0]);
  const many = all.length > 1;
  const filters = FILTERS(promises);

  const [filter, setFilter] = useState(0);
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<Row>(() => ({ key: `0:${groups[0].items[0].id}`, x: groups[0].items[0] }));
  const [reading, setReading] = useState(false);
  const read = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);

  const visible = (f: number, q: string) => {
    const needle = q.trim().toLowerCase();
    const matches = (x: Entry) => !needle || `${textOf(x)} ${isPromise(x) ? "" : `${x.subject} ${x.scope}`}`.toLowerCase().includes(needle);
    return groups
      .map((g, i) => ({ title: g.title, rows: g.items.filter((x) => filters[f].keep(x) && matches(x)).map((x) => ({ key: `${i}:${x.id}`, x })) }))
      .filter((g) => g.rows.length > 0);
  };
  const shown = visible(filter, query);
  const rows = shown.flatMap((g) => g.rows);
  const at = rows.findIndex((r) => r.key === picked.key);

  const step = (by: number) => {
    const next = rows[at + by];
    if (next) setPicked(next);
  };
  const pickFilter = (f: number) => {
    setFilter(f);
    const next = visible(f, query).flatMap((g) => g.rows);
    if (next.length && !next.some((r) => r.key === picked.key)) setPicked(next.find((r) => r.x.id === picked.x.id) ?? next[0]);
  };
  /** The other side of a possible clash, which may not be in this list. */
  const openOther = (x: Entry) => setPicked(rows.find((r) => r.x.id === x.id) ?? { key: "", x });

  function jump(to: Jump) {
    const where = typeof to === "object" ? `[data-change="${to.change}"]` : to === "said" ? "[data-said]" : `[data-tag="${to}"]`;
    const target = read.current?.querySelector(where);
    if (!target) return;
    const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
    target.scrollIntoView({ block: to === "said" ? "start" : "center", behavior });
    if (to === "said") return;
    target.classList.add("flash");
    setTimeout(() => target.classList.remove("flash"), 1500);
  }

  // Opened from a "came back" line: go to that change once the box has settled.
  useEffect(() => {
    if (sources.jump === undefined) return;
    const timer = setTimeout(() => jump({ change: sources.jump! }), 350);
    return () => clearTimeout(timer);
  }, []);

  useLayoutEffect(() => {
    if (read.current) read.current.scrollTop = 0;
    list.current?.querySelector('[aria-current="true"]')?.scrollIntoView({ block: "nearest" });
  }, [picked.key, picked.x]);

  // A layout effect: the next key press must see this pick, however fast it comes.
  useLayoutEffect(() => {
    if (!many) return;
    function onKey(e: KeyboardEvent) {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      // In the search box, left and right move the cursor.
      const typing = e.target instanceof HTMLInputElement;
      const by = e.key === "ArrowDown" || (!typing && e.key === "ArrowRight") ? 1 : e.key === "ArrowUp" || (!typing && e.key === "ArrowLeft") ? -1 : 0;
      if (!by) return;
      e.preventDefault();
      step(by);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const noun = promises ? "promise" : "decision";
  let number = 0;

  return (
    <Dialog
      card={card}
      face={face}
      label={sources.title}
      size={many ? "split" : "single"}
      reading={reading}
      onBack={many ? () => setReading(false) : undefined}
      onClose={onClose}
      controls={
        many && (
          <>
            <span class="dt-count dt-step">{at < 0 ? "" : `${at + 1} / ${rows.length}`}</span>
            <button type="button" class="dt-pill icon dt-step" aria-label="Previous" title="Previous (↑)" disabled={at <= 0} onClick={() => step(-1)}>
              <Chevron d="up" />
            </button>
            <button type="button" class="dt-pill icon dt-step" aria-label="Next" title="Next (↓)" disabled={at >= rows.length - 1} onClick={() => step(1)}>
              <Chevron d="down" />
            </button>
          </>
        )
      }
    >
      <div class="dt-cols">
        {many && (
          <aside class="dt-rail">
            <h2 class="dt-title" title={sources.title}>
              {all.length.toLocaleString("en-US")} {noun}s
            </h2>
            <p class="dt-intro">{sources.intro}</p>
            {all.length > 8 && (
              <>
                <input type="search" class="dt-search" placeholder="Search" aria-label="Search this list" value={query} onInput={(e) => setQuery(e.currentTarget.value)} />
                <div class="dt-tiles">
                  {filters.map((f, i) => {
                    const k = all.filter(f.keep).length;
                    return (
                      k > 0 && (
                        <button key={f.label} type="button" class="dt-tile" aria-pressed={filter === i} onClick={() => pickFilter(i)}>
                          <span>{f.label}</span>
                          <b>{k}</b>
                        </button>
                      )
                    );
                  })}
                </div>
              </>
            )}
            <div ref={list} class="dt-list">
              {shown.map((g) => (
                <section key={g.title}>
                  {groups.length > 1 && g.title && <h3 class="dt-group">{g.title}</h3>}
                  {g.rows.map((r) => {
                    const s = status(r.x);
                    return (
                      <button
                        key={r.key}
                        type="button"
                        class="dt-row"
                        title={textOf(r.x)}
                        aria-current={r.key === picked.key ? "true" : undefined}
                        onClick={() => {
                          setPicked(r);
                          setReading(true);
                        }}
                      >
                        <span class="n">{String(++number).padStart(2, "0")}</span>
                        <span class="t">{textOf(r.x)}</span>
                        <span class="m">
                          <span class="d">{shortDate(r.x.firstDate)}</span>
                          <span class={`s ${s.tone}`}>{s.label}</span>
                        </span>
                      </button>
                    );
                  })}
                </section>
              ))}
              {rows.length === 0 && <p class="dt-empty">Nothing matches. Clear the search or pick All.</p>}
            </div>
          </aside>
        )}
        <div ref={read} class="dt-read">
          <div key={picked.x.id} class="dt-doc">
            <Pass x={picked.x} report={report} note={notes.get(picked.x.id)} onJump={jump} onOpen={openOther} />
            <Names.Provider value={names}>
              <Thread x={picked.x} />
            </Names.Provider>
          </div>
        </div>
      </div>
    </Dialog>
  );
}
