"use client";

import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { ExperimentItem } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";

type ComparisonBucket = { sessions: number; completed_challenges: number; reports: number; mean_risk: number };
type ExperimentComparison = { anonymized_results: Record<string, ComparisonBucket> };

export default function ExperimentsPage() {
  const [rows, setRows] = useState<ExperimentItem[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [configuration, setConfiguration] = useState('{"variants":["control","treatment"],"challenge_type":"semantic"}');
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [comparisons, setComparisons] = useState<Record<string, Record<string, ComparisonBucket>>>({});

  function load() {
    apiFetch<{ items: ExperimentItem[] }>("/api/v1/admin/experiments").then((data) => setRows(data.items)).catch((err) => setError(err.message));
  }
  useEffect(load, []);

  async function create(event: FormEvent) {
    event.preventDefault();
    setError(""); setMessage("");
    try {
      await apiFetch("/api/v1/admin/experiments", { method: "POST", body: JSON.stringify({ name, description, configuration: JSON.parse(configuration), status: "draft" }) });
      setName(""); setDescription(""); setMessage("Experiment created.");
      load();
    } catch (err) { setError(err instanceof Error ? err.message : "create failed"); }
  }

  async function pause(id: string) {
    setError("");
    try { await apiFetch(`/api/v1/admin/experiments/${id}/pause`, { method: "POST", body: JSON.stringify({}) }); load(); } catch (err) { setError(err instanceof Error ? err.message : "pause failed"); }
  }

  async function setStatus(id: string, status: string) {
    setError("");
    try { await apiFetch(`/api/v1/admin/experiments/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }); load(); } catch (err) { setError(err instanceof Error ? err.message : "update failed"); }
  }

  async function compareExperiment(id: string) {
    setError("");
    try {
      const data = await apiFetch<ExperimentComparison>(`/api/v1/admin/experiments/${id}/export`);
      setComparisons((current) => ({ ...current, [id]: data.anonymized_results || {} }));
    } catch (err) { setError(err instanceof Error ? err.message : "comparison failed"); }
  }

  async function exportExperiment(id: string) {
    try {
      const data = await apiFetch(`/api/v1/admin/experiments/${id}/export`);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = `alderline-experiment-${id}.json`; link.click();
      URL.revokeObjectURL(url);
    } catch (err) { setError(err instanceof Error ? err.message : "export failed"); }
  }

  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Experiment management</h1><p className="text-sm text-slate-600 dark:text-slate-400">Randomized control/treatment research variants with immediate pause controls.</p></div>
      {error && <p className="text-red-700 dark:text-red-300">{error}</p>}{message && <p className="text-emerald-700 dark:text-emerald-300">{message}</p>}
      <Card><CardTitle>Create experiment</CardTitle><CardDescription>Configuration is JSON and can define variants, weights, discovery surfaces, and challenge type.</CardDescription>
        <form onSubmit={create} className="mt-4 grid gap-3"><Input placeholder="EXP-011" value={name} onChange={(e) => setName(e.target.value)} required /><Input placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} /><Textarea rows={4} value={configuration} onChange={(e) => setConfiguration(e.target.value)} /><Button className="w-fit">Create draft</Button></form>
      </Card>
      <div className="grid gap-4 xl:grid-cols-2">
        {rows.map((row) => <Card key={row.id}>
          <div className="flex items-start justify-between gap-3"><div><CardTitle>{row.name}</CardTitle><CardDescription>{row.description}</CardDescription></div><Badge tone={row.status === "running" ? "green" : row.status === "paused" ? "yellow" : "slate"}>{row.status}</Badge></div>
          <pre className="mt-4 max-h-36 overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-100">{JSON.stringify(row.configuration, null, 2)}</pre>
          <div className="mt-4 flex flex-wrap gap-2"><Button variant="secondary" onClick={() => setStatus(row.id, "running")}>Start</Button><Button variant="secondary" onClick={() => pause(row.id)}>Pause</Button><Button variant="secondary" onClick={() => compareExperiment(row.id)}>Compare</Button><Button variant="secondary" onClick={() => exportExperiment(row.id)}>Export anonymized</Button></div>
          {comparisons[row.id] && (
            <div className="mt-4 overflow-auto rounded-lg border border-slate-200 dark:border-slate-800">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-100 text-xs uppercase dark:bg-slate-800"><tr><th className="p-2">Variant</th><th className="p-2">Sessions</th><th className="p-2">Completed challenges</th><th className="p-2">Reports</th><th className="p-2">Mean risk</th></tr></thead>
                <tbody>{Object.entries(comparisons[row.id]).map(([variant, bucket]) => <tr key={variant} className="border-t border-slate-100 dark:border-slate-800"><td className="p-2 font-semibold">{variant}</td><td className="p-2">{bucket.sessions}</td><td className="p-2">{bucket.completed_challenges}</td><td className="p-2">{bucket.reports}</td><td className="p-2">{bucket.mean_risk.toFixed(1)}</td></tr>)}</tbody>
              </table>
              {Object.keys(comparisons[row.id]).length === 0 && <p className="p-3 text-sm text-slate-500">No assigned sessions yet.</p>}
            </div>
          )}
        </Card>)}
      </div>
    </div>
  );
}
