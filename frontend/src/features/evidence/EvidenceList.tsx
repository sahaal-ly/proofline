import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { Outcome } from "../../components/Outcome";
import { Button, Card, Problem, field } from "../../components/ui";
import { api, type EvidencePage, type Organisation, type Repository } from "../../lib/api";

const PAGE = 25;
const TYPES = ["github.repository", "github.default_branch", "github.branch_rules"];
const OUTCOMES = ["collected", "not_found", "forbidden", "rate_limited", "moved", "error"];

export function EvidenceList({ organisation }: { organisation: Organisation }) {
  const base = `/organisations/${organisation.id}`;
  const [filters, setFilters] = useState({ asset_id: "", evidence_type: "", outcome: "" });
  const [offset, setOffset] = useState(0);
  const repositories = useQuery({
    queryKey: ["repositories", organisation.id],
    queryFn: () => api<Repository[]>(`${base}/repositories`),
  });
  const query = new URLSearchParams({ limit: String(PAGE), offset: String(offset) });
  for (const [key, value] of Object.entries(filters)) if (value) query.set(key, value);
  const evidence = useQuery({
    queryKey: ["evidence", organisation.id, query.toString()],
    queryFn: () => api<EvidencePage>(`${base}/evidence?${query}`),
  });
  const names = new Map(repositories.data?.map((r) => [r.id, r.name]));

  function filter(key: keyof typeof filters, label: string, options: [string, string][]) {
    return (
      <select
        aria-label={label}
        className={field}
        value={filters[key]}
        onChange={(event) => {
          setFilters({ ...filters, [key]: event.target.value });
          setOffset(0);
        }}
      >
        <option value="">{label}: all</option>
        {options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    );
  }

  const total = evidence.data?.total ?? 0;
  const filtered = Object.values(filters).some(Boolean);

  return (
    <Card title="Evidence">
      <div className="mb-4 flex flex-wrap gap-2">
        {filter("asset_id", "Repository", [...names])}
        {filter("evidence_type", "Type", TYPES.map((t) => [t, t]))}
        {filter("outcome", "Outcome", OUTCOMES.map((o) => [o, o.replace("_", " ")]))}
      </div>
      {evidence.isPending && <p className="text-sm text-zinc-400">Loading evidence</p>}
      <Problem error={evidence.error} />
      {evidence.data && total === 0 && (
        <p className="text-sm text-zinc-400">
          {filtered
            ? "No evidence matches these filters."
            : "No evidence yet. Add a repository and collect it."}
        </p>
      )}
      {total > 0 && (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-zinc-500">
                <tr>
                  <th className="py-2 pr-3 font-normal">Collected</th>
                  <th className="py-2 pr-3 font-normal">Repository</th>
                  <th className="py-2 pr-3 font-normal">Type</th>
                  <th className="py-2 font-normal">Outcome</th>
                </tr>
              </thead>
              <tbody>
                {evidence.data?.items.map((item) => (
                  <tr key={item.id} className="border-t border-zinc-800">
                    <td className="py-2 pr-3">
                      <Link to={`/evidence/${item.id}`} className="text-sky-300 underline">
                        {new Date(item.collected_at).toLocaleString()}
                      </Link>
                    </td>
                    <td className="py-2 pr-3 break-all">{names.get(item.asset_id)}</td>
                    <td className="py-2 pr-3">{item.evidence_type}</td>
                    <td className="py-2">
                      <Outcome value={item.outcome} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 flex items-center gap-3 text-sm text-zinc-400">
            <span>
              {offset + 1}-{Math.min(offset + PAGE, total)} of {total}
            </span>
            {total > PAGE && (
              <>
                <Button disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>
                  Newer
                </Button>
                <Button disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>
                  Older
                </Button>
              </>
            )}
          </div>
        </>
      )}
    </Card>
  );
}
