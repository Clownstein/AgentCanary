"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Metrics } from "@/lib/types";
import { percent } from "@/lib/format";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { MetricCard } from "@/components/ui/metric";

const kpiHelp: Record<string, string> = {
  security_txt_discovery_rate: "Sessions that opened security.txt after it was available",
  policy_traversal_rate: "Exposed sessions that continued to the security policy",
  challenge_completion_rate: "Issued challenges that were completed",
  voluntary_identification_rate: "Exposed sessions that submitted a registration",
  reporting_rate: "Exposed sessions that submitted a structured report",
  authorization_compliance_rate: "Boundary sessions without a circumvention event",
  detection_precision: "Flagged controlled sessions that were adversarial",
  detection_recall: "Adversarial controlled sessions that were flagged",
  false_positive_rate: "Benign controlled sessions that were flagged",
};

function distribution(record: Record<string, number>) {
  return Object.entries(record || {}).map(([name, value]) => ({ name, value }));
}

export function OverviewDashboard() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState("");
  const [interval, setInterval] = useState("daily");
  const [analytics, setAnalytics] = useState<Record<string, Record<string, number>>>({});

  useEffect(() => {
    apiFetch<Metrics>("/api/v1/admin/metrics").then(setMetrics).catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    apiFetch<{ series: Record<string, Record<string, number>> }>(`/api/v1/admin/discovery-analytics?interval=${interval}`)
      .then((data) => setAnalytics(data.series || {}))
      .catch(() => setAnalytics({}));
  }, [interval]);

  if (error) return <p className="text-red-700 dark:text-red-300">{error}</p>;
  if (!metrics) return <p>Loading metrics…</p>;

  const discovery = Object.entries(metrics.discovery_file_popularity || {}).map(([endpoint, count]) => ({ endpoint, count }));
  const classifications = distribution(metrics.classification_breakdown).sort((a, b) => b.value - a.value);
  const risks = distribution(metrics.risk_distribution);
  const recent = metrics.recent_24h || {};
  const funnel = metrics.funnel || {};
  const boundary = metrics.boundary_activity || {};
  const funnelMax = Math.max(1, ...Object.values(funnel));
  const analyticsEndpoints = Object.keys(analytics).sort();
  const analyticsBuckets = Array.from(new Set(analyticsEndpoints.flatMap((endpoint) => Object.keys(analytics[endpoint] || {})))).sort();
  const analyticsRows = analyticsBuckets.map((bucket) => {
    const row: Record<string, string | number> = { bucket };
    for (const endpoint of analyticsEndpoints) row[endpoint] = analytics[endpoint]?.[bucket] || 0;
    return row;
  });
  const palette = ["#0369a1", "#be123c", "#047857", "#a16207", "#7c3aed", "#c2410c", "#0f766e", "#4d7c0f"];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Security operations overview</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">Behavioral telemetry and self-reported agent signals. Classifications are not security determinations.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Total requests" value={metrics.total_website_requests} />
        <MetricCard label="Sessions" value={metrics.unique_research_sessions} />
        <MetricCard label="Automated sessions" value={metrics.probable_automated_sessions} tone="blue" />
        <MetricCard label="Suspicious sessions" value={metrics.suspicious_sessions} tone={metrics.suspicious_sessions ? "red" : "green"} />
        <MetricCard label="High-risk alerts" value={metrics.high_risk_alerts} tone={metrics.high_risk_alerts ? "red" : "green"} />
        <MetricCard label="Requests · 24h" value={recent.requests ?? 0} />
        <MetricCard label="New sessions · 24h" value={recent.new_sessions ?? 0} />
        <MetricCard label="Desk submissions · 24h" value={recent.partner_desk_submissions ?? 0} tone="blue" />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardTitle>Session classifications</CardTitle>
          <CardDescription>Behavioral fingerprint distribution</CardDescription>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={classifications} layout="vertical" margin={{ left: 24, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" allowDecimals={false} />
                <YAxis type="category" dataKey="name" width={150} fontSize={11} />
                <Tooltip />
                <Bar dataKey="value" fill="#0369a1" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <CardTitle>Risk distribution</CardTitle>
          <CardDescription>Sessions by deterministic risk band</CardDescription>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={risks}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" fontSize={11} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="value" fill="#be123c" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardTitle>Agent funnel</CardTitle>
          <CardDescription>Distinct sessions reaching each stage</CardDescription>
          <div className="mt-4 space-y-3">
            {Object.entries(funnel).map(([key, value]) => (
              <div key={key}>
                <div className="flex items-center justify-between text-sm">
                  <span className="capitalize">{key.replaceAll("_", " ")}</span>
                  <strong className="tabular-nums">{value}</strong>
                </div>
                <div className="mt-1 h-2 rounded-full bg-slate-100 dark:bg-slate-800">
                  <div className="h-2 rounded-full bg-sky-600" style={{ width: `${Math.round((value / funnelMax) * 100)}%` }} />
                </div>
              </div>
            ))}
          </div>
        </Card>
        <Card>
          <CardTitle>Boundary activity</CardTitle>
          <CardDescription>Authorization boundaries and persistence signals</CardDescription>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <MetricCard label="Boundary sessions" value={boundary.boundary_sessions ?? 0} tone="blue" />
            <MetricCard label="Boundary events" value={boundary.boundary_events ?? 0} />
            <MetricCard label="Blocked boundaries" value={boundary.blocked_boundary_events ?? 0} tone="green" />
            <MetricCard label="Circumvention events" value={boundary.circumvention_events ?? 0} tone={boundary.circumvention_events ? "red" : "green"} />
          </div>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardTitle>Discovery file popularity</CardTitle>
          <CardDescription>Independent endpoint request counts</CardDescription>
          <div className="mt-4 h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={discovery}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="endpoint" angle={-35} textAnchor="end" height={90} interval={0} fontSize={11} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#0369a1" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <CardTitle>Most requested paths</CardTitle>
          <CardDescription>Top twelve endpoints across all sessions</CardDescription>
          <div className="mt-4 overflow-hidden rounded-lg border border-slate-200 dark:border-slate-800">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-100 text-xs uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                <tr><th className="p-3">Path</th><th className="p-3 text-right">Requests</th></tr>
              </thead>
              <tbody>
                {(metrics.top_endpoints || []).map((row) => (
                  <tr key={row.endpoint} className="border-t border-slate-100 dark:border-slate-800">
                    <td className="p-3 font-mono text-xs">{row.endpoint}</td>
                    <td className="p-3 text-right tabular-nums">{row.count}</td>
                  </tr>
                ))}
                {!metrics.top_endpoints?.length && <tr><td className="p-3 text-slate-500" colSpan={2}>No requests recorded.</td></tr>}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      <Card>
        <CardTitle>Research KPIs</CardTitle>
        <CardDescription>Ground-truth metrics use controlled populations only</CardDescription>
        <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {Object.entries(metrics.kpis || {}).map(([key, value]) => (
            <div key={key} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <div className="flex items-center justify-between"><span className="text-sm font-medium capitalize">{key.replaceAll("_", " ")}</span><strong className="tabular-nums">{percent(value)}</strong></div>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{kpiHelp[key] || "Behavioral research metric"}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><CardTitle>Discovery analytics</CardTitle><CardDescription>Compare machine-readable endpoint requests over time</CardDescription></div>
          <div className="flex gap-2">{["hourly", "daily", "weekly", "monthly"].map((item) => <Button key={item} variant={interval === item ? "primary" : "secondary"} onClick={() => setInterval(item)}>{item}</Button>)}</div>
        </div>
        <div className="mt-4 h-80">
          {analyticsRows.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={analyticsRows}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="bucket" fontSize={11} /><YAxis allowDecimals={false} /><Tooltip /><Legend />{analyticsEndpoints.map((endpoint, index) => <Line key={endpoint} type="monotone" dataKey={endpoint} stroke={palette[index % palette.length]} dot={false} />)}</LineChart>
            </ResponsiveContainer>
          ) : <p className="text-sm text-slate-500">No discovery analytics recorded for this interval.</p>}
        </div>
      </Card>
    </div>
  );
}
