import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { Card, Problem } from "../../components/ui";
import { api, type EvidencePage, type Organisation, type Repository } from "../../lib/api";
import { SystemStatus } from "../system/SystemStatus";

export function Overview({ organisation }: { organisation: Organisation }) {
  const base = `/organisations/${organisation.id}`;
  const repositories = useQuery({
    queryKey: ["repositories", organisation.id],
    queryFn: () => api<Repository[]>(`${base}/repositories`),
  });
  const latest = useQuery({
    queryKey: ["evidence", organisation.id, "latest"],
    queryFn: () => api<EvidencePage>(`${base}/evidence?limit=1`),
  });
  const newest = latest.data?.items[0];

  return (
    <>
      <h1 className="text-xl font-semibold">{organisation.name}</h1>
      <Card title="Security evidence">
        <Problem error={repositories.error ?? latest.error} />
        {repositories.data && latest.data && (
          <dl className="grid grid-cols-[14rem_1fr] gap-y-2 text-sm">
            <dt className="text-zinc-500">Monitored repositories</dt>
            <dd>{repositories.data.filter((r) => r.active).length}</dd>
            <dt className="text-zinc-500">Evidence records</dt>
            <dd>{latest.data.total}</dd>
            <dt className="text-zinc-500">Newest record</dt>
            <dd>{newest ? new Date(newest.collected_at).toLocaleString() : "None yet"}</dd>
          </dl>
        )}
        <p className="mt-4 text-sm text-zinc-400">
          Control checks are not built, so there is no compliance status to show.{" "}
          <Link to="/repositories" className="text-sky-300 underline">
            Manage repositories
          </Link>
        </p>
      </Card>
      <SystemStatus />
    </>
  );
}
