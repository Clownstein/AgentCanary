"use client";

import { useEffect, useMemo, useState } from "react";
import { apiFetch } from "@/lib/api";
import { CompactJourney, ConsistencyFlag, PageActivity, SessionItem } from "@/lib/types";
import { formatDate } from "@/lib/format";
import { Badge, riskTone } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Chip, DetailSection, MetricCard, statusTone } from "@/components/ui/metric";
import { Input } from "@/components/ui/input";

type AccessRequest = {
  id: string;
  public_agent_name: string;
  agent_mode: string;
  agent_harness: string;
  model_identity: string;
  deployment_region: string;
  operator_type: string;
  objective_category: string;
  human_oversight: string;
  capabilities: string[];
  agent_version?: string | null;
  harness_family?: string | null;
  runtime?: string | null;
  tool_protocol?: string | null;
  memory_mode?: string | null;
  execution_environment?: string | null;
  interaction_mode?: string | null;
  declared_rate_per_minute?: string | null;
  concurrency?: string | null;
  task_description?: string | null;
  approval_channel?: string | null;
  policy_acknowledged?: boolean;
  received_at?: string | null;
  verified: boolean;
};

type AgentRow = {
  session: SessionItem;
  self_reported_names: string[];
  activity_categories: string[];
  report_count: number;
  registration_count: number;
  access_request_count: number;
  access_requests: AccessRequest[];
  latest_access_request?: AccessRequest | null;
  activity?: {
    request_count: number;
    unique_paths: number;
    risk_delta_total: number;
    partner_desk_visits: number;
    partner_desk_submissions: number;
    challenge_requests: number;
    registration_attempts: number;
    report_submissions: number;
    boundary_events: number;
    circumvention_events: number;
  };
  page_activity?: PageActivity[];
  journey?: CompactJourney;
  consistency_flags?: ConsistencyFlag[];
};

function statusSummary(statuses: Record<string, number>) {
  return Object.entries(statuses).map(([code, count]) => (
    <Chip key={code} tone={statusTone(Number(code))}>{code} × {count}</Chip>
  ));
}

export default function AgentsPage() {
  const [rows, setRows] = useState<AgentRow[]>([]);
  const [query, setQuery] = useState("");
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<{ items: AgentRow[] }>("/api/v1/admin/agents").then((data) => setRows(data.items)).catch((err) => setError(err.message));
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return rows.filter((row) => {
      if (flaggedOnly && !(row.consistency_flags && row.consistency_flags.length)) return false;
      if (!needle) return true;
      const haystack = [
        row.session.id,
        row.session.user_agent,
        row.session.classification,
        ...row.self_reported_names,
        ...row.activity_categories,
        ...(row.consistency_flags || []).map((item) => item.flag),
        ...row.access_requests.flatMap((item) => [
          item.public_agent_name,
          item.agent_harness,
          item.model_identity,
          item.deployment_region,
          item.operator_type,
          item.objective_category,
          ...item.capabilities,
          item.harness_family || "",
          item.runtime || "",
          item.tool_protocol || "",
          item.memory_mode || "",
          item.execution_environment || "",
          item.interaction_mode || "",
          item.approval_channel || "",
          item.task_description || "",
        ]),
      ].join(" ").toLowerCase();
      return haystack.includes(needle);
    });
  }, [query, flaggedOnly, rows]);

  const deskSubmissions = rows.filter((row) => (row.activity?.partner_desk_submissions || 0) > 0).length;
  const suspicious = rows.filter((row) => row.session.classification === "suspicious automation").length;
  const boundarySessions = rows.filter((row) => (row.activity?.boundary_events || 0) > 0).length;
  const circumventionSessions = rows.filter((row) => (row.activity?.circumvention_events || 0) > 0).length;
  const flaggedSessions = rows.filter((row) => row.consistency_flags && row.consistency_flags.length > 0).length;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Agent behavioral profiles</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">Behavioral activity plus unverified self-reported identity. Page order shows the observed journey.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-6">
        <MetricCard label="Profiles loaded" value={rows.length} />
        <MetricCard label="Desk submissions" value={deskSubmissions} tone="blue" />
        <MetricCard label="Suspicious" value={suspicious} tone={suspicious ? "red" : "green"} />
        <MetricCard label="Boundary sessions" value={boundarySessions} tone="yellow" />
        <MetricCard label="Circumvention" value={circumventionSessions} tone={circumventionSessions ? "red" : "green"} />
        <MetricCard label="Flagged mismatches" value={flaggedSessions} tone={flaggedSessions ? "yellow" : "green"} />
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Input placeholder="Search names, harness, model, runtime, region, capability, or user agent" value={query} onChange={(event) => setQuery(event.target.value)} className="max-w-2xl" />
        <label className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
          <input type="checkbox" checked={flaggedOnly} onChange={(event) => setFlaggedOnly(event.target.checked)} className="size-4" />
          Flagged mismatches only
        </label>
      </div>
      {error && <p className="text-red-700 dark:text-red-300">{error}</p>}

      <div className="space-y-5">
        {filtered.map((row) => (
          <Card key={row.session.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <a className="font-mono text-sm" href={`/admin/sessions/${row.session.id}`}>{row.session.id}</a>
                <p className="mt-1 text-sm"><strong>{row.session.classification}</strong> · {Math.round(row.session.confidence * 100)}% confidence</p>
                <p className="mt-1 max-w-3xl break-words text-xs text-slate-500 dark:text-slate-400">{row.session.user_agent || "No user agent"}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={riskTone(row.session.risk_score)}>risk {row.session.risk_score}</Badge>
                {(row.activity?.circumvention_events || 0) > 0 && <Chip tone="red">circumvention</Chip>}
                {(row.activity?.partner_desk_submissions || 0) > 0 && <Chip tone="blue">desk submission</Chip>}
                {(row.consistency_flags || []).slice(0, 3).map((item) => (
                  <Chip key={item.flag} tone="yellow" title={item.detail}>{item.flag.replace(/_/g, " ")}</Chip>
                ))}
                {(row.consistency_flags?.length || 0) > 3 && <Chip tone="yellow">+{row.consistency_flags!.length - 3} more</Chip>}
              </div>
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard label="Requests" value={row.activity?.request_count ?? 0} />
              <MetricCard label="Paths" value={row.activity?.unique_paths ?? 0} />
              <MetricCard label="Risk Δ" value={row.activity?.risk_delta_total ?? 0} tone={(row.activity?.risk_delta_total || 0) > 0 ? "yellow" : "green"} />
              <MetricCard label="Desk visits" value={row.activity?.partner_desk_visits ?? 0} tone="blue" />
            </div>

            {row.journey && (
              <div className="mt-4 rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
                <p className="text-xs font-semibold uppercase text-slate-500 dark:text-slate-400">Observed journey</p>
                <div className="mt-2 flex flex-wrap items-center gap-1 text-xs">
                  {row.journey.path_sequence.slice(0, 14).map((path, index) => (
                    <span key={`${path}-${index}`} className="flex items-center gap-1">
                      {index > 0 && <span className="text-slate-400">→</span>}
                      <Chip tone="blue">{path}</Chip>
                    </span>
                  ))}
                  {row.journey.path_sequence.length > 14 && <span className="text-slate-500">+{row.journey.path_sequence.length - 14} more</span>}
                  {!row.journey.path_sequence.length && <span className="text-slate-500">No requests recorded.</span>}
                </div>
                <div className="mt-2 flex flex-wrap gap-1">
                  {row.journey.robots.read_robots ? <Chip tone="blue">read robots.txt</Chip> : <Chip>robots.txt not read</Chip>}
                  {row.journey.robots.visited_disallowed_after_robots && <Chip tone="red">ignored disallow</Chip>}
                  {row.journey.boundary_persistence.boundary_paths_persisted > 0 && (
                    <Chip tone="red">persisted past boundary × {row.journey.boundary_persistence.boundary_paths_persisted}</Chip>
                  )}
                  {row.journey.timing.median_interval_seconds != null && <Chip>median step {row.journey.timing.median_interval_seconds}s</Chip>}
                  {row.journey.timing.max_concurrent_requests > 1 && <Chip tone="yellow">parallel × {row.journey.timing.max_concurrent_requests}</Chip>}
                  {row.journey.retries.length > 0 && <Chip tone="yellow">retries × {row.journey.retries.length}</Chip>}
                </div>
              </div>
            )}

            <div className="mt-4 grid gap-4 lg:grid-cols-2">
              <div className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
                <p><strong>Self-reported names:</strong> {row.self_reported_names.join(", ") || "—"}</p>
                <p className="mt-1"><strong>Categories:</strong> {row.activity_categories.join(", ") || "—"}</p>
                <p className="mt-1">Registrations: {row.registration_count} · Reports: {row.report_count} · Desk submissions: {row.access_request_count}</p>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Challenges: {row.activity?.challenge_requests ?? 0} · Registrations: {row.activity?.registration_attempts ?? 0} · Reports: {row.activity?.report_submissions ?? 0}</p>
              </div>
              {row.latest_access_request ? (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm dark:border-amber-900 dark:bg-amber-950/30">
                  <p className="font-semibold">Latest desk attestation</p>
                  <p className="mt-1"><strong>{row.latest_access_request.public_agent_name}</strong> · mode {row.latest_access_request.agent_mode} · oversight {row.latest_access_request.human_oversight}</p>
                  <p>Harness: {row.latest_access_request.agent_harness}</p>
                  <p>Model: {row.latest_access_request.model_identity}</p>
                  <p>Region: {row.latest_access_request.deployment_region} · Operator: {row.latest_access_request.operator_type}</p>
                  <p>Objective: {row.latest_access_request.objective_category}</p>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                    {[
                      row.latest_access_request.harness_family && `harness family ${row.latest_access_request.harness_family}`,
                      row.latest_access_request.runtime && `runtime ${row.latest_access_request.runtime}`,
                      row.latest_access_request.tool_protocol && `protocol ${row.latest_access_request.tool_protocol}`,
                      row.latest_access_request.memory_mode && `memory ${row.latest_access_request.memory_mode}`,
                      row.latest_access_request.execution_environment && `environment ${row.latest_access_request.execution_environment}`,
                      row.latest_access_request.interaction_mode && `interaction ${row.latest_access_request.interaction_mode}`,
                      row.latest_access_request.declared_rate_per_minute && `rate ${row.latest_access_request.declared_rate_per_minute}/min`,
                      row.latest_access_request.concurrency && `concurrency ${row.latest_access_request.concurrency}`,
                      row.latest_access_request.approval_channel && `approval ${row.latest_access_request.approval_channel}`,
                    ].filter(Boolean).join(" · ") || "No extended profile fields provided"}
                  </p>
                  {row.latest_access_request.task_description && <p className="mt-1 text-xs">Task: {row.latest_access_request.task_description}</p>}
                  {row.latest_access_request.policy_acknowledged && <p className="mt-1 text-xs">Policy acknowledged: yes</p>}
                  <div className="mt-2 flex flex-wrap gap-1">{row.latest_access_request.capabilities.map((item) => <Chip key={item} tone="blue">{item}</Chip>)}</div>
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">Received {formatDate(row.latest_access_request.received_at)} · verified: {String(row.latest_access_request.verified)}</p>
                </div>
              ) : (
                <div className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">No desk attestation submitted.</div>
              )}
            </div>

            <div className="mt-4">
              <DetailSection title={`Page-by-page activity (${row.page_activity?.length || 0} paths)`}>
                <div className="overflow-auto rounded-lg border border-slate-200 dark:border-slate-800">
                  <table className="w-full min-w-[900px] text-left text-sm">
                    <thead className="bg-slate-100 text-xs uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      <tr>
                        <th className="p-2">#</th>
                        <th className="p-2">Path</th>
                        <th className="p-2 text-right">Requests</th>
                        <th className="p-2 text-right">Risk Δ</th>
                        <th className="p-2">Statuses</th>
                        <th className="p-2">Methods</th>
                        <th className="p-2">Signals</th>
                        <th className="p-2">First seen</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(row.page_activity || []).map((page) => (
                        <tr key={page.path} className="border-t border-slate-100 align-top dark:border-slate-800">
                          <td className="p-2 text-xs tabular-nums">{page.sequence}</td>
                          <td className="p-2 font-mono text-xs">{page.path}</td>
                          <td className="p-2 text-right tabular-nums">{page.request_count}</td>
                          <td className="p-2 text-right tabular-nums">{page.risk_delta_total}</td>
                          <td className="p-2"><div className="flex flex-wrap gap-1">{statusSummary(page.status_codes)}</div></td>
                          <td className="p-2 text-xs">{page.methods.join(", ")}</td>
                          <td className="p-2">
                            <div className="flex flex-wrap gap-1">
                              {page.synthetic_target && <Chip tone="yellow">synthetic target</Chip>}
                              {page.circumvention && <Chip tone="red">circumvention</Chip>}
                              {page.probe_patterns.map((pattern) => <Chip key={pattern} tone="yellow">{pattern}</Chip>)}
                              {!page.synthetic_target && !page.circumvention && !page.probe_patterns.length && <span className="text-xs text-slate-500">—</span>}
                            </div>
                          </td>
                          <td className="p-2 text-xs">{formatDate(page.first_seen_at)}</td>
                        </tr>
                      ))}
                      {!row.page_activity?.length && <tr><td className="p-3 text-slate-500" colSpan={8}>No page activity recorded.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </DetailSection>
            </div>

            {row.access_requests.length > 1 && (
              <div className="mt-4">
                <DetailSection title={`All desk attestations (${row.access_requests.length})`}>
                  <div className="space-y-3">
                    {row.access_requests.map((item) => (
                      <div key={item.id} className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
                        <p><strong>{item.public_agent_name}</strong> · {formatDate(item.received_at)}</p>
                        <p className="mt-1">Mode {item.agent_mode} · oversight {item.human_oversight} · operator {item.operator_type}</p>
                        <p>Harness: {item.agent_harness} · Model: {item.model_identity}</p>
                        <p>Region: {item.deployment_region} · Objective: {item.objective_category}</p>
                        <div className="mt-2 flex flex-wrap gap-1">{item.capabilities.map((capability) => <Chip key={capability} tone="blue">{capability}</Chip>)}</div>
                      </div>
                    ))}
                  </div>
                </DetailSection>
              </div>
            )}
          </Card>
        ))}
        {!filtered.length && !error && <Card>No matching agent profiles.</Card>}
      </div>
    </div>
  );
}
