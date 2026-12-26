import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";

export const field =
  "rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-sky-400";

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-zinc-800 bg-zinc-900 p-5">
      <h2 className="mb-4 text-sm font-medium text-zinc-400">{title}</h2>
      {children}
    </section>
  );
}

export function Field({ label, ...input }: { label: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="flex flex-col gap-1.5 text-sm text-zinc-300">
      {label}
      <input className={field} {...input} />
    </label>
  );
}

export function Button(props: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      {...props}
      className="rounded-md border border-sky-500/50 px-3 py-2 text-sm text-sky-300 transition hover:bg-sky-500/10 disabled:opacity-50"
    />
  );
}

export function Problem({ error }: { error: Error | null }) {
  return error ? (
    <p role="alert" className="text-sm text-red-300">
      {error.message}
    </p>
  ) : null;
}
