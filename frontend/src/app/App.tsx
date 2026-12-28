import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link, Navigate, Route, Routes } from "react-router";

import { Button, Problem, field } from "../components/ui";
import { AuthScreen } from "../features/auth/AuthScreen";
import { Controls } from "../features/controls/Controls";
import { Dashboard } from "../features/dashboard/Dashboard";
import { DriftTimeline } from "../features/drift/DriftTimeline";
import { EvidenceDetail } from "../features/evidence/EvidenceDetail";
import { EvidenceList } from "../features/evidence/EvidenceList";
import { Findings } from "../features/findings/Findings";
import { Integrations } from "../features/integrations/Integrations";
import { Integrity } from "../features/integrity/Integrity";
import { Members } from "../features/organisations/Members";
import { Onboarding } from "../features/organisations/Onboarding";
import { Repositories } from "../features/repositories/Repositories";
import { SystemStatus } from "../features/system/SystemStatus";
import { api, ApiError, type Organisation, type User } from "../lib/api";
import { endSession } from "../lib/queryClient";

export function App() {
  const me = useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      try {
        return await api<User>("/auth/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
  });

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {me.isPending ? (
        <p className="p-10 text-zinc-400">Loading</p>
      ) : me.isError ? (
        <div className="mx-auto max-w-sm px-6 py-20">
          <SystemStatus />
        </div>
      ) : me.data ? (
        <Workspace user={me.data} />
      ) : (
        <Routes>
          <Route path="/login" element={<AuthScreen />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      )}
    </div>
  );
}

function Workspace({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<string>();
  const organisations = useQuery({
    queryKey: ["organisations"],
    queryFn: () => api<Organisation[]>("/organisations"),
  });
  const logout = useMutation({
    mutationFn: () => api("/auth/logout", "POST"),
    onSuccess: () => endSession(queryClient),
  });

  const list = organisations.data ?? [];
  const current = list.find((o) => o.id === selected) ?? list[0];
  const withOrganisation = (screen: (organisation: Organisation) => ReactNode) =>
    current ? screen(current) : <Navigate to="/onboarding" replace />;

  return (
    <div className="mx-auto max-w-3xl px-6 py-8">
      <header className="mb-8 flex flex-wrap items-center gap-4 border-b border-zinc-800 pb-4">
        <span className="font-semibold tracking-tight">
          PROOF<span className="text-sky-400">LINE</span>
        </span>
        <nav className="flex flex-wrap gap-4 text-sm text-zinc-300">
          <Link to="/" className="hover:text-sky-300">
            Dashboard
          </Link>
          <Link to="/integrations" className="hover:text-sky-300">
            Integrations
          </Link>
          <Link to="/repositories" className="hover:text-sky-300">
            Repositories
          </Link>
          <Link to="/evidence" className="hover:text-sky-300">
            Evidence
          </Link>
          <Link to="/controls" className="hover:text-sky-300">
            Controls
          </Link>
          <Link to="/findings" className="hover:text-sky-300">
            Findings
          </Link>
          <Link to="/drift" className="hover:text-sky-300">
            Changes
          </Link>
          <Link to="/integrity" className="hover:text-sky-300">
            Integrity
          </Link>
          <Link to="/settings" className="hover:text-sky-300">
            Settings
          </Link>
          <Link to="/onboarding" className="hover:text-sky-300">
            New organisation
          </Link>
        </nav>
        <div className="ml-auto flex flex-wrap items-center gap-3 text-sm">
          {current && (
            <select
              aria-label="Organisation"
              className={field}
              value={current.id}
              onChange={(event) => setSelected(event.target.value)}
            >
              {list.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          )}
          <span className="text-zinc-400">{user.email}</span>
          <Button onClick={() => logout.mutate()} disabled={logout.isPending}>
            Sign out
          </Button>
        </div>
      </header>

      <main className="flex flex-col gap-5">
        <Problem error={organisations.error ?? logout.error} />
        {organisations.isPending ? (
          <p className="text-zinc-400">Loading organisations</p>
        ) : (
          <Routes>
            <Route path="/onboarding" element={<Onboarding onCreated={setSelected} />} />
            <Route path="/" element={withOrganisation((o) => <Dashboard key={o.id} organisation={o} />)} />
            <Route path="/repositories" element={withOrganisation((o) => <Repositories key={o.id} organisation={o} />)} />
            <Route path="/evidence" element={withOrganisation((o) => <EvidenceList key={o.id} organisation={o} />)} />
            <Route path="/evidence/:evidenceId" element={withOrganisation((o) => <EvidenceDetail key={o.id} organisation={o} />)} />
            <Route path="/controls" element={withOrganisation((o) => <Controls key={o.id} organisation={o} />)} />
            <Route path="/integrations" element={withOrganisation((o) => <Integrations key={o.id} organisation={o} />)} />
            <Route path="/findings" element={withOrganisation((o) => <Findings key={o.id} organisation={o} />)} />
            <Route path="/drift" element={withOrganisation((o) => <DriftTimeline key={o.id} organisation={o} />)} />
            <Route path="/integrity" element={withOrganisation((o) => <Integrity key={o.id} organisation={o} />)} />
            <Route path="/settings" element={withOrganisation((o) => <Members key={o.id} organisation={o} />)} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        )}
      </main>
    </div>
  );
}
