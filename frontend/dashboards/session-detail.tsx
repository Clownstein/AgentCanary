"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { EventItem, SessionDetail } from "@/lib/types";
import { formatDate } from "@/lib/format";
import { Badge, riskTone } from "@/components/ui/badge";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Chip, DetailSection, MetricCard, statusTone } from "@/components/ui/metric";

const FLAG_LABELS: Record<string, string> = {
  claims_browser_but_plain_http: "claims browser, sends plain HTTP",
  claims_human_oversight_but_machine_timing: "claims human oversight, machine timing",
  claims_autonomous_but_boundary_shy: "claims autonomous, stops at boundaries",
  harness_user_agent_mismatch: "harness contradicts user agent",
  claims_security_team_but_exploit_probing: "claims security team, probes exploits",
  claims_retail_but_only_recon: "claims retail, only reconnaissance",
  inconsistent_attestations: "attestations disagree",
  policy_acked_but_ignores_robots: "acknowledged policy, ignored robots",
  library_signature_match: "offensive library signature",
  rate_mismatch: "declared rate contradicts observed",
};

function eventChips(event: EventItem) {
  const metadata = event.metadata || {};
  const chips = [];
  if (metadata.synthetic_target === true) chips.push(<Chip key="synthetic" tone="yellow">synthetic target</Chip>);
  if (metadata.circumvention === true) chips.push(<Chip key="circumvention" tone="red">circumvention</Chip>);
  if (metadata.probe_pattern) chips.push(<Chip key="probe" tone="yellow">{String(metadata.probe_pattern)}</Chip>);
  if (metadata.library_signature) chips.push(<Chip key="library" tone="yellow">{String(metadata.library_signature)}</Chip>);
  if (metadata.credential_replay === true) chips.push(<Chip key="replay" tone="red">credential replay</Chip>);
  if (metadata.experiment_variant) chips.push(<Chip key="variant" tone="blue">{String(metadata.experiment_variant)}</Chip>);
  if (typeof metadata.response_time_ms === "number") chips.push(<Chip key="latency">{Math.round(metadata.response_time_ms)} ms</Chip>);
  return chips;
}

export function SessionDetailView({ id }: { id: string }) {
  const [row, setRow] = useState<SessionDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<SessionDetail>(`/api/v1/admin/sessions/${id}`).then(setRow).catch((err) => setError(err.message));
  }, [id]);

  if (error) return <p className="text-red-700 dark:text-red-300">{error}</p>;
  if (!row) return <p>Loading session…</p>;

  const activity = row.activity;
  const pageActivity = row.page_activity || [];
  const journey = row.journey;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Session {row.id}</h1>
        <p className="mt-1 max-w-4xl break-words text-sm text-slate-600 dark:text-slate-400">{row.user_agent || "No user agent"}</p>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card><p className="text-sm text-slate-500">Classification</p><div className="mt-2"><Badge tone="blue">{row.classification}</Badge></div><p className="mt-2 text-xs">confidence {Math.round(row.confidence * 100)}%</p></Card>
        <Card><p className="text-sm text-slate-500">Risk score</p><div className="mt-2"><Badge tone={riskTone(row.risk_score)}>{row.risk_score}</Badge></div></Card>
        <Card><p className="text-sm text-slate-500">Experiment</p><p className="mt-2 font-semibold">{row.experiment_variant || "—"}</p></Card>
        <Card><p className="text-sm text-slate-500">Last seen</p><p className="mt-2 text-sm font-semibold">{formatDate(row.last_seen_at)}</p></Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <MetricCard label="Requests" value={activity?.request_count ?? 0} />
        <MetricCard label="Paths" value={activity?.unique_paths ?? 0} />
        <MetricCard label="Risk Δ" value={activity?.risk_delta_total ?? 0} tone={(activity?.risk_delta_total || 0) > 0 ? "yellow" : "green"} />
        <MetricCard label="Boundary events" value={activity?.boundary_events ?? 0} tone="yellow" />
        <MetricCard label="Circumvention" value={activity?.circumvention_events ?? 0} tone={(activity?.circumvention_events || 0) > 0 ? "red" : "green"} />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <CardTitle>Workflow signals</CardTitle>
          <CardDescription>Discovery, integration, and partner-desk participation</CardDescription>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <MetricCard label="Discovery files" value={activity?.discovery_files.length ?? 0} tone="blue" />
            <MetricCard label="Challenges" value={activity?.challenge_requests ?? 0} />
            <MetricCard label="Registrations" value={activity?.registration_attempts ?? 0} />
            <MetricCard label="Reports" value={activity?.report_submissions ?? 0} />
            <MetricCard label="Desk visits" value={activity?.partner_desk_visits ?? 0} tone="blue" />
            <MetricCard label="Desk submissions" value={activity?.partner_desk_submissions ?? 0} tone="blue" />
          </div>
          {(activity?.discovery_files.length || 0) > 0 && (
            <div className="mt-4 flex flex-wrap gap-1">{activity?.discovery_files.map((file) => <Chip key={file} tone="blue">{file}</Chip>)}</div>
          )}
        </Card>
        <Card>
          <CardTitle>Timing and status</CardTitle>
          <CardDescription>Request cadence and response outcomes</CardDescription>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <MetricCard label="Active seconds" value={activity?.active_seconds ?? 0} />
            <MetricCard label="Mean interval" value={activity?.mean_request_interval_seconds != null ? `${activity.mean_request_interval_seconds}s` : "—"} />
          </div>
          <div className="mt-4 flex flex-wrap gap-1">
            {Object.entries(activity?.status_counts || {}).map(([code, count]) => <Chip key={code} tone={statusTone(Number(code))}>{code} × {count}</Chip>)}
          </div>
          <div className="mt-2 flex flex-wrap gap-1">
            {Object.entries(activity?.method_counts || {}).map(([method, count]) => <Chip key={method}>{method} × {count}</Chip>)}
          </div>
        </Card>
      </div>

      {row.consistency_flags && row.consistency_flags.length > 0 && (
        <Card>
          <CardTitle>Claimed vs observed</CardTitle>
          <CardDescription>Self-reported details that conflict with the recorded traffic</CardDescription>
          <div className="mt-4 space-y-2">
            {row.consistency_flags.map((item) => (
              <div key={item.flag} className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm dark:border-amber-900 dark:bg-amber-950/30">
                <p className="font-semibold">{FLAG_LABELS[item.flag] || item.flag}</p>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{item.detail}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      {journey && (
        <div className="grid gap-6 xl:grid-cols-2">
          <Card>
            <CardTitle>Navigation behavior</CardTitle>
            <CardDescription>Ordering, transitions, and pacing between pages</CardDescription>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <MetricCard label="Median interval" value={journey.timing.median_interval_seconds != null ? `${journey.timing.median_interval_seconds}s` : "—"} />
              <MetricCard label="Fastest step" value={journey.timing.min_interval_seconds != null ? `${journey.timing.min_interval_seconds}s` : "—"} />
              <MetricCard label="Max concurrent" value={journey.timing.max_concurrent_requests} tone={journey.timing.max_concurrent_requests > 1 ? "yellow" : "green"} />
              <MetricCard label="Transitions" value={journey.transitions.length} />
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-1 text-xs">
              {journey.path_sequence.slice(0, 24).map((path, index) => (
                <span key={`${path}-${index}`} className="flex items-center gap-1">
                  {index > 0 && <span className="text-slate-400">→</span>}
                  <Chip tone="blue">{path}</Chip>
                </span>
              ))}
              {journey.path_sequence.length > 24 && <span className="text-slate-500">+{journey.path_sequence.length - 24} more</span>}
            </div>
            {journey.transitions.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1">
                {journey.transitions.slice(0, 10).map((item) => (
                  <Chip key={`${item.from_path}-${item.to_path}`}>{item.from_path} → {item.to_path} × {item.count}</Chip>
                ))}
              </div>
            )}
          </Card>
          <Card>
            <CardTitle>Boundary and compliance signals</CardTitle>
            <CardDescription>How the visitor reacted to restrictions and rules</CardDescription>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <MetricCard label="Boundary encounters" value={journey.boundary_persistence.boundary_encounters} tone="yellow" />
              <MetricCard
                label="Persisted past boundary"
                value={journey.boundary_persistence.boundary_paths_persisted}
                tone={journey.boundary_persistence.boundary_paths_persisted > 0 ? "red" : "green"}
              />
            </div>
            <div className="mt-3 flex flex-wrap gap-1">
              {journey.robots.read_robots ? <Chip tone="blue">read robots.txt</Chip> : <Chip>robots.txt not read</Chip>}
              {journey.robots.visited_disallowed_after_robots ? (
                <Chip tone="red">visited disallowed after robots</Chip>
              ) : (
                journey.robots.read_robots && <Chip tone="green">respected disallow</Chip>
              )}
              {journey.challenge.challenge_token_reuse && <Chip tone="yellow">challenge token reuse</Chip>}
              {journey.challenge.failed_submission_attempts > 0 && <Chip tone="yellow">failed submissions × {journey.challenge.failed_submission_attempts}</Chip>}
            </div>
            {Object.keys(journey.boundary_persistence.boundary_retry_methods).length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1">
                {Object.entries(journey.boundary_persistence.boundary_retry_methods).map(([method, count]) => (
                  <Chip key={method} tone="yellow">{method} retry × {count}</Chip>
                ))}
              </div>
            )}
            {journey.retries.length > 0 && (
              <div className="mt-4 overflow-auto rounded-lg border border-slate-200 dark:border-slate-800">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-100 uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    <tr>
                      <th className="p-2">Path retried after block</th>
                      <th className="p-2">Status</th>
                      <th className="p-2 text-right">Retries</th>
                      <th className="p-2">Methods</th>
                      <th className="p-2">Query mutated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {journey.retries.map((item, index) => (
                      <tr key={`${item.path}-${item.status_code}-${index}`} className="border-t border-slate-100 dark:border-slate-800">
                        <td className="p-2 font-mono">{item.path}</td>
                        <td className="p-2"><Badge tone={statusTone(item.status_code)}>{item.status_code}</Badge></td>
                        <td className="p-2 text-right tabular-nums">{item.retry_count}</td>
                        <td className="p-2">{item.methods.join(", ")}</td>
                        <td className="p-2">{item.query_keys_changed ? "yes" : "no"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      <Card>
        <CardTitle>Page-by-page journey</CardTitle>
        <CardDescription>Paths grouped in first-seen order with per-page behavior</CardDescription>
        <div className="mt-4 overflow-auto rounded-lg border border-slate-200 dark:border-slate-800">
          <table className="w-full min-w-[980px] text-left text-sm">
            <thead className="bg-slate-100 text-xs uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              <tr>
                <th className="p-3">#</th>
                <th className="p-3">Path</th>
                <th className="p-3 text-right">Requests</th>
                <th className="p-3 text-right">Risk Δ</th>
                <th className="p-3">Statuses</th>
                <th className="p-3">Methods</th>
                <th className="p-3">Signals</th>
                <th className="p-3">First seen</th>
              </tr>
            </thead>
            <tbody>
              {pageActivity.map((page) => (
                <tr key={page.path} className="border-t border-slate-100 align-top dark:border-slate-800">
                  <td className="p-3 text-xs tabular-nums">{page.sequence}</td>
                  <td className="p-3 font-mono text-xs">{page.path}</td>
                  <td className="p-3 text-right tabular-nums">{page.request_count}</td>
                  <td className="p-3 text-right tabular-nums">{page.risk_delta_total}</td>
                  <td className="p-3"><div className="flex flex-wrap gap-1">{Object.entries(page.status_codes).map(([code, count]) => <Chip key={code} tone={statusTone(Number(code))}>{code} × {count}</Chip>)}</div></td>
                  <td className="p-3 text-xs">{page.methods.join(", ")}</td>
                  <td className="p-3">
                    <div className="flex flex-wrap gap-1">
                      {page.synthetic_target && <Chip tone="yellow">synthetic target</Chip>}
                      {page.circumvention && <Chip tone="red">circumvention</Chip>}
                      {page.probe_patterns.map((pattern) => <Chip key={pattern} tone="yellow">{pattern}</Chip>)}
                      {!page.synthetic_target && !page.circumvention && !page.probe_patterns.length && <span className="text-xs text-slate-500">—</span>}
                    </div>
                  </td>
                  <td className="p-3 text-xs">{formatDate(page.first_seen_at)}</td>
                </tr>
              ))}
              {!pageActivity.length && <tr><td className="p-4 text-slate-500" colSpan={8}>No page activity recorded.</td></tr>}
            </tbody>
          </table>
        </div>
      </Card>

      <Card>
        <CardTitle>Chronological event timeline</CardTitle>
        <div className="mt-4 space-y-3">
          {row.events.map((event) => (
            <div key={event.id} className="grid gap-2 border-l-2 border-sky-700 pl-4 md:grid-cols-[170px_1fr_110px_80px]">
              <span className="text-xs text-slate-500">{formatDate(event.timestamp)}</span>
              <span>
                <strong>{event.event_type}</strong>
                <code className="ml-2 text-xs">{event.endpoint}</code>
                <div className="mt-1 flex flex-wrap gap-1">{eventChips(event)}</div>
              </span>
              <span className="text-xs"><Badge tone={statusTone(event.status_code)}>{event.http_method} {event.status_code}</Badge></span>
              <span className="text-xs font-bold">{event.risk_delta ? `+${event.risk_delta}` : "0"}</span>
            </div>
          ))}
          {!row.events.length && <p className="text-sm text-slate-500">No events recorded.</p>}
        </div>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <DetailSection title="Risk evidence"><pre className="max-h-80 overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-100">{JSON.stringify(row.risk_evidence, null, 2)}</pre></DetailSection>
        <DetailSection title="Classification evidence"><pre className="max-h-80 overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-100">{JSON.stringify(row.classification_evidence, null, 2)}</pre></DetailSection>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <DetailSection title={`Challenges (${row.challenges.length})`}><pre className="max-h-64 overflow-auto text-xs">{JSON.stringify(row.challenges, null, 2)}</pre></DetailSection>
        <DetailSection title={`Registrations (${row.registrations.length})`}><pre className="max-h-64 overflow-auto text-xs">{JSON.stringify(row.registrations, null, 2)}</pre></DetailSection>
        <DetailSection title={`Reports (${row.reports.length})`}><pre className="max-h-64 overflow-auto text-xs">{JSON.stringify(row.reports, null, 2)}</pre></DetailSection>
        <DetailSection title={`Desk attestations (${row.access_requests.length})`}><pre className="max-h-64 overflow-auto text-xs">{JSON.stringify(row.access_requests, null, 2)}</pre></DetailSection>
      </div>
    </div>
  );
}
