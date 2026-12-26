import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Button, Card, Field, Problem } from "../../components/ui";
import { api, type User } from "../../lib/api";

export function AuthScreen() {
  const [registering, setRegistering] = useState(false);
  const queryClient = useQueryClient();

  const submit = useMutation({
    mutationFn: async (credentials: { email: string; password: string }) => {
      if (registering) await api("/auth/register", "POST", credentials);
      return api<User>("/auth/login", "POST", credentials);
    },
    onSuccess: (user) => queryClient.setQueryData(["me"], user),
  });

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    submit.mutate({ email: String(form.get("email")), password: String(form.get("password")) });
  }

  return (
    <main className="mx-auto max-w-sm px-6 py-20">
      <h1 className="mb-8 text-2xl font-semibold tracking-tight">
        PROOF<span className="text-sky-400">LINE</span>
      </h1>
      <Card title={registering ? "Create an account" : "Sign in"}>
        <form onSubmit={onSubmit} className="flex flex-col gap-4">
          <Field label="Email" name="email" type="email" autoComplete="username" required />
          <Field
            label={registering ? "Password (12 characters or more)" : "Password"}
            name="password"
            type="password"
            autoComplete={registering ? "new-password" : "current-password"}
            minLength={registering ? 12 : undefined}
            maxLength={128}
            required
          />
          <Problem error={submit.error} />
          <Button type="submit" disabled={submit.isPending}>
            {registering ? "Create account" : "Sign in"}
          </Button>
        </form>
      </Card>
      <button
        type="button"
        onClick={() => {
          setRegistering(!registering);
          submit.reset();
        }}
        className="mt-4 text-sm text-zinc-400 underline hover:text-zinc-200"
      >
        {registering ? "I already have an account" : "Create an account"}
      </button>
    </main>
  );
}
