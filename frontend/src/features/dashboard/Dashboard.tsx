import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { Badge } from "../../components/Badge";
import { Button, Card, Problem } from "../../components/ui";
import {
  api,
  download,
  type Activity,
  type Control,
  type Drift,
  type Finding,
  type Organisation,
  type Repository,
  type TokenStatus,
} from "../../lib/api";
import { SystemStatus } from "../system/SystemStatus";

const STATUSES = ["PASS", "FAIL", "NEEDS_REVIEW", "STALE_EVIDENCE", "NOT_TESTED"];
const DAY = 24 * 60 * 60 * 1000;

export function Dashboard({ organisation }: { organisation: Organisation }) {
  const base = `/organisations/${organisation.id}`;
  const controls = useQuery({
    queryKey: ["controls", organisation.id, "/controls"],
    queryFn: () => api<Control[]>(`${base}/controls`),
  });
  const findings = useQuery({
    queryKey: ["findings", organisation.id, "/findings"],
    queryFn: () => api<Finding[]>(`${base}/findings`),
  });
  const drift = useQuery({
    queryKey: ["drift", organisation.id, "/drift?limit=5"],
    queryFn: () => api<Drift[]>(`${base}/drift?limit=5`),
  });
  const repositories = useQuery({
    queryKey: ["repositories", organisation.id, "/repositories"],
    queryFn: () => api<Repository[]>(`${base}/repositories`),
  });
  const token = useQuery({
    queryKey: ["github-token", organisation.id, "/github-token"],
    queryFn: () => api<TokenStatus>(`${base}/github-token`),
  });
  const activity = useQuery({
    queryKey: ["activity", organisation.id, "/integrity/activity"],
    queryFn: () => api<Activity[]>(`${base}/integrity/activity`),
  });
  const [busy, setBusy] = useState(false);
  const [reportError, setReportError] = useState<Error | null>(null);

  async function report() {
    setBusy(true);
    setReportError(null);
    try {
      await download(`${base}/reports`);
      await activity.refetch();
    } catch (error) {
      setReportError(error as Error);
    } finally {
      setBusy(false);
    }
  }

  const all = controls.data ?? [];
  const open = (findings.data ?? []).filter((f) => f.status !== "resolved");
  const monitored = (repositories.data ?? []).filter((r) => r.active);
  const failed = all.filter((c) => c.status === "FAIL");

  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-semibold">{organisation.name}</h1>
        {organisation.role !== "viewer" && (
          <span className="ml-auto">
            <Button onClick={report} disabled={busy}>
              {busy ? "Building report" : "Download PDF report"}
            </Button>
          </span>
        )}
      </div>
      <Problem error={reportError ?? controls.error ?? findings.error ?? repositories.error} />

      <Card title="Control status">
        {controls.isPending ? (
          <p className="text-sm text-zinc-400">Loading</p>
        ) : (
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {STATUSES.map((status) => (
              <div key={status} className="rounded-md border border-zinc-800 p-3">
                <dt>
                  <Badge value={status} />
                </dt>
                <dd className="mt-2 text-2xl">{all.filter((c) => c.status === status).length}</dd>
              </div>
            ))}
          </dl>
        )}
        {failed.length > 0 && (
          <ul className="mt-3 text-sm text-zinc-300">
            {failed.map((c) => (
              <li key={c.id}>
                {c.id} {c.title}
              </li>
            ))}
          </ul>
        )}
        <Link to="/controls" className="mt-3 inline-block text-sm text-sky-300 underline">
          All controls
        </Link>
      </Card>

      <Card title="Open findings">
        {findings.data && open.length === 0 && (
          <p className="text-sm text-zinc-400">No findings are open.</p>
        )}
        <ul>
          {open.slice(0, 5).map((f) => (
            <li key={f.id} className="flex flex-wrap gap-2 border-t border-zinc-800 py-2 text-sm">
              <Badge value={f.severity} />
              <span>{f.title}</span>
              <span className="text-zinc-500">{f.asset_name}</span>
            </li>
          ))}
        </ul>
        <Link to="/findings" className="text-sm text-sky-300 underline">
          All findings ({open.length} open)
        </Link>
      </Card>

      <Card title="Evidence and integrations">
        <ul className="text-sm">
          {repositories.data && monitored.length === 0 && (
            <li className="text-zinc-400">No repositories are monitored.</li>
          )}
          {monitored.map((r) => {
            const old =
              !r.last_attempt_at || Date.now() - new Date(r.last_attempt_at).getTime() > DAY;
            return (
              <li key={r.id} className="flex flex-wrap gap-2 py-1">
                <span>{r.name}</span>
                <span className={old ? "text-amber-300" : "text-zinc-500"}>
                  {r.last_attempt_at
                    ? `last collected ${new Date(r.last_attempt_at).toLocaleString()}`
                    : "never collected"}
                </span>
              </li>
            );
          })}
        </ul>
        {token.data && (
          <p className="mt-2 text-sm text-zinc-400">
            GitHub token: {token.data.connected ? `connected as ${token.data.login}` : "not connected"}
          </p>
        )}
      </Card>

      <Card title="Recent changes">
        {drift.data && drift.data.length === 0 && (
          <p className="text-sm text-zinc-400">No changes have been detected.</p>
        )}
        <ul className="text-sm">
          {drift.data?.map((d) => (
            <li key={d.id} className="border-t border-zinc-800 py-2">
              {d.asset_name}: {d.field.replaceAll("_", " ")}{" "}
              <span className="text-zinc-500">{new Date(d.detected_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
        <Link to="/drift" className="text-sm text-sky-300 underline">
          Change timeline
        </Link>
      </Card>

      <Card title="Activity">
        <Problem error={activity.error} />
        {activity.data && activity.data.length === 0 && (
          <p className="text-sm text-zinc-400">Nothing recorded yet.</p>
        )}
        <ul className="text-xs text-zinc-400">
          {activity.data?.map((a) => (
            <li key={a.seq} className="flex gap-3 py-0.5">
              <span className="w-10 font-mono">{a.seq}</span>
              <span className="text-zinc-300">{a.event_type}</span>
              <span>{a.automatic ? "automatic" : "by a member"}</span>
              <span className="ml-auto">{new Date(a.occurred_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      </Card>
      <SystemStatus />
    </>
  );
}
