import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { Link } from "react-router";

import { Outcome } from "../../components/Outcome";
import { Button, Card, Field, Problem } from "../../components/ui";
import { api, type Organisation, type Repository, type Run } from "../../lib/api";

export function Repositories({ organisation }: { organisation: Organisation }) {
  const queryClient = useQueryClient();
  const base = `/organisations/${organisation.id}/repositories`;
  const canEdit = organisation.role !== "viewer";
  const repositories = useQuery({
    queryKey: ["repositories", organisation.id],
    queryFn: () => api<Repository[]>(base),
  });
  const refresh = () => queryClient.invalidateQueries();

  const add = useMutation({
    mutationFn: (full_name: string) => api<Repository>(base, "POST", { full_name }),
    onSettled: refresh,
  });
  const collect = useMutation({
    mutationFn: (id: string) => api<Run>(`${base}/${id}/collect`, "POST"),
    onSettled: refresh,
  });
  const stop = useMutation({
    mutationFn: (id: string) => api(`${base}/${id}`, "DELETE"),
    onSettled: refresh,
  });
  const busy = collect.isPending || stop.isPending;

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    add.mutate(String(new FormData(form).get("full_name")), { onSuccess: () => form.reset() });
  }

  const monitored = repositories.data?.filter((r) => r.active) ?? [];

  return (
    <>
      <Card title="Public GitHub repositories">
        <p className="mb-4 text-sm text-zinc-400">
          Without a token only public data is read, and GitHub allows 60 requests an hour from your
          network. Connect a token under Integrations for the other checks. Repositories are also
          collected automatically on a schedule.
        </p>
        {repositories.isPending && <p className="text-sm text-zinc-400">Loading repositories</p>}
        <Problem error={repositories.error ?? collect.error ?? stop.error} />
        {repositories.data && monitored.length === 0 && (
          <p className="text-sm text-zinc-400">No repositories are monitored.</p>
        )}
        <ul>
          {monitored.map((repository) => (
            <li
              key={repository.id}
              className="flex flex-wrap items-center gap-3 border-t border-zinc-800 py-3 text-sm"
            >
              <span className="font-medium break-all">{repository.name}</span>
              <span className="text-zinc-500">
                {repository.last_attempt_at
                  ? `Last attempt ${new Date(repository.last_attempt_at).toLocaleString()}`
                  : "Never collected"}
              </span>
              {canEdit && (
                <span className="ml-auto flex gap-2">
                  <Button disabled={busy} onClick={() => collect.mutate(repository.id)}>
                    Collect now
                  </Button>
                  <Button disabled={busy} onClick={() => stop.mutate(repository.id)}>
                    Stop monitoring
                  </Button>
                </span>
              )}
            </li>
          ))}
        </ul>
        {collect.data && (
          <p role="status" className="mt-3 flex flex-wrap items-center gap-2 text-sm">
            Collection <Outcome value={collect.data.status} />
            {Object.entries(collect.data.outcomes).map(([type, outcome]) => (
              <span key={type} className="text-zinc-400">
                {type}: {outcome.replace("_", " ")}
              </span>
            ))}
            <Link to="/evidence" className="text-sky-300 underline">
              View evidence
            </Link>
          </p>
        )}
      </Card>
      {canEdit && (
        <Card title="Add a repository">
          <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-3">
            <Field label="owner/repository" name="full_name" maxLength={140} required />
            <Button type="submit" disabled={add.isPending}>
              Add
            </Button>
          </form>
          <div className="mt-3">
            <Problem error={add.error} />
          </div>
        </Card>
      )}
    </>
  );
}
