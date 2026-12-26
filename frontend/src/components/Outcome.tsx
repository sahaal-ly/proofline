const STYLE: Record<string, string> = {
  collected: "border-emerald-500/40 text-emerald-300",
  succeeded: "border-emerald-500/40 text-emerald-300",
  partial: "border-amber-500/40 text-amber-300",
  rate_limited: "border-amber-500/40 text-amber-300",
};

/** Says whether data was retrieved. It is not a control result. */
export function Outcome({ value }: { value: string }) {
  return (
    <span
      className={`rounded border px-1.5 py-0.5 text-xs ${STYLE[value] ?? "border-red-500/40 text-red-300"}`}
    >
      {value.replace("_", " ")}
    </span>
  );
}
