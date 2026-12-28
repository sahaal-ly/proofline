import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { Card, Problem } from "../../components/ui";
import { api, type Drift, type Organisation } from "../../lib/api";

function Value({ value }: { value: unknown }) {
  return (
    <code className="rounded bg-zinc-950 px-1.5 py-0.5 text-xs break-all">
      {value === null || value === undefined ? "not set" : JSON.stringify(value)}
    </code>
  );
}

export function DriftTimeline({ organisation }: { organisation: Organisation }) {
  const drift = useQuery({
    queryKey: ["drift", organisation.id],
    queryFn: () => api<Drift[]>(`/organisations/${organisation.id}/drift?limit=100`),
  });

  return (
    <Card title="Change timeline">
      <p className="mb-3 text-sm text-zinc-400">
        Differences between two successful collections. A failed collection is never a change.
      </p>
      {drift.isPending && <p className="text-sm text-zinc-400">Loading changes</p>}
      <Problem error={drift.error} />
      {drift.data?.length === 0 && (
        <p className="text-sm text-zinc-400">No changes have been detected.</p>
      )}
      <ol>
        {drift.data?.map((d) => (
          <li key={d.id} className="border-t border-zinc-800 py-3 text-sm">
            <p className="text-zinc-500">
              {new Date(d.detected_at).toLocaleString()} · {d.asset_name} · {d.evidence_type}
            </p>
            <p className="mt-1">
              <strong>{d.field.replaceAll("_", " ")}</strong>: <Value value={d.before} /> to{" "}
              <Value value={d.after} />
            </p>
            <p className="mt-1 flex gap-3 text-xs">
              <Link to={`/evidence/${d.before_evidence_id}`} className="text-sky-300 underline">
                Before
              </Link>
              <Link to={`/evidence/${d.after_evidence_id}`} className="text-sky-300 underline">
                After
              </Link>
            </p>
          </li>
        ))}
      </ol>
    </Card>
  );
}
