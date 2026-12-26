import { useCallback, useEffect, useState } from "react";

import { fetchHealth, type Health } from "../../lib/health";

const VIEW: Record<Health, { label: string; dot: string }> = {
  checking: { label: "Checking", dot: "bg-zinc-500" },
  ok: { label: "API and database reachable", dot: "bg-emerald-400" },
  "database-unreachable": { label: "API running, database unreachable", dot: "bg-amber-400" },
  "api-unreachable": { label: "API unreachable", dot: "bg-red-400" },
};

export function SystemStatus() {
  const [health, setHealth] = useState<Health>("checking");

  const check = useCallback((signal?: AbortSignal) => {
    setHealth("checking");
    void fetchHealth(signal).then((result) => {
      if (!signal?.aborted) setHealth(result);
    });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    check(controller.signal);
    return () => controller.abort();
  }, [check]);

  const view = VIEW[health];
  return (
    <section className="rounded-lg border border-zinc-800 bg-zinc-900 p-5">
      <h2 className="text-sm font-medium text-zinc-400">System status</h2>
      <p role="status" className="mt-3 flex items-center gap-3">
        <span aria-hidden className={`size-2.5 rounded-full ${view.dot}`} />
        {view.label}
      </p>
      <button
        type="button"
        onClick={() => check()}
        disabled={health === "checking"}
        className="mt-4 rounded-md border border-sky-500/50 px-3 py-1.5 text-sm text-sky-300 transition hover:bg-sky-500/10 disabled:opacity-50"
      >
        Check again
      </button>
    </section>
  );
}
