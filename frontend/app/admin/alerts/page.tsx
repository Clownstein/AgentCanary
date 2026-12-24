"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { AlertItem } from "@/lib/types";
import { formatDate } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Chip, DetailSection, MetricCard } from "@/components/ui/metric";

export default function AlertsPage() {
  const [rows, setRows] = useState<AlertItem[]>([]);
  const [error, setError] = useState("");

  function load() { apiFetch<{ items: AlertItem[] }>("/api/v1/admin/alerts").then((data) => setRows(data.items)).catch((err) => setError(err.message)); }
  useEffect(load, []);

  async function transition(id: string, status: string) {
    try { await apiFetch(`/api/v1/admin/alerts/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }); load(); } catch (err) { setError(err instanceof Error ? err.message : "update failed"); }
  }

  const open = rows.filter((row) => row.status === "open").length;
  const investigating = rows.filter((row) => row.status === "investigating").length;
  const critical = rows.filter((row) => row.severity === "critical" || row.severity === "high").length;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Alert center</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">Experimental behavioral alerts with supporting evidence.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Total alerts" value={rows.length} />
        <MetricCard label="Open" value={open} tone={open ? "yellow" : "green"} />
        <MetricCard label="Investigating" value={investigating} tone="blue" />
        <MetricCard label="High / critical" value={critical} tone={critical ? "red" : "green"} />
      </div>

      {error && <p className="text-red-700 dark:text-red-300">{error}</p>}
      <div className="space-y-4">
        {rows.map((row) => (
          <Card key={row.id}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={row.severity === "critical" || row.severity === "high" ? "red" : row.severity === "moderate" ? "yellow" : "blue"}>{row.severity}</Badge>
                <span className="font-semibold">{row.reason}</span>
              </div>
              <Badge>{row.status}</Badge>
            </div>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">Created {formatDate(row.created_at)} · session <a className="font-mono" href={`/admin/sessions/${row.session_id}`}>{row.session_id}</a></p>
            <div className="mt-3"><DetailSection title="Supporting evidence"><pre className="max-h-64 overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-100">{JSON.stringify(row.evidence, null, 2)}</pre></DetailSection></div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button variant="secondary" onClick={() => transition(row.id, "investigating")}>Investigate</Button>
              <Button variant="secondary" onClick={() => transition(row.id, "resolved")}>Resolve</Button>
              <Button variant="secondary" onClick={() => transition(row.id, "open")}>Reopen</Button>
            </div>
          </Card>
        ))}
        {!rows.length && !error && <Card>No alerts currently recorded.</Card>}
      </div>
      <div className="flex flex-wrap gap-1">{rows.slice(0, 20).map((row) => <Chip key={row.id} tone={row.severity === "critical" || row.severity === "high" ? "red" : row.severity === "moderate" ? "yellow" : "blue"}>{row.severity}</Chip>)}</div>
    </div>
  );
}
