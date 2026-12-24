"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { ClusterItem } from "@/lib/types";
import { formatDate } from "@/lib/format";
import { Badge, riskTone } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Chip, MetricCard } from "@/components/ui/metric";
import { Button } from "@/components/ui/button";

async function downloadExport() {
  const response = await fetch("/api/v1/admin/export", { credentials: "include" });
  if (!response.ok) throw new Error(`Export failed (${response.status})`);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "agentcanary-export.json";
  anchor.click();
  URL.revokeObjectURL(url);
}

export default function ClustersPage() {
  const [rows, setRows] = useState<ClusterItem[]>([]);
  const [error, setError] = useState("");
  const [exportError, setExportError] = useState("");

  useEffect(() => {
    apiFetch<{ items: ClusterItem[] }>("/api/v1/admin/clusters").then((data) => setRows(data.items)).catch((err) => setError(err.message));
  }, []);

  const returning = rows.filter((row) => row.session_count > 1).length;
  const inconsistent = rows.filter((row) => row.inconsistent_attestations).length;

  async function handleExport() {
    setExportError("");
    try {
      await downloadExport();
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "Export failed");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Client clusters</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Sessions grouped by pseudonymous client fingerprint, so returning agents can be recognized even when they change names or stories.
          </p>
        </div>
        <div>
          <Button variant="secondary" onClick={handleExport}>Download anonymized export</Button>
          {exportError && <p className="mt-1 text-xs text-red-700 dark:text-red-300">{exportError}</p>}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Clusters" value={rows.length} />
        <MetricCard label="Returning setups" value={returning} tone={returning ? "yellow" : "green"} />
        <MetricCard label="Inconsistent attestations" value={inconsistent} tone={inconsistent ? "red" : "green"} />
        <MetricCard label="Highest risk" value={rows.reduce((max, row) => Math.max(max, row.max_risk_score), 0)} />
      </div>

      {error && <p className="text-red-700 dark:text-red-300">{error}</p>}

      <div className="space-y-4">
        {rows.map((row) => (
          <Card key={row.fingerprint}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="font-mono text-xs text-slate-500 dark:text-slate-400">{row.fingerprint.slice(0, 16)}…</p>
                <p className="mt-1 text-sm">
                  <strong>{row.session_count}</strong> session{row.session_count === 1 ? "" : "s"} · {row.attestation_count} attestation{row.attestation_count === 1 ? "" : "s"}
                </p>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  First seen {formatDate(row.first_seen_at)} · last seen {formatDate(row.last_seen_at)}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={riskTone(row.max_risk_score)}>risk {row.max_risk_score}</Badge>
                {row.inconsistent_attestations && <Chip tone="red">inconsistent attestations</Chip>}
                {row.session_count > 1 && <Chip tone="yellow">returned</Chip>}
              </div>
            </div>

            <div className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
              <p><strong>Classifications:</strong> {row.classifications.join(", ") || "—"}</p>
              <p><strong>Declared names:</strong> {row.declared_names.join(", ") || "—"}</p>
              <p><strong>Declared harnesses:</strong> {row.declared_harnesses.join(", ") || "—"}</p>
              <p><strong>Declared models:</strong> {row.declared_models.join(", ") || "—"}</p>
              <p><strong>Declared regions:</strong> {row.declared_regions.join(", ") || "—"}</p>
            </div>

            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              {row.session_ids.map((id) => (
                <a key={id} href={`/admin/sessions/${id}`} className="font-mono text-sky-700 underline dark:text-sky-300">{id.slice(0, 8)}…</a>
              ))}
            </div>
          </Card>
        ))}
        {!rows.length && !error && <Card>No client clusters recorded yet.</Card>}
      </div>
    </div>
  );
}
