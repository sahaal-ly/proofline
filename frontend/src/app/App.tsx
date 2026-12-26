import { SystemStatus } from "../features/system/SystemStatus";

export function App() {
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <main className="mx-auto max-w-xl px-6 py-16">
        <h1 className="text-2xl font-semibold tracking-tight">
          PROOF<span className="text-sky-400">LINE</span>
        </h1>
        <p className="mt-2 text-zinc-400">Continuous Security Evidence Engine</p>
        <p className="mt-6 mb-6 text-sm text-zinc-400">
          Early development. No evidence is collected and no controls are evaluated yet.
        </p>
        <SystemStatus />
      </main>
    </div>
  );
}
