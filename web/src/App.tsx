import { useEffect, useState } from "preact/hooks";
import type { Report } from "./contract/report";
import { loadReport } from "./data/load";
import { Explorer } from "./explorer/Explorer";
import { Review } from "./review/Review";
import { Story } from "./story/Story";

type State = { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; report: Report };

export function App() {
  // The review page has no report inside: it asks the local review server.
  return document.documentElement.dataset.view === "review" ? <Review /> : <WithReport />;
}

function WithReport() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    loadReport()
      .then(({ report }) => setState({ kind: "ready", report }))
      .catch((e: unknown) => setState({ kind: "error", message: e instanceof Error ? e.message : String(e) }));
  }, []);

  // The page shows its own "Opening your report…" screen (in index.html) until the report is ready.
  useEffect(() => {
    if (state.kind !== "loading") document.getElementById("boot")?.remove();
  }, [state.kind]);

  if (state.kind === "loading") return null;
  if (state.kind === "error")
    return (
      <div class="fixed inset-0 grid place-items-center p-6">
        <p class="max-w-sm text-center text-sm leading-relaxed text-[#c5d3de]">{state.message}</p>
      </div>
    );
  // One bundle, two pages: index.html is the explorer, story.html the story.
  return document.documentElement.dataset.view === "explorer" ? <Explorer report={state.report} /> : <Story report={state.report} />;
}
