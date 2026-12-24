"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { EventItem } from "@/lib/types";
import { formatDate } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Chip, MetricCard, statusTone } from "@/components/ui/metric";

export default function EventsPage() {
  const [rows, setRows] = useState<EventItem[]>([]);
  const [total, setTotal] = useState(0);
  const [eventType, setEventType] = useState("");
  const [endpoint, setEndpoint] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (eventType) params.set("event_type", eventType);
    if (endpoint) params.set("endpoint", endpoint);
    apiFetch<{ total: number; items: EventItem[] }>(`/api/v1/admin/events?${params}`)
      .then((data) => {
        setRows(data.items);
        setTotal(data.total);
      })
      .catch((err) => setError(err.message));
  }, [endpoint, eventType]);

  useEffect(() => { load(); }, [load]);

  const riskDelta = rows.reduce((sum, row) => sum + (row.risk_delta || 0), 0);
  const circumvention = rows.filter((row) => row.metadata?.circumvention === true).length;
  const synthetic = rows.filter((row) => row.metadata?.synthetic_target === true).length;

  function metadataChips(row: EventItem) {
    const chips = [];
    if (row.metadata?.synthetic_target === true) chips.push(<Chip key="synthetic" tone="yellow">synthetic</Chip>);
    if (row.metadata?.circumvention === true) chips.push(<Chip key="circumvention" tone="red">circumvention</Chip>);
    if (row.metadata?.probe_pattern) chips.push(<Chip key="probe" tone="yellow">{String(row.metadata.probe_pattern)}</Chip>);
    if (row.metadata?.experiment_variant) chips.push(<Chip key="variant" tone="blue">{String(row.metadata.experiment_variant)}</Chip>);
    if (typeof row.metadata?.response_time_ms === "number") chips.push(<Chip key="latency">{Math.round(row.metadata.response_time_ms)} ms</Chip>);
    return chips;
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Security event stream</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">Sanitized request events with explainable risk contributions and behavioral metadata.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Matching events" value={total} />
        <MetricCard label="Loaded events" value={rows.length} />
        <MetricCard label="Risk Δ loaded" value={riskDelta} tone={riskDelta > 0 ? "yellow" : "green"} />
        <MetricCard label="Circumvention loaded" value={circumvention} tone={circumvention ? "red" : "green"} />
      </div>

      <div className="flex flex-wrap gap-3">
        <Input placeholder="Event type" value={eventType} onChange={(event) => setEventType(event.target.value)} className="max-w-xs" />
        <Input placeholder="Endpoint" value={endpoint} onChange={(event) => setEndpoint(event.target.value)} className="max-w-xs" />
        <Button variant="secondary" onClick={load}>Filter</Button>
      </div>
      {error && <p className="text-red-700 dark:text-red-300">{error}</p>}

      <div className="overflow-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full min-w-[1180px] text-left text-sm">
          <thead className="bg-slate-100 text-xs uppercase dark:bg-slate-800">
            <tr><th className="p-3">Time</th><th className="p-3">Type</th><th className="p-3">Endpoint</th><th className="p-3">Method / status</th><th className="p-3">Risk Δ</th><th className="p-3">Signals</th><th className="p-3">Session</th></tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id} className="border-t border-slate-100 align-top dark:border-slate-800">
                <td className="p-3 text-xs">{formatDate(row.timestamp)}</td>
                <td className="p-3">{row.event_type}</td>
                <td className="p-3 font-mono text-xs">{row.endpoint}</td>
                <td className="p-3"><Badge tone={statusTone(row.status_code)}>{row.http_method} {row.status_code}</Badge></td>
                <td className="p-3 font-bold">{row.risk_delta}</td>
                <td className="p-3"><div className="flex flex-wrap gap-1">{metadataChips(row).length ? metadataChips(row) : <span className="text-xs text-slate-500">—</span>}</div></td>
                <td className="p-3 font-mono text-xs"><a href={`/admin/sessions/${row.session_id}`}>{row.session_id.slice(0, 8)}…</a></td>
              </tr>
            ))}
            {!rows.length && <tr><td className="p-4 text-slate-500" colSpan={7}>No matching events.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-slate-500 dark:text-slate-400">Synthetic-target events loaded: {synthetic}.</p>
    </div>
  );
}
