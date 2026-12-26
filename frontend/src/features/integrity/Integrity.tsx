import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ChangeEvent } from "react";
import { Link } from "react-router";

import { Button, Card, Problem } from "../../components/ui";
import {
  api,
  type Checkpoint,
  type Integrity as Overview,
  type IntegrityReport,
  type Organisation,
} from "../../lib/api";

function save(name: string, data: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

export function Integrity({ organisation }: { organisation: Organisation }) {
  const queryClient = useQueryClient();
  const base = `/organisations/${organisation.id}/integrity`;
  const canSign = organisation.role !== "viewer";
  const [supplied, setSupplied] = useState<Checkpoint>();
  const [fileError, setFileError] = useState<Error | null>(null);

  const overview = useQuery({
    queryKey: ["integrity", organisation.id],
    queryFn: () => api<Overview>(base),
  });
  const verify = useMutation({
    mutationFn: () => api<IntegrityReport>(`${base}/verify`, "POST", { checkpoint: supplied ?? null }),
  });
  const sign = useMutation({
    mutationFn: () => api<Checkpoint>(`${base}/checkpoints`, "POST"),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["integrity"] }),
  });
  const download = useMutation({
    mutationFn: () => api<unknown>(`${base}/chain`),
    onSuccess: (chain) => save(`proofline-chain-${organisation.slug}.json`, chain),
  });

  async function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    setSupplied(undefined);
    setFileError(null);
    verify.reset();
    if (!file) return;
    try {
      setSupplied(JSON.parse(await file.text()) as Checkpoint);
    } catch {
      setFileError(new Error("that file is not a checkpoint"));
    }
  }

  const data = overview.data;
  const report = verify.data;

  return (
    <>
      {overview.isPending && <p className="text-sm text-zinc-400">Loading integrity status</p>}
      <Problem error={overview.error} />
      <Card title="Verification">
        <p className="mb-4 text-sm text-zinc-400">
          Recomputes every evidence hash and walks the audit chain. Add a checkpoint file you saved
          earlier to also detect history that was rewritten or cut short.
        </p>
        <label className="mb-4 flex flex-col gap-1.5 text-sm text-zinc-300">
          Saved checkpoint (optional)
          <input type="file" accept="application/json,.json" onChange={choose} />
        </label>
        <Button onClick={() => verify.mutate()} disabled={verify.isPending}>
          {verify.isPending ? "Verifying" : "Verify now"}
        </Button>
        <div className="mt-3 flex flex-col gap-2 text-sm">
          <Problem error={fileError ?? verify.error} />
          {!report && !verify.isPending && <p className="text-zinc-500">Not verified in this visit.</p>}
          {report && (
            <div role="status" className="flex flex-col gap-2">
              <p className={report.ok ? "text-emerald-300" : "font-medium text-red-300"}>
                {report.ok ? "No problems found" : `${report.problem_count} problem(s) found`}
              </p>
              <p className="text-zinc-400">
                Checked {report.entries} chain entries, {report.evidence_records} evidence records,{" "}
                {report.evaluations} control results and {report.stored_checkpoints} stored checkpoints at{" "}
                {new Date(report.verified_at).toLocaleString()}.
              </p>
              <p className="text-zinc-400">
                {report.anchored_to === null
                  ? "No saved checkpoint of yours confirmed this history."
                  : `Your checkpoint confirms history up to entry ${report.anchored_to}; later entries are not covered by it.`}
              </p>
              <ul className="text-red-200">
                {report.problems.map((problem, index) => (
                  <li key={index} className="border-t border-zinc-800 py-2">
                    <span className="font-mono text-xs">{problem.kind}</span>
                    {problem.seq !== null && ` at entry ${problem.seq}`}: {problem.detail}
                    {problem.evidence_id && problem.kind !== "evidence_missing" && (
                      <Link
                        to={`/evidence/${problem.evidence_id}`}
                        className="ml-2 text-sky-300 underline"
                      >
                        Open record
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </Card>

      {data && (
        <>
          <Card title="Audit chain">
            <p className="text-sm">{data.entries} entries</p>
            {data.head_hash && (
              <p className="mt-1 font-mono text-xs break-all text-zinc-400">
                Latest hash {data.head_hash}
              </p>
            )}
            <div className="mt-3">
              <Button onClick={() => download.mutate()} disabled={download.isPending}>
                Download chain
              </Button>
              <Problem error={download.error} />
            </div>
          </Card>
          <Card title="Signed checkpoints">
            <p className="mb-3 text-sm text-zinc-400">
              Download a checkpoint and keep it somewhere this server cannot change. A copy that
              stays only here does not protect against someone with database access.
            </p>
            {data.signing.available ? (
              <p className="mb-3 text-xs break-all text-zinc-500">
                Public key (keep a copy elsewhere):{" "}
                <span className="font-mono">{data.signing.public_key}</span>
              </p>
            ) : (
              <p className="mb-3 text-sm text-amber-300">
                No signing key is configured, so checkpoints cannot be signed or checked.
              </p>
            )}
            {canSign && data.signing.available && (
              <Button onClick={() => sign.mutate()} disabled={sign.isPending}>
                Sign checkpoint
              </Button>
            )}
            <Problem error={sign.error} />
            {data.checkpoints.length === 0 && (
              <p className="mt-3 text-sm text-zinc-500">No checkpoints have been signed.</p>
            )}
            <ul className="mt-3">
              {data.checkpoints.map((checkpoint) => (
                <li
                  key={`${checkpoint.seq}-${checkpoint.key_id}`}
                  className="flex flex-wrap items-center gap-3 border-t border-zinc-800 py-2 text-sm"
                >
                  <span>Up to entry {checkpoint.seq}</span>
                  <span className="text-zinc-500">
                    {new Date(checkpoint.signed_at).toLocaleString()}
                  </span>
                  <span className="ml-auto">
                    <Button
                      onClick={() =>
                        save(
                          `proofline-checkpoint-${organisation.slug}-${checkpoint.seq}.json`,
                          checkpoint,
                        )
                      }
                    >
                      Download
                    </Button>
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </>
  );
}
