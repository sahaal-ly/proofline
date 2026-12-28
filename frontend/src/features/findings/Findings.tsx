import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { Badge } from "../../components/Badge";
import { Button, Card, Problem, field } from "../../components/ui";
import { api, type Finding, type Organisation } from "../../lib/api";

export function Findings({ organisation }: { organisation: Organisation }) {
  const queryClient = useQueryClient();
  const base = `/organisations/${organisation.id}/findings`;
  const canEdit = organisation.role !== "viewer";
  const [show, setShow] = useState("unresolved");
  const [severity, setSeverity] = useState("");
  const findings = useQuery({
    queryKey: ["findings", organisation.id],
    queryFn: () => api<Finding[]>(base),
  });
  const update = useMutation({
    mutationFn: (change: { id: string; status: string; note: string }) =>
      api(`${base}/${change.id}`, "PATCH", { status: change.status, note: change.note }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["findings"] }),
  });

  const shown = (findings.data ?? []).filter(
    (f) =>
      (show === "all" || (show === "resolved") === (f.status === "resolved")) &&
      (!severity || f.severity === severity),
  );

  function onSubmit(event: FormEvent<HTMLFormElement>, id: string) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    update.mutate({ id, status: String(data.get("status")), note: String(data.get("note")) });
  }

  return (
    <>
      <Card title="Findings">
        <p className="text-sm text-zinc-400">
          A finding opens when a control fails and resolves only when newer evidence passes it.
        </p>
        <div className="mt-3 flex flex-wrap gap-3">
          <select aria-label="Show" className={field} value={show} onChange={(e) => setShow(e.target.value)}>
            <option value="unresolved">Unresolved</option>
            <option value="resolved">Resolved</option>
            <option value="all">All</option>
          </select>
          <select
            aria-label="Severity"
            className={field}
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
          >
            <option value="">Any severity</option>
            {["critical", "high", "medium", "low"].map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
        {findings.isPending && <p className="mt-3 text-sm text-zinc-400">Loading findings</p>}
        <Problem error={findings.error ?? update.error} />
      </Card>
      {findings.data && shown.length === 0 && (
        <p className="text-sm text-zinc-400">No findings match.</p>
      )}
      {shown.map((f) => (
        <Card key={f.id} title={`${f.control_id} · ${f.asset_name}`}>
          <div className="flex flex-wrap items-center gap-2">
            <Badge value={f.severity} />
            <h3 className="text-sm font-medium">{f.title}</h3>
            <span className="ml-auto">
              <Badge value={f.status} />
            </span>
          </div>
          <dl className="mt-3 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[9rem_1fr]">
            <dt className="text-zinc-500">Business impact</dt>
            <dd>{f.business_impact}</dd>
            <dt className="text-zinc-500">Latest result</dt>
            <dd>
              <Badge value={f.current_result} /> <span className="text-zinc-400">{f.reason}</span>
            </dd>
            <dt className="text-zinc-500">Remediation</dt>
            <dd>{f.remediation}</dd>
            <dt className="text-zinc-500">Opened</dt>
            <dd>{new Date(f.opened_at).toLocaleString()}</dd>
            {f.note && (
              <>
                <dt className="text-zinc-500">Note</dt>
                <dd className="break-words">{f.note}</dd>
              </>
            )}
          </dl>
          <p className="mt-2 flex gap-3 text-xs">
            {f.evidence_ids.map((id, index) => (
              <Link key={id} to={`/evidence/${id}`} className="text-sky-300 underline">
                Evidence {index + 1}
              </Link>
            ))}
          </p>
          {canEdit && f.status !== "resolved" && (
            <form onSubmit={(e) => onSubmit(e, f.id)} className="mt-3 flex flex-wrap gap-2">
              <select name="status" aria-label="New status" className={field} defaultValue={f.status}>
                <option value="open">Open</option>
                <option value="in_progress">In progress</option>
                <option value="accepted">Risk accepted</option>
              </select>
              <input
                name="note"
                aria-label="Note"
                placeholder="Note (required to accept the risk)"
                maxLength={500}
                className={`${field} flex-1`}
              />
              <Button type="submit" disabled={update.isPending}>
                Save
              </Button>
            </form>
          )}
        </Card>
      ))}
    </>
  );
}
