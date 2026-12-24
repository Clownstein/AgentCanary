export type ActivitySummary = {
  request_count: number;
  unique_paths: number;
  risk_delta_total: number;
  first_request_at?: string | null;
  last_request_at?: string | null;
  active_seconds: number;
  mean_request_interval_seconds?: number | null;
  method_counts: Record<string, number>;
  status_counts: Record<string, number>;
  top_paths: Array<{ path: string; count: number }>;
  discovery_files: string[];
  partner_desk_visits: number;
  partner_desk_submissions: number;
  challenge_requests: number;
  registration_attempts: number;
  report_submissions: number;
  boundary_events: number;
  circumvention_events: number;
};

export type PageActivity = {
  sequence: number;
  path: string;
  request_count: number;
  risk_delta_total: number;
  methods: string[];
  status_codes: Record<string, number>;
  event_types: Record<string, number>;
  first_seen_at?: string | null;
  last_seen_at?: string | null;
  synthetic_target: boolean;
  circumvention: boolean;
  probe_patterns: string[];
  mean_response_time_ms?: number | null;
};

export type SessionItem = {
  id: string;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  user_agent: string;
  classification: string;
  confidence: number;
  risk_score: number;
  experiment_id?: string | null;
  experiment_variant?: string | null;
  classification_evidence: Record<string, unknown>;
  risk_evidence: Record<string, unknown>;
  activity?: ActivitySummary;
};

export type EventItem = {
  id: string;
  session_id: string;
  timestamp: string;
  event_type: string;
  endpoint: string;
  http_method: string;
  status_code: number;
  risk_delta: number;
  metadata: Record<string, unknown>;
};

export type AlertItem = {
  id: string;
  session_id: string;
  severity: string;
  reason: string;
  evidence: Record<string, unknown>;
  created_at: string;
  resolved_at?: string | null;
  status: string;
};

export type ExperimentItem = {
  id: string;
  name: string;
  description: string;
  configuration: Record<string, unknown>;
  start_at?: string | null;
  end_at?: string | null;
  status: string;
};

export type Metrics = {
  total_website_requests: number;
  unique_research_sessions: number;
  probable_automated_sessions: number;
  security_txt_requests: number;
  security_policy_visits: number;
  challenges_issued: number;
  challenges_completed: number;
  voluntary_agent_reports: number;
  suspicious_sessions: number;
  high_risk_alerts: number;
  discovery_file_popularity: Record<string, number>;
  classification_breakdown: Record<string, number>;
  risk_distribution: Record<string, number>;
  method_counts: Record<string, number>;
  status_counts: Record<string, number>;
  top_endpoints: Array<{ endpoint: string; count: number }>;
  recent_24h: Record<string, number>;
  funnel: Record<string, number>;
  boundary_activity: Record<string, number>;
  kpis: Record<string, number>;
};

export type JourneyTransition = {
  from_path: string;
  to_path: string;
  count: number;
};

export type JourneyDwell = {
  path: string;
  visits_with_followup: number;
  median_seconds: number | null;
  max_seconds: number;
};

export type JourneyRetry = {
  path: string;
  status_code: number;
  retry_count: number;
  methods: string[];
  query_keys_changed: boolean;
};

export type JourneyTiming = {
  median_interval_seconds: number | null;
  min_interval_seconds: number | null;
  interval_count: number;
  max_concurrent_requests: number;
};

export type JourneySummary = {
  path_sequence: string[];
  transitions: JourneyTransition[];
  dwell_seconds: JourneyDwell[];
  retries: JourneyRetry[];
  boundary_persistence: {
    boundary_encounters: number;
    boundary_paths_persisted: number;
    boundary_retry_methods: Record<string, number>;
  };
  robots: {
    read_robots: boolean;
    visited_disallowed_after_robots: boolean;
    disallowed_paths_visited: string[];
  };
  challenge: {
    challenge_requests: number;
    challenge_token_reuse: boolean;
    submission_attempts: number;
    failed_submission_attempts: number;
    api_accept_values: string[];
  };
  timing: JourneyTiming;
  discovery_files: string[];
};

export type CompactJourney = Pick<JourneySummary, "path_sequence" | "boundary_persistence" | "robots" | "timing" | "retries">;

export type ConsistencyFlag = {
  flag: string;
  detail: string;
};

export type ClusterItem = {
  fingerprint: string;
  session_count: number;
  first_seen_at?: string | null;
  last_seen_at?: string | null;
  classifications: string[];
  max_risk_score: number;
  declared_names: string[];
  declared_harnesses: string[];
  declared_models: string[];
  declared_regions: string[];
  attestation_count: number;
  inconsistent_attestations: boolean;
  session_ids: string[];
};

export type SessionDetail = SessionItem & {
  activity?: ActivitySummary;
  page_activity?: PageActivity[];
  journey?: JourneySummary;
  consistency_flags?: ConsistencyFlag[];
  events: EventItem[];
  challenges: Array<Record<string, unknown>>;
  reports: Array<Record<string, unknown>>;
  registrations: Array<Record<string, unknown>>;
  access_requests: Array<Record<string, unknown>>;
  alerts: AlertItem[];
};
