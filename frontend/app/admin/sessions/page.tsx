"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { SessionItem } from "@/lib/types";
import { formatDate } from "@/lib/format";
import { Badge, riskTone } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { MetricCard } from "@/components/ui/metric";

type ResponseShape = { total: number; items: SessionItem[] };

export default function SessionsPage() {
  const [rows, setRows] = useState<SessionItem[]>([]);
  const [total, setTotal] = useState(0);
  const [classification, setClassification] = useState("");
  const [minRisk, setMinRisk] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (classification) params.set("classification", classification);
    if (minRisk) params.set("min_risk", minRisk);
    apiFetch<ResponseShape>(`/api/v1/admin/sessions?${params}`)
      .then((data) => {
        setRows(data.items);
        setTotal(data.total);
      })
      .catch((err) => setError(err.message));
  }, [classification, minRisk]);

  useEffect(() => { load(); }, [load]);

  const suspicious = rows.filter((row) => row.classification === "suspicious automation").length;
  const boundarySessions = rows.filter((row) => (row.activity?.boundary_events || 0) > 0).length;
  const circumventionSessions = rows.filter((row) => (row.activity?.circumvention_events || 0) > 0).length;
  const deskSessions = rows.filter((row) => (row.activity?.partner_desk_submissions || 0) > 0).length;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Agent session explorer</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">Correlated privacy-conscious sessions with request, boundary, and desk activity.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <MetricCard label="Matching sessions" value={total} />
        <MetricCard label="Loaded sessions" value={rows.length} />
        <MetricCard label="Suspicious loaded" value={suspicious} tone={suspicious ? "red" : "green"} />
        <MetricCard label="Boundary loaded" value={boundarySessions} tone="blue" />
        <MetricCard label="Desk submissions" value={deskSessions} tone="blue" />
      </div>

      <div className="flex flex-wrap gap-3">
        <Input placeholder="Classification" value={classification} onChange={(event) => setClassification(event.target.value)} className="max-w-xs" />
        <Input placeholder="Minimum risk" type="number" value={minRisk} onChange={(event) => setMinRisk(event.target.value)} className="max-w-40" />
        <Button variant="secondary" onClick={load}>Filter</Button>
      </div>
      {error && <p className="text-red-700 dark:text-red-300">{error}</p>}
      <div className="overflow-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full min-w-[1180px] text-left text-sm">
          <thead className="bg-slate-100 text-xs uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            <tr>
              <th className="p-3">Session</th>
              <th className="p-3">User agent</th>
              <th className="p-3">Classification</th>
              <th className="p-3">Risk</th>
              <th className="p-3 text-right">Requests</th>
              <th className="p-3 text-right">Paths</th>
              <th className="p-3 text-right">Boundary</th>
              <th className="p-3 text-right">Circumvention</th>
              <th className="p-3 text-right">Desk</th>
              <th className="p-3">Last seen</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} className="border-t border-slate-100 align-top dark:border-slate-800">
                <td className="p-3 font-mono text-xs"><a href={`/admin/sessions/${row.id}`}>{row.id.slice(0, 8)}…</a></td>
                <td className="max-w-xs truncate p-3">{row.user_agent || "—"}</td>
                <td className="p-3"><Badge tone="blue">{row.classification}</Badge><span className="ml-2 text-xs">{Math.round(row.confidence * 100)}%</span></td>
                <td className="p-3"><Badge tone={riskTone(row.risk_score)}>{row.risk_score}</Badge></td>
                <td className="p-3 text-right tabular-nums">{row.activity?.request_count ?? 0}</td>
                <td className="p-3 text-right tabular-nums">{row.activity?.unique_paths ?? 0}</td>
                <td className="p-3 text-right tabular-nums">{row.activity?.boundary_events ?? 0}</td>
                <td className="p-3 text-right tabular-nums">{row.activity?.circumvention_events ?? 0}</td>
                <td className="p-3 text-right tabular-nums">{row.activity?.partner_desk_submissions ?? 0}</td>
                <td className="p-3 text-xs">{formatDate(row.last_seen_at)}</td>
              </tr>
            ))}
            {!rows.length && <tr><td className="p-4 text-slate-500" colSpan={10}>No matching sessions.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-slate-500 dark:text-slate-400">Circumvention loaded: {circumventionSessions}; desk submissions loaded: {deskSessions}.</p>
    </div>
  );
}
