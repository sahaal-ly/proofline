import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";

import { Button, Card, Field, Problem, field } from "../../components/ui";
import { api, type Member, type Organisation, type Role } from "../../lib/api";

const ROLES: Role[] = ["owner", "analyst", "viewer"];

export function Members({ organisation }: { organisation: Organisation }) {
  const queryClient = useQueryClient();
  const base = `/organisations/${organisation.id}/members`;
  const isOwner = organisation.role === "owner";
  const members = useQuery({
    queryKey: ["members", organisation.id],
    queryFn: () => api<Member[]>(base),
  });

  const change = useMutation({
    mutationFn: (request: { path: string; method: string; body?: unknown }) =>
      api(request.path, request.method, request.body),
    // Refresh both: changing your own role changes what you may see.
    onSettled: () => queryClient.invalidateQueries(),
  });

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget;
    const form = new FormData(element);
    change.mutate(
      { path: base, method: "POST", body: { email: form.get("email"), role: form.get("role") } },
      { onSuccess: () => element.reset() },
    );
  }

  return (
    <Card title="Members">
      {members.isPending && <p className="text-sm text-zinc-400">Loading members</p>}
      <Problem error={members.error} />
      {members.data && (
        <table className="w-full text-left text-sm">
          <thead className="text-zinc-500">
            <tr>
              <th className="py-2 font-normal">Email</th>
              <th className="py-2 font-normal">Role</th>
              {isOwner && <th className="py-2 font-normal">Actions</th>}
            </tr>
          </thead>
          <tbody>
            {members.data.map((member) => (
              <tr key={member.user_id} className="border-t border-zinc-800">
                <td className="py-2 break-all">{member.email}</td>
                <td className="py-2">
                  {isOwner ? (
                    <select
                      aria-label={`Role of ${member.email}`}
                      className={field}
                      value={member.role}
                      disabled={change.isPending}
                      onChange={(event) =>
                        change.mutate({
                          path: `${base}/${member.user_id}`,
                          method: "PATCH",
                          body: { role: event.target.value },
                        })
                      }
                    >
                      {ROLES.map((role) => (
                        <option key={role}>{role}</option>
                      ))}
                    </select>
                  ) : (
                    member.role
                  )}
                </td>
                {isOwner && (
                  <td className="py-2">
                    <Button
                      disabled={change.isPending}
                      onClick={() =>
                        change.mutate({ path: `${base}/${member.user_id}`, method: "DELETE" })
                      }
                    >
                      Remove
                    </Button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="mt-3">
        <Problem error={change.error} />
      </div>
      {isOwner && (
        <form onSubmit={add} className="mt-5 flex flex-wrap items-end gap-3">
          <Field label="Email of a registered user" name="email" type="email" required />
          <label className="flex flex-col gap-1.5 text-sm text-zinc-300">
            Role
            <select name="role" defaultValue="viewer" className={field}>
              {ROLES.map((role) => (
                <option key={role}>{role}</option>
              ))}
            </select>
          </label>
          <Button type="submit" disabled={change.isPending}>
            Add member
          </Button>
        </form>
      )}
    </Card>
  );
}
