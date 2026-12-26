import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";

import { Button, Card, Field, Problem } from "../../components/ui";
import { api, type Organisation, type TokenStatus } from "../../lib/api";

// What GitHub's documentation suggests each check needs. Not yet verified with a real token.
const PERMISSIONS = [
  ["Metadata", "repository details and rulesets"],
  ["Contents", "workflow files (this permission also allows reading source code)"],
  ["Administration", "branch protection, security settings, workflow permissions"],
  ["Secret scanning alerts", "open alert count"],
  ["Dependabot alerts", "critical and high alerts"],
  ["Code scanning alerts", "latest analysis date"],
];

export function Integrations({ organisation }: { organisation: Organisation }) {
  const queryClient = useQueryClient();
  const path = `/organisations/${organisation.id}/github-token`;
  const owner = organisation.role === "owner";
  const status = useQuery({
    queryKey: ["github-token", organisation.id],
    queryFn: () => api<TokenStatus>(path),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["github-token"] });
  const connect = useMutation({
    mutationFn: (token: string) => api<TokenStatus>(path, "PUT", { token }),
    onSuccess: refresh,
    gcTime: 0, // the request body holds the token; do not cache it
  });
  const disconnect = useMutation({ mutationFn: () => api(path, "DELETE"), onSuccess: refresh });

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const token = String(new FormData(form).get("token")).trim();
    form.reset();
    connect.mutate(token);
  }

  const data = status.data;

  return (
    <>
      <Card title="GitHub token">
        {status.isPending && <p className="text-sm text-zinc-400">Loading</p>}
        <Problem error={status.error ?? disconnect.error} />
        {data && !data.connected && (
          <p className="text-sm text-zinc-400">
            No token connected. Only public information is collected.
          </p>
        )}
        {data?.connected && (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span>
              Connected as <strong>{data.login}</strong>, token ending {data.hint}
            </span>
            <span className="text-zinc-500">
              {data.expires_at
                ? `Expires ${new Date(data.expires_at).toLocaleDateString()}`
                : "GitHub reported no expiry date"}
            </span>
            {owner && (
              <span className="ml-auto">
                <Button onClick={() => disconnect.mutate()} disabled={disconnect.isPending}>
                  Remove token
                </Button>
              </span>
            )}
          </div>
        )}
        {data && owner && (
          <form onSubmit={onSubmit} className="mt-4 flex flex-wrap items-end gap-3">
            <Field
              label={data.connected ? "Replace with a new token" : "Fine-grained token"}
              name="token"
              type="password"
              autoComplete="off"
              spellCheck={false}
              required
            />
            <Button type="submit" disabled={connect.isPending}>
              Connect
            </Button>
          </form>
        )}
        {data && !owner && <p className="mt-3 text-sm text-zinc-500">Only owners manage the token.</p>}
        <div className="mt-3">
          <Problem error={connect.error} />
        </div>
      </Card>
      <Card title="Creating the token">
        <p className="text-sm text-zinc-400">
          In GitHub: Settings, Developer settings, Fine-grained tokens. Choose only the
          repositories you monitor, set an expiry date, and give each permission below
          <strong> read-only</strong> access. PROOFLINE cannot detect whether a token can also
          write, so this is up to you.
        </p>
        <ul className="mt-3 text-sm">
          {PERMISSIONS.map(([name, use]) => (
            <li key={name} className="border-t border-zinc-800 py-2">
              {name} <span className="text-zinc-500">: {use}</span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-zinc-500">
          This permission list has not been verified against a real token yet. A check whose
          request is refused reports NOT TESTED.
        </p>
      </Card>
    </>
  );
}
