import { ReactNode } from "react";

export function MetricCard({
  label,
  value,
  hint,
  tone = "slate",
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  tone?: "slate" | "green" | "yellow" | "red" | "blue";
}) {
  const tones = {
    slate: "text-slate-950 dark:text-white",
    green: "text-emerald-700 dark:text-emerald-300",
    yellow: "text-amber-700 dark:text-amber-300",
    red: "text-red-700 dark:text-red-300",
    blue: "text-sky-700 dark:text-sky-300",
  };
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</p>
      <p className={`mt-2 text-2xl font-bold tabular-nums ${tones[tone]}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{hint}</p>}
    </div>
  );
}

export function Chip({ children, tone = "slate", title }: { children: ReactNode; tone?: "slate" | "green" | "yellow" | "red" | "blue"; title?: string }) {
  const tones = {
    slate: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200",
    green: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200",
    yellow: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200",
    red: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200",
    blue: "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-200",
  };
  return <span title={title} className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>;
}

export function DetailSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      <summary className="cursor-pointer text-sm font-semibold text-slate-950 dark:text-white">{title}</summary>
      <div className="mt-3">{children}</div>
    </details>
  );
}

export function statusTone(code: number): "green" | "yellow" | "red" | "blue" {
  if (code >= 500) return "red";
  if (code >= 400) return "yellow";
  if (code >= 300) return "blue";
  return "green";
}
