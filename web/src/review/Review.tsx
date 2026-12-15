import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { blocks } from "../story/detail/markdown";
import { readQuote } from "../story/detail/quote";
import { RichText } from "../story/detail/RichText";
import { STATUS_TITLE } from "../story/status";
import { AREA_TITLE, STATUS_SHORT } from "../words";
import {
  type Action,
  counts,
  type Item,
  type ItemType,
  listed,
  mergeOps,
  nameOf,
  nextAfter,
  place,
  restoreOf,
  SHOW_WORD,
  type Show,
  STANCE_WORD,
  STATUS_WORD,
  settleWords,
  TYPE_WORD,
  TYPES,
} from "./model";
import "../explorer/explorer.css";
import "./review.css";

const TOKEN = document.querySelector<HTMLMetaElement>('meta[name="sovittu-token"]')?.content ?? "";

async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Sovittu-Token": TOKEN, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j as T;
}

/** A saved message, "Name: text", drawn the way Slack shows it: its marks read, never run as HTML. */
function Quote({ text, names }: { text: string; names: ReadonlySet<string> }) {
  const q = readQuote(text);
  if (q.kind === "event")
    return (
      <blockquote class="rv-quote">
        <b class="rv-who">{q.author}</b>
        <p>
          {q.verb[0].toUpperCase() + q.verb.slice(1)} {q.noun} {q.ref}
          {q.ref ? ": " : ""}
          {q.title}
        </p>
      </blockquote>
    );
  return (
    <blockquote class="rv-quote">
      {q.author && <b class="rv-who">{q.author}</b>}
      {q.kind === "write-up" && (
        <p>
          <strong>
            {q.label}: {q.title}
          </strong>
        </p>
      )}
      <RichText blocks={blocks(q.body, names)} />
      {q.cut && <p class="rv-cut">(shortened)</p>}
    </blockquote>
  );
}

/** One step back: what it was, and the actions that undo it. */
interface Undo {
  label: string;
  steps: Action[];
}

export function Review() {
  const [items, setItems] = useState<Item[] | null>(null);
  const [type, setType] = useState<ItemType>("decision");
  const [show, setShow] = useState<Show>("pending");
  const [q, setQ] = useState("");
  const [cur, setCur] = useState<string | null>(null);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [kept, setKept] = useState<Set<string>>(new Set());
  const [undo, setUndo] = useState<Undo[]>([]);
  const [note, setNote] = useState<{ text: string; error?: boolean } | null>(null);
  const [splitting, setSplitting] = useState<Set<string> | null>(null);
  const [reading, setReading] = useState(false); // phones: the item, not the list
  const [busy, setBusy] = useState(false);
  const search = useRef<HTMLInputElement>(null);

  useEffect(() => {
    call<{ items: Item[] }>("/api/items")
      .then((j) => setItems(j.items))
      .catch((e: Error) => setNote({ text: e.message, error: true }));
    document.getElementById("boot")?.remove();
  }, []);

  const list = useMemo(() => (items ? listed(items, type, show, q, kept) : []), [items, type, show, q, kept]);
  const n = useMemo(() => (items ? counts(items) : null), [items]);
  // Names the page knows, so "@First Last" in a message reads as one person.
  const people = useMemo(() => new Set((items ?? []).flatMap((i) => i.mentions.map((m) => m.by)).filter(Boolean)), [items]);
  const item = list.find((i) => i.id === cur) ?? null;
  // Changing the view starts it afresh: what you acted on leaves the "To review" list.
  useEffect(() => setKept(new Set()), [type, show]);
  useEffect(() => setPicked(new Set()), [type]);
  // Picks of this type, in list order (picked items a search hides still count, after the visible ones).
  const pickedHere = useMemo(() => {
    if (!items) return [];
    const mine = items.filter((i) => i.type === type && picked.has(i.id));
    const pos = new Map(list.map((i, k) => [i.id, k]));
    return mine.sort((a, b) => (pos.get(a.id) ?? 1e9) - (pos.get(b.id) ?? 1e9));
  }, [items, type, picked, list]);
  const listRef = useRef<HTMLElement>(null);
  const paneRef = useRef<HTMLElement>(null);
  // The current row stays in sight, and an item opens at its top.
  useEffect(() => {
    listRef.current?.querySelector(".cur")?.scrollIntoView({ block: "nearest" });
    // The page scrolls, not the pane: bring the item's top back when it is above the window.
    const top = paneRef.current?.getBoundingClientRect().top ?? 0;
    if (top < 0) scrollBy({ top });
  }, [cur]);
  // A note clears itself after a while; an error stays until dismissed.
  useEffect(() => {
    if (!note || note.error) return;
    const t = setTimeout(() => setNote(null), 7000);
    return () => clearTimeout(t);
  }, [note]);
  useEffect(() => {
    if (!list.some((i) => i.id === cur)) setCur(list[0]?.id ?? null);
  }, [list, cur]);
  useEffect(() => setSplitting(null), [cur]);

  async function run(actions: Action[], undoAs: Undo | null, after?: () => void) {
    if (busy) return;
    setBusy(true);
    try {
      let got: { items: Item[] } | null = null;
      for (const a of actions) got = await call<{ items: Item[] }>("/api/action", a);
      if (got) setItems(got.items);
      if (undoAs) {
        setUndo((u) => [...u.slice(-49), undoAs]);
        setNote({ text: undoAs.label });
      }
      after?.();
    } catch (e) {
      setNote({ text: (e as Error).message, error: true });
    } finally {
      setBusy(false);
    }
  }

  const decide = (i: Item, status: "confirmed" | "rejected") =>
    run(
      [{ action: status === "confirmed" ? "confirm" : "reject", ids: [i.id] }],
      { label: `${status === "confirmed" ? "Confirmed" : "Rejected"} “${nameOf(i)}”`, steps: restoreOf([i]) },
      () => {
        setKept((k) => new Set(k).add(i.id));
        setCur(nextAfter(list, i.id));
      },
    );

  const settle = (i: Item, v: boolean | null) =>
    run(
      [{ action: v === null ? "unmark" : v ? "settled" : "unsettled", ids: [i.id] }],
      { label: `${v === null ? "Left to Sovittu" : (settleWords(i.type)?.[v ? "yes" : "no"] ?? "")} “${nameOf(i)}”`, steps: restoreOf([i]) },
    );

  const merge = () => {
    const ids = pickedHere.map((i) => i.id); // the first one stays
    if (ids.length < 2 || !items) return;
    const before = items.filter((i) => ids.includes(i.id));
    run([{ action: "merge", ids }], { label: `Merged ${ids.length} into one`, steps: [{ action: "take_back", ops: mergeOps(ids) }, ...restoreOf(before)] }, () => {
      setPicked(new Set());
      setCur(ids[0]);
    });
  };

  const split = (i: Item) => {
    const members = [...(splitting ?? [])];
    if (!members.length || members.length === i.mentions.length) return;
    run([{ action: "split", id: i.id, members }], { label: `Moved ${members.length} mention${members.length === 1 ? "" : "s"} to a new item`, steps: [{ action: "take_back", ops: [["split", i.id, members]] }] }, () =>
      setSplitting(null),
    );
  };

  const confirmRest = () => {
    if (!items || !n) return;
    const pending = items.filter((i) => i.status === "pending");
    if (!pending.length || !window.confirm(`Confirm all ${pending.length} items not reviewed yet, of every type? You can undo it.`)) return;
    run([{ action: "confirm_pending" }], { label: `Confirmed ${pending.length} not reviewed`, steps: restoreOf(pending) });
  };

  const back = () => {
    const last = undo.at(-1);
    if (!last || busy) return;
    // The entry goes only once undone: a failed undo can be tried again.
    run(last.steps, null, () => {
      setUndo((u) => (u.at(-1) === last ? u.slice(0, -1) : u));
      setNote({ text: `Undone: ${last.label}` });
    });
  };

  const build = () => {
    setBusy(true);
    call<{ report: string; opened?: boolean }>("/api/build", {})
      .then((r) => setNote({ text: r.opened ? `Report built and opened in a new tab: ${r.report}` : `Report built: ${r.report}` }))
      .catch((e: Error) => setNote({ text: e.message, error: true }))
      .finally(() => setBusy(false));
  };

  const move = (d: 1 | -1) => {
    const at = list.findIndex((i) => i.id === cur);
    const to = list[Math.min(list.length - 1, Math.max(0, at + d))];
    if (to) setCur(to.id);
  };

  // Keys: j/k or the arrows move, y confirms, n rejects, s cycles settled, x picks for a merge, u undoes, / searches.
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      const typing = t && /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && (t as HTMLInputElement).type !== "checkbox";
      if (e.metaKey || e.ctrlKey || e.altKey || typing) return;
      const k = e.key;
      if (k === "j") move(1);
      else if (k === "k") move(-1);
      else if (k === "y" && item) decide(item, "confirmed");
      else if (k === "n" && item) decide(item, "rejected");
      else if (k === "s" && item && settleWords(item.type)) settle(item, item.settled === null ? true : item.settled ? false : null);
      else if (k === "x" && item) setPicked((p) => (p.has(item.id) ? new Set([...p].filter((x) => x !== item.id)) : new Set(p).add(item.id)));
      else if (k === "u") back();
      else if (k === "/") search.current?.focus();
      else return;
      e.preventDefault();
    };
    addEventListener("keydown", on);
    return () => removeEventListener("keydown", on);
  });

  if (!items || !n)
    return (
      <div class="ex rv">
        <p class="rv-empty">{note?.text ?? "Loading what audit found…"}</p>
      </div>
    );

  const all = items.length;
  const done = all - TYPES.reduce((s, t) => s + n[t].pending, 0);
  const settleW = item && settleWords(item.type);
  // Items you acted on stay listed (see `listed`) even when they no longer match the filter.
  const stays = show === "all" ? 0 : list.filter((i) => i.status !== show).length;

  return (
    <div class={`ex rv${reading ? " reading" : ""}`}>
      <header class="rv-top">
        <div class="rv-title">
          <b>Review</b>
          <span>
            {done.toLocaleString("en-US")} of {all.toLocaleString("en-US")} reviewed
          </span>
          <i class="rv-progress" aria-hidden="true">
            <i style={{ width: `${(100 * done) / Math.max(1, all)}%` }} />
          </i>
        </div>
        <div class="rv-tools">
          <button type="button" class="rv-ghost" onClick={back} disabled={!undo.length || busy} title="Undo (u)">
            Undo
          </button>
          <button type="button" class="rv-ghost" onClick={confirmRest} disabled={busy || done === all}>
            Confirm the rest…
          </button>
          <button type="button" class="ex-play" onClick={build} disabled={busy}>
            Build report
          </button>
        </div>
      </header>

      <div class="rv-bar">
        <div class="ex-tabs" role="tablist" aria-label="What to review">
          {TYPES.map((t) => (
            <button key={t} type="button" role="tab" aria-selected={type === t} class={type === t ? "on" : undefined} onClick={() => setType(t)}>
              {TYPE_WORD[t].many} <span>{n[t].pending ? `${n[t].pending} to review` : "done"}</span>
            </button>
          ))}
        </div>
        <div class="rv-show" role="group" aria-label="Show">
          {(Object.keys(SHOW_WORD) as Show[]).map((s) => (
            <button key={s} type="button" class={show === s ? "on" : undefined} aria-pressed={show === s} onClick={() => setShow(s)}>
              {SHOW_WORD[s]} <span>{s === "all" ? n[type].pending + n[type].confirmed + n[type].rejected : n[type][s]}</span>
            </button>
          ))}
        </div>
        <label class="ex-search">
          <input ref={search} type="search" placeholder={`Search ${TYPE_WORD[type].many.toLowerCase()}`} value={q} onInput={(e) => setQ(e.currentTarget.value)} aria-label="Search" />
        </label>
      </div>

      <div class="rv-body">
        <section class="rv-list" ref={listRef} aria-label={TYPE_WORD[type].many}>
          <div class="rv-list-head">
            {pickedHere.length > 1 && (
              <div class="rv-merge">
                <span>{pickedHere.length} picked: the first stays, the others join it</span>
                <button type="button" class="ex-play" onClick={merge} disabled={busy}>
                  Merge {pickedHere.length}
                </button>
                <button type="button" class="ex-clear" onClick={() => setPicked(new Set())}>
                  Clear
                </button>
              </div>
            )}
            {stays > 0 && (
              <div class="rv-kept" role="status">
                <span>
                  {stays === list.length && show === "pending" && !q ? `Every ${TYPE_WORD[type].one} is reviewed. ` : ""}
                  {stays === 1 ? "The one you just reviewed stays" : `The ${stays} you just reviewed stay`} here until you change the view.
                </span>
                <button type="button" class="ex-clear" onClick={() => setKept(new Set())}>
                  Hide
                </button>
              </div>
            )}
          </div>
          {list.length === 0 && (
            <p class="rv-empty">{q.trim() ? `No ${TYPE_WORD[type].many.toLowerCase()} here match “${q.trim()}”.` : show === "pending" ? `Every ${TYPE_WORD[type].one} is reviewed.` : "Nothing here."}</p>
          )}
          <ul>
            {list.map((i) => (
              <li key={i.id} class={`${i.id === cur ? "cur " : ""}${show !== "all" && i.status !== show ? "kept " : ""}st-${i.status}`}>
                <input type="checkbox" checked={picked.has(i.id)} aria-label={`Pick ${nameOf(i)} to merge`} title="Pick to merge (x)" onChange={() => setPicked((p) => (p.has(i.id) ? new Set([...p].filter((x) => x !== i.id)) : new Set(p).add(i.id)))} />
                <button
                  type="button"
                  onClick={() => {
                    setCur(i.id);
                    setReading(true);
                  }}
                >
                  <strong>{nameOf(i)}</strong>
                  {i.line && i.line !== i.title && <span>{i.line}</span>}
                  <small>
                    {[i.area && AREA_TITLE[i.area], i.date].filter(Boolean).join(" · ")}
                  </small>
                </button>
                <em class={`rv-state st-${i.status}`}>{STATUS_WORD[i.status]}</em>
              </li>
            ))}
          </ul>
        </section>

        <section class="rv-item" ref={paneRef}>
          <button type="button" class="rv-back" onClick={() => setReading(false)}>
            ‹ All {TYPE_WORD[type].many.toLowerCase()}
          </button>
          {item ? (
            <>
              <p class="ex-lab">
                {[TYPE_WORD[item.type].one, item.area && AREA_TITLE[item.area], item.date, ...item.channels.slice(0, 2).map(place)].filter(Boolean).join(" · ")}
                {item.channels.length > 2 ? ` +${item.channels.length - 2}` : ""}
              </p>
              <h1>{nameOf(item)}</h1>
              <p class="rv-statement">{item.statement}</p>
              <div class="rv-facts">
                <em class={`rv-state st-${item.status}`}>{STATUS_WORD[item.status]}</em>
                {item.proof && (
                  <span class={`ex-pill s-${item.proof}`} title={STATUS_TITLE[item.proof]}>
                    {item.proof === "outside" && item.evidence ? item.evidence : STATUS_SHORT[item.proof]}
                  </span>
                )}
                {item.reopenings > 0 && <span class="rv-fact">Reopened {item.reopenings}×</span>}
                {item.conflicts.length > 0 && <span class="rv-fact">In a possible clash</span>}
                {item.who && <span class="rv-fact">{item.who}</span>}
                {item.due && <span class="rv-fact">Due {item.due}</span>}
              </div>

              {settleW && (
                <div class="rv-settle" role="group" aria-label="Settled">
                  <span>Is it settled?</span>
                  {([
                    [true, settleW.yes],
                    [false, settleW.no],
                    [null, "Let Sovittu tell"],
                  ] as const).map(([v, word]) => (
                    <button key={String(v)} type="button" aria-pressed={item.settled === v} class={item.settled === v ? "on" : undefined} onClick={() => item.settled !== v && settle(item, v)} disabled={busy}>
                      {word}
                    </button>
                  ))}
                </div>
              )}

              <div class="rv-said">
                <div class="rv-said-head">
                  <h2>
                    Where it was said <span>{item.mentions.length}</span>
                  </h2>
                  {item.mentions.length > 1 &&
                    (splitting ? (
                      <span class="rv-split">
                        <button type="button" class="ex-play" onClick={() => split(item)} disabled={busy || !splitting.size || splitting.size === item.mentions.length}>
                          Move {splitting.size || ""} to a new item
                        </button>
                        <button type="button" class="ex-clear" onClick={() => setSplitting(null)}>
                          Cancel
                        </button>
                      </span>
                    ) : (
                      <button type="button" class="ex-clear" onClick={() => setSplitting(new Set())}>
                        These aren’t one {TYPE_WORD[item.type].one}…
                      </button>
                    ))}
                </div>
                <ol>
                  {item.mentions.map((m) => (
                    <li key={m.id}>
                      {splitting && (
                        <input
                          type="checkbox"
                          aria-label="Move this mention to a new item"
                          checked={splitting.has(m.id)}
                          onChange={() => setSplitting((s) => (s?.has(m.id) ? new Set([...s].filter((x) => x !== m.id)) : new Set(s).add(m.id)))}
                        />
                      )}
                      <div>
                        <p class="rv-mention">
                          <b>{STANCE_WORD[m.stance] ?? m.stance}</b> {m.date} · {place(m.channel)}
                          {m.by ? ` · ${m.by}` : ""}
                        </p>
                        <p>{m.statement}</p>
                        {m.quotes.map((t, k) => (
                          <Quote key={k} text={t} names={people} />
                        ))}
                      </div>
                    </li>
                  ))}
                </ol>
              </div>

              <div class="rv-actions">
                <button type="button" class={`rv-yes${item.status === "confirmed" ? " on" : ""}`} onClick={() => decide(item, "confirmed")} disabled={busy}>
                  Confirm <kbd>y</kbd>
                </button>
                <button
                  type="button"
                  class={`rv-no${item.status === "rejected" ? " on" : ""}`}
                  title={`Not a ${TYPE_WORD[item.type].one}: left out of every number`}
                  onClick={() => decide(item, "rejected")}
                  disabled={busy}
                >
                  Reject <kbd>n</kbd>
                </button>
                <button type="button" class="rv-ghost" onClick={() => move(1)}>
                  Next <kbd>j</kbd>
                </button>
              </div>
            </>
          ) : (
            <p class="rv-empty">{list.length ? "Pick an item on the left." : show === "pending" && !q.trim() ? "Nothing left to review here. Pick another tab, or Build report." : "Nothing to show."}</p>
          )}
        </section>
      </div>

      {note && (
        <div class={`rv-note${note.error ? " error" : ""}`} role="status">
          <span>{note.text}</span>
          {!note.error && undo.length > 0 && note.text === undo.at(-1)?.label && (
            <button type="button" onClick={back} disabled={busy}>
              Undo <kbd>u</kbd>
            </button>
          )}
          <button type="button" aria-label="Dismiss" onClick={() => setNote(null)}>
            ×
          </button>
        </div>
      )}
    </div>
  );
}
