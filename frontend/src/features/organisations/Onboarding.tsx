import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useNavigate } from "react-router";

import { Button, Card, Field, Problem } from "../../components/ui";
import { api, type Organisation } from "../../lib/api";

export function Onboarding({ onCreated }: { onCreated: (id: string) => void }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const create = useMutation({
    mutationFn: (name: string) => api<Organisation>("/organisations", "POST", { name }),
    onSuccess: async (organisation) => {
      await queryClient.invalidateQueries({ queryKey: ["organisations"] });
      onCreated(organisation.id);
      void navigate("/");
    },
  });

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create.mutate(String(new FormData(event.currentTarget).get("name")));
  }

  return (
    <Card title="Create an organisation">
      <form onSubmit={onSubmit} className="flex flex-col gap-4">
        <Field label="Organisation name" name="name" minLength={2} maxLength={80} required />
        <Problem error={create.error} />
        <Button type="submit" disabled={create.isPending}>
          Create organisation
        </Button>
      </form>
    </Card>
  );
}
