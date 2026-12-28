const TONE: Record<string, string> = {
  PASS: "border-emerald-500/40 text-emerald-300",
  FAIL: "border-red-500/40 text-red-300",
  NEEDS_REVIEW: "border-amber-500/40 text-amber-300",
  STALE_EVIDENCE: "border-amber-500/40 text-amber-300",
  NOT_TESTED: "border-zinc-700 text-zinc-400",
  critical: "border-red-500/60 text-red-200",
  high: "border-red-500/40 text-red-300",
  medium: "border-amber-500/40 text-amber-300",
  low: "border-zinc-700 text-zinc-400",
};

export function Badge({ value }: { value: string }) {
  return (
    <span
      className={`rounded border px-2 py-0.5 text-xs whitespace-nowrap ${TONE[value] ?? "border-zinc-700 text-zinc-400"}`}
    >
      {value.replaceAll("_", " ")}
    </span>
  );
}
