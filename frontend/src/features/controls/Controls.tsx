import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { Badge } from "../../components/Badge";
import { Card, Problem, field } from "../../components/ui";
import { api, type Control, type Organisation } from "../../lib/api";

const STATUSES = ["FAIL", "NEEDS_REVIEW", "STALE_EVIDENCE", "NOT_TESTED", "PASS"];
export function Controls({ organisation }: { organisation: Organisation }) {
  const [only, setOnly] = useState("");
  const controls = useQuery({
    queryKey: ["controls", organisation.id],
    queryFn: () => api<Control[]>(`/organisations/${organisation.id}/controls`),
  });
  const all = controls.data ?? [];
  const shown = only ? all.filter((c) => c.status === only) : all;

  return (
    <>
      <Card title="Controls">
        <p className="text-sm text-zinc-400">
          Each result comes from fixed rules applied to collected evidence. The ISO/IEC 27001:2022
          references are this project&apos;s indicative mapping, not certification.
        </p>
        {controls.isPending && <p className="mt-3 text-sm text-zinc-400">Loading controls</p>}
        <Problem error={controls.error} />
        {controls.data && (
          <div className="mt-4 flex flex-wrap items-center gap-3">
            {STATUSES.map((status) => (
              <span key={status} className="flex items-center gap-1.5 text-sm">
                <Badge value={status} />
                {all.filter((c) => c.status === status).length}
              </span>
            ))}
            <select
              aria-label="Filter by status"
              className={`${field} ml-auto`}
              value={only}
              onChange={(event) => setOnly(event.target.value)}
            >
              <option value="">All statuses</option>
              {STATUSES.map((status) => (
                <option key={status} value={status}>
                  {status.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </div>
        )}
      </Card>
      {controls.data && shown.length === 0 && (
        <p className="text-sm text-zinc-400">No control has that status.</p>
      )}
      {shown.map((control) => (
        <Card key={control.id} title={`${control.id} · ${control.severity} severity`}>
          <div className="flex flex-wrap items-center gap-3">
            <h3 className="text-sm font-medium">{control.title}</h3>
            <span className="ml-auto">
              <Badge value={control.status} />
            </span>
          </div>
          <p className="mt-1 text-xs text-zinc-500">Annex A {control.iso_refs.join(", ")}</p>
          {control.results.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">No repositories are monitored.</p>
          ) : (
            <ul className="mt-2">
              {control.results.map((result) => (
                <li key={result.asset_id} className="border-t border-zinc-800 py-2 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="break-all">{result.asset_name}</span>
                    <Badge value={result.status} />
                    {result.last_determinate_status && (
                      <span className="text-xs text-zinc-500">
                        was {result.last_determinate_status.replaceAll("_", " ")}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 break-words text-zinc-400">{result.reason}</p>
                  <p className="mt-1 flex flex-wrap gap-3 text-xs text-zinc-500">
                    {result.evaluated_at && new Date(result.evaluated_at).toLocaleString()}
                    {result.evidence_ids.map((id, index) => (
                      <Link key={id} to={`/evidence/${id}`} className="text-sky-300 underline">
                        Evidence {index + 1}
                      </Link>
                    ))}
                  </p>
                </li>
              ))}
            </ul>
          )}
          {control.status !== "PASS" && (
            <p className="mt-2 text-sm text-zinc-300">To fix: {control.remediation}</p>
          )}
        </Card>
      ))}
    </>
  );
}
