import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router";

import { Outcome } from "../../components/Outcome";
import { Card, Problem } from "../../components/ui";
import { api, type EvidenceDetail as Detail, type Organisation } from "../../lib/api";

function pretty(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

function Code({ children }: { children: string }) {
  return (
    <pre className="max-h-96 overflow-auto rounded bg-zinc-950 p-3 text-xs text-zinc-300">
      {children}
    </pre>
  );
}

export function EvidenceDetail({ organisation }: { organisation: Organisation }) {
  const { evidenceId = "" } = useParams();
  const found = useQuery({
    queryKey: ["evidence", organisation.id, evidenceId],
    queryFn: () =>
      api<Detail>(
        `/organisations/${organisation.id}/evidence/${encodeURIComponent(evidenceId)}`,
      ),
  });
  const item = found.data;

  return (
    <>
      <Link to="/evidence" className="text-sm text-sky-300 underline">
        Back to evidence
      </Link>
      {found.isPending && <p className="text-sm text-zinc-400">Loading record</p>}
      <Problem error={found.error} />
      {item && (
        <>
          <Card title={item.evidence_type}>
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[10rem_1fr]">
              <dt className="text-zinc-500">Outcome</dt>
              <dd>
                <Outcome value={item.outcome} /> HTTP {item.http_status ?? "no response"}
              </dd>
              <dt className="text-zinc-500">Source</dt>
              <dd className="break-all">{item.source_uri}</dd>
              <dt className="text-zinc-500">Collected</dt>
              <dd>{new Date(item.collected_at).toLocaleString()}</dd>
              <dt className="text-zinc-500">Collector</dt>
              <dd>
                {item.collector_version}, schema {item.schema_version}
              </dd>
              {(
                [
                  ["Record SHA-256", item.record_sha256],
                  ["Response SHA-256", item.raw_sha256],
                  ["Normalised SHA-256", item.normalised_sha256],
                ] as const
              ).map(([label, hash]) => (
                <div key={label} className="contents">
                  <dt className="text-zinc-500">{label}</dt>
                  <dd className="font-mono text-xs break-all">{hash}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-xs text-zinc-500">
              Hashes are recorded at collection. Check them on the{" "}
              <Link to="/integrity" className="text-sky-300 underline">
                Integrity
              </Link>{" "}
              screen.
            </p>
          </Card>
          <Card title="Normalised data">
            <Code>{JSON.stringify(item.normalised, null, 2)}</Code>
          </Card>
          <Card title="Response as stored (sensitive fields removed)">
            <Code>{pretty(item.raw_redacted) || "No response body"}</Code>
          </Card>
        </>
      )}
    </>
  );
}
