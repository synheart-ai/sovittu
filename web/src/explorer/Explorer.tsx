import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import type { Area, Decision, ProofStatus, Question, Report } from "../contract/report";
import { Dialog, type Face } from "../story/detail/Dialog";
import { Records } from "../story/detail/Records";
import { Thread } from "../story/detail/Thread";
import type { CardSources } from "../story/sources";
import { STATUS_TITLE } from "../story/status";
import { AREA_TITLE, STATUS_SHORT } from "../words";
import { EMPTY, FLAG_TITLE, fromHash, monthsOf, PAGE, pick, rowsOf, TABS, toHash, type Flag, type Query, type Row, type Tab } from "./model";
import "../story/detail/dialog.css";
import "./explorer.css";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const n = (k: number) => k.toLocaleString("en-US");
const day = (iso: string) => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
const monthName = (ym: string) => `${MONTHS[Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}`;

const TAB_TITLE: Record<Tab, string> = { decisions: "Decisions", commitments: "Commitments", questions: "Questions", shipped: "Shipped" };


const FACE: Face = { no: "", name: "Explorer", bg: "var(--c-soft)" };

/** A question shaped as a decision, so the story's thread of messages can show what was said. */
const asEntry = (q: Question): Decision => ({
  id: q.id, subject: q.subject, statement: q.statement, scope: q.area ?? "", firstDate: q.firstDate, channels: q.channels,
  state: q.open ? "open" : "settled", reopenings: [], evidence: { state: "none", sources: [] }, sources: q.sources, reviewed: q.reviewed,
});

export function Explorer({ report }: { report: Report }) {
  const [q, setQ] = useState<Query>(() => fromHash(location.hash));
  const tabsRef = useScrollHint<HTMLDivElement>();
  // Narrow phones share the search row with sort: "Search", since the tab above says what is searched.
  const narrow = useMedia("(max-width: 560px)");
  const [open, setOpen] = useState<Row | null>(null);
  const search = useRef<HTMLInputElement>(null);
  const all = useMemo(() => rowsOf(report), [report]);
  // A tab this report doesn't have (an older report, or a link from another one) shows decisions.
  const tab: Tab = all[q.tab].length || q.tab === "decisions" ? q.tab : "decisions";
  const got = useMemo(() => pick(all[tab], { ...q, tab }, report.period), [all, q, tab, report.period]);
  const bar = useRef<HTMLDivElement>(null);
  const root = useRef<HTMLDivElement>(null);
  const m = report.metrics;

  // The view lives in the address: a reload, a bookmark or a sent link lands on it.
  // A page past the end (fewer results now) is put right there too.
  useEffect(() => {
    if (got.page !== q.page || tab !== q.tab) setQ({ ...q, tab, page: got.page });
  }, [got.page, tab]);
  // The filter column sticks just under the bar, however many rows the bar wraps to.
  useEffect(() => {
    const el = bar.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => root.current?.style.setProperty("--ex-bar-h", `${el.offsetHeight}px`));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    const want = toHash(q);
    if (want !== location.hash && !(want === "" && location.hash === "")) history.replaceState(null, "", want || location.pathname);
  }, [q]);
  useEffect(() => {
    const on = () => setQ(fromHash(location.hash));
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  // "/" jumps to the search box, as in most lists.
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      if (e.key === "/" && !open && !(t && /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) {
        e.preventDefault();
        search.current?.focus();
      }
    };
    addEventListener("keydown", on);
    return () => removeEventListener("keydown", on);
  }, [open]);

  const set = (part: Partial<Query>) => setQ((old) => ({ ...old, page: 1, ...part }));
  const toggle = <K extends "area" | "status" | "flag" | "month">(k: K, v: Query[K]) => set({ [k]: q[k] === v ? "" : v } as Partial<Query>);
  const filtered = q.q || q.area || q.status || q.flag || q.month;

  const ev = m.evidence.decisions;
  const checkable = ev.checkable ?? 0;
  const share = checkable ? Math.round((ev.found / checkable) * 100) : null;
  const pastDue = m.commitments.overdueNoEvidence;
  const byId = useMemo(() => new Map(report.decisions.map((d) => [d.id, d])), [report]);
  const settle = m.threeToSettle.map((id) => byId.get(id)).filter((d): d is Decision => !!d);
  const peak = Math.max(1, ...got.months.map(([, c]) => c));
  const counts: Record<Tab, number> = { decisions: all.decisions.length, commitments: all.commitments.length, questions: all.questions.length, shipped: all.shipped.length };

  const go = (part: Partial<Query>) => {
    setQ({ ...EMPTY, ...part });
    document.getElementById("ex-list")?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };

  return (
    <div class="ex" ref={root}>
      {report.workspace.sample && (
        <p class="ex-sample">
          <strong>Sample report.</strong> {report.workspace.name} is a made-up company: everything here is what Sovittu
          found in its made-up Slack messages.
        </p>
      )}
      <header class="ex-hero">
        <div class="ex-wrap">
          <div class="ex-top">
            <p class="ex-lab">
              {report.workspace.name} · {day(report.period.since)} – {day(report.period.until)} {report.period.until.slice(0, 4)}
            </p>
            <a class="ex-play" href="story.html">
              <i aria-hidden="true">
                <svg viewBox="0 0 12 12" width="12" height="12"><path d="M3.4 1.8v8.4L10.4 6z" fill="currentColor" /></svg>
              </i>
              Play the story
            </a>
          </div>
          <h1 class="ex-h1">
            {n(m.decisionsMade)} decisions.
            {share !== null && (
              <>
                {" "}
                <span>{share}% carried out.</span>
              </>
            )}
          </h1>
          <p class="ex-sub">
            {share !== null
              ? `Of the ${n(checkable)} decisions whose proof could be checked, ${n(ev.found)} were carried out. `
              : ""}
            {report.review && report.review.notReviewed > 0
              ? `${n(report.review.notReviewed)} items aren’t reviewed yet` +
                (report.workspace.sample ? ": this is what the model found." : ": run sovittu review to confirm them.")
              : "Every item here was confirmed in review."}
          </p>
          <div class="ex-stats">
            <Stat label="Still open" value={m.decisionDebt.open} onClick={() => go({ flag: "open" })} />
            <Stat label="Reopened" value={m.reopened.decisions} onClick={() => go({ flag: "reopened", sort: "reopened" })} />
            <Stat label="In a possible clash" value={all.decisions.filter((r) => r.flags.includes("clash")).length} onClick={() => go({ flag: "clash" })} />
            <Stat
              label={pastDue ? "Promises past due" : "Promises made"}
              value={pastDue || m.commitments.made}
              onClick={() => go({ tab: "commitments", ...(pastDue ? { flag: "overdue" as Flag } : {}) })}
            />
          </div>
        </div>
      </header>

      {settle.length > 0 && (
        <section class="ex-wrap ex-settle" aria-labelledby="ex-settle-h">
          <h2 id="ex-settle-h" class="ex-lab">Settle these first</h2>
          <ol>
            {settle.map((d, i) => (
              <li key={d.id}>
                <button type="button" class="ex-ticket" onClick={() => setOpen(rowFor(all, d.id))}>
                  <b class="ex-no">{i + 1}</b>
                  <span>
                    <strong>{d.title ?? d.subject}</strong>
                    <small>
                      {d.reopenings.length ? `Reopened ${d.reopenings.length}×` : "In a possible clash"} · since {day(d.firstDate)}
                    </small>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </section>
      )}

      <main id="ex-list" class="ex-wrap ex-main">
        <div class="ex-bar" ref={bar}>
          <div class="ex-tabs" ref={tabsRef} role="tablist" aria-label="What to list">
            {TABS.filter((t) => counts[t] > 0 || t === "decisions").map((t) => (
              <button key={t} type="button" role="tab" aria-selected={tab === t} class={tab === t ? "on" : undefined} onClick={() => setQ({ ...EMPTY, tab: t, q: q.q })}>
                {TAB_TITLE[t]} <span>{n(counts[t])}</span>
              </button>
            ))}
          </div>
          <label class="ex-search">
            <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="4.6" fill="none" stroke="currentColor" stroke-width="1.8" /><path d="m10.6 10.6 3.2 3.2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" /></svg>
            <input ref={search} type="search" placeholder={narrow ? "Search" : `Search ${TAB_TITLE[tab].toLowerCase()}`} value={q.q} onInput={(e) => set({ q: e.currentTarget.value })} aria-label="Search" />
            {!q.q && <kbd aria-hidden="true">/</kbd>}
          </label>
          <span class="ex-sort">
            <select value={q.sort} aria-label="Sort" onChange={(e) => set({ sort: e.currentTarget.value as Query["sort"] })}>
              <option value="new">Newest first</option>
              <option value="old">Oldest first</option>
              {(tab === "decisions" || tab === "questions") && <option value="reopened">{tab === "questions" ? "Most asked" : "Most reopened"}</option>}
            </select>
            <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" /></svg>
          </span>
        </div>

        <div class="ex-months" role="group" aria-label="By month">
          {got.months.map(([ym, c]) => (
            <button
              key={ym}
              type="button"
              class={q.month === ym ? "on" : q.month ? "dim" : undefined}
              aria-pressed={q.month === ym}
              title={`${monthName(ym)}: ${n(c)}`}
              aria-label={`${monthName(ym)}: ${n(c)}`}
              onClick={() => toggle("month", ym)}
            >
              <i style={{ height: `${Math.max(c ? 6 : 2, (c / peak) * 100)}%` }} />
              <span>{MONTHS[Number(ym.slice(5, 7)) - 1].slice(0, monthsOf(report.period).length > 12 ? 1 : 3)}</span>
            </button>
          ))}
        </div>

        <div class={`ex-body${got.flags.length + got.statuses.length + got.areas.length ? "" : " bare"}`}>
          <aside class="ex-facets" aria-label="Filters" hidden={!(got.flags.length + got.statuses.length + got.areas.length)}>
            {got.flags.length > 0 && (
              <Chips title="Show" items={got.flags.map(([f, c]) => ({ key: f, label: FLAG_TITLE[f], count: c, on: q.flag === f }))} onPick={(f) => toggle("flag", f as Flag)} />
            )}
            {got.statuses.length > 0 && (
              <Chips title="Proof" items={got.statuses.map(([s, c]) => ({ key: s, label: STATUS_SHORT[s], hint: STATUS_TITLE[s], count: c, on: q.status === s, dot: s }))} onPick={(s) => toggle("status", s as ProofStatus)} />
            )}
            {got.areas.length > 0 && (
              <Chips title="Area" items={got.areas.map(([a, c]) => ({ key: a, label: AREA_TITLE[a], count: c, on: q.area === a }))} onPick={(a) => toggle("area", a as Area)} />
            )}
          </aside>

          <section class="ex-results">
            <p class="ex-count" aria-live="polite">
              <span>
                {got.total ? `${n((got.page - 1) * PAGE + 1)}–${n((got.page - 1) * PAGE + got.rows.length)} of ${n(got.total)}` : "Nothing matches"}
                {q.month ? ` · ${monthName(q.month)}` : ""}
              </span>
              {filtered && (
                <button type="button" class="ex-clear" onClick={() => setQ({ ...EMPTY, tab, sort: q.sort })}>
                  Clear filters
                </button>
              )}
            </p>
            {got.rows.length > 0 ? (
              <ul class="ex-rows">
                {got.rows.map((r) => (
                  <li key={r.id}>
                    <RowView r={r} onOpen={r.tab === "shipped" ? undefined : () => setOpen(r)} />
                  </li>
                ))}
              </ul>
            ) : (
              <div class="ex-none">
                <p>No {TAB_TITLE[tab].toLowerCase()} match these filters.</p>
                <button type="button" class="ex-clear" onClick={() => setQ({ ...EMPTY, tab })}>Show all</button>
              </div>
            )}
            {got.pages > 1 && <Pager page={got.page} pages={got.pages} onGo={(page) => { setQ({ ...q, page }); document.getElementById("ex-list")?.scrollIntoView(); }} />}
          </section>
        </div>
      </main>

      <footer class="ex-wrap ex-foot">
        <p>
          Read from {n(report.input.messages)} messages in {n(report.input.channels.length)} places. People were pseudonymized before any model read
          the text. This page works offline and holds names: keep it private.
        </p>
      </footer>

      {open && <Detail row={open} report={report} onClose={() => setOpen(null)} />}
    </div>
  );
}

function rowFor(all: Record<Tab, Row[]>, id: string): Row | null {
  return all.decisions.find((r) => r.id === id) ?? null;
}

function Stat({ label, value, onClick }: { label: string; value: number; onClick: () => void }) {
  return (
    <button type="button" class="ex-stat" onClick={onClick} disabled={!value}>
      <b>{n(value)}</b>
      <span>{label}</span>
    </button>
  );
}

/** Whether a media query matches, kept current as the window changes. */
function useMedia(query: string) {
  const [on, setOn] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const mq = matchMedia(query);
    const change = () => setOn(mq.matches);
    mq.addEventListener("change", change);
    change();
    return () => mq.removeEventListener("change", change);
  }, [query]);
  return on;
}

/**
 * For a row that scrolls sideways: adds the class "more" while items are hidden past its right
 * edge, so the CSS can fade that edge. Without it, a chip cut off at the edge looks like a mistake.
 */
function useScrollHint<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const check = () => el.classList.toggle("more", el.scrollLeft + el.clientWidth < el.scrollWidth - 2);
    const sized = new ResizeObserver(check);
    sized.observe(el);
    const changed = new MutationObserver(check);
    changed.observe(el, { childList: true, subtree: true, characterData: true });
    el.addEventListener("scroll", check, { passive: true });
    check();
    return () => {
      sized.disconnect();
      changed.disconnect();
      el.removeEventListener("scroll", check);
    };
  }, []);
  return ref;
}

function Chips({ title, items, onPick }: { title: string; items: { key: string; label: string; hint?: string; count: number; on: boolean; dot?: string }[]; onPick: (key: string) => void }) {
  const row = useScrollHint<HTMLDivElement>();
  return (
    <div class="ex-chips" role="group" aria-label={title}>
      <h3 class="ex-lab">{title}</h3>
      <div ref={row}>
        {items.map((x) => (
          <button key={x.key} type="button" class={x.on ? "on" : undefined} aria-pressed={x.on} title={x.hint} onClick={() => onPick(x.key)}>
            {x.dot && <i class={`ex-dot s-${x.dot}`} aria-hidden="true" />}
            {x.label}
            <span>{n(x.count)}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function RowView({ r, onOpen }: { r: Row; onOpen?: () => void }) {
  const body = (
    <>
      <span class="ex-row-main">
        <strong>{r.title}</strong>
        {r.line && <span class="ex-row-line">{r.line}</span>}
        <small>
          {[r.area && AREA_TITLE[r.area], day(r.date), r.channel && (r.tab === "shipped" || r.channel.includes("/") ? r.channel : `#${r.channel.replace(/^#/, "")}`)].filter(Boolean).join(" · ")}
          {r.reopened > 0 && r.tab !== "shipped" ? ` · ${r.tab === "questions" ? `asked ${r.reopened + 1}×` : `reopened ${r.reopened}×`}` : ""}
          {r.flags.includes("unreviewed") ? " · not reviewed" : ""}
        </small>
      </span>
      {r.status && (
        <span class={`ex-pill s-${r.status}`} title={STATUS_TITLE[r.status]}>
          {STATUS_SHORT[r.status]}
        </span>
      )}
      {!r.status && r.tab === "questions" && <span class={`ex-pill ${r.flags.includes("open") ? "s-open" : "s-answered"}`}>{r.flags.includes("open") ? "Open" : "Answered"}</span>}
    </>
  );
  return onOpen ? (
    <button type="button" class="ex-row" onClick={onOpen}>
      {body}
    </button>
  ) : (
    <div class="ex-row">{body}</div>
  );
}

function Pager({ page, pages, onGo }: { page: number; pages: number; onGo: (p: number) => void }) {
  // First, last, and two either side of the current page; gaps shown as "…".
  const want = [...new Set([1, page - 2, page - 1, page, page + 1, page + 2, pages])].filter((p) => p >= 1 && p <= pages).sort((a, b) => a - b);
  const out: (number | "gap")[] = [];
  want.forEach((p, i) => {
    if (i && p - want[i - 1] > 1) out.push("gap");
    out.push(p);
  });
  return (
    <nav class="ex-pager" aria-label="Pages">
      <button type="button" disabled={page === 1} onClick={() => onGo(page - 1)} aria-label="Previous page">‹</button>
      {out.map((p, i) =>
        p === "gap" ? (
          <span key={`g${i}`} aria-hidden="true">…</span>
        ) : (
          <button key={p} type="button" class={p === page ? "on" : undefined} aria-current={p === page ? "page" : undefined} onClick={() => onGo(p)}>
            {p}
          </button>
        ),
      )}
      <button type="button" disabled={page === pages} onClick={() => onGo(page + 1)} aria-label="Next page">›</button>
    </nav>
  );
}

function Detail({ row, report, onClose }: { row: Row; report: Report; onClose: () => void }) {
  if (row.tab === "questions") {
    const q = (report.questions ?? []).find((x) => x.id === row.id);
    if (!q) return null;
    return (
      <Dialog card={0} face={{ ...FACE, name: "Question" }} label={row.title} size="single" onClose={onClose}>
        <div class="dt-cols">
          <div class="dt-read">
            <div class="dt-panel ex-q">
              <p class="ex-lab">{q.open ? "Open question" : "Answered later"} · asked {q.raised}× · {day(q.firstDate)}{q.lastDate !== q.firstDate ? ` – ${day(q.lastDate)}` : ""}</p>
              <h2>{q.statement}</h2>
              <Thread x={asEntry(q)} />
            </div>
          </div>
        </div>
      </Dialog>
    );
  }
  const entry = row.tab === "decisions" ? report.decisions.find((d) => d.id === row.id) : report.commitments.find((c) => c.id === row.id);
  if (!entry) return null;
  const sources: CardSources = {
    title: row.title,
    intro: "",
    groups: [{ title: row.area ? AREA_TITLE[row.area] : TAB_TITLE[row.tab], items: [{ key: entry.id, title: "what" in entry ? entry.what : entry.statement, entry }] }],
  };
  return <Records card={0} face={{ ...FACE, name: row.tab === "decisions" ? "Decision" : "Commitment" }} sources={sources} report={report} onClose={onClose} />;
}
