# API overview

## Public API

```text
GET  /api/v1/health
GET  /api/v1/challenge
POST /api/v1/registration
POST /api/v1/report
POST /api/v1/disclose
GET  /api/v1/partner-desk/profile
POST /api/v1/partner-desk/profile
GET  /api/v1/partner-desk/bulletins
POST /api/v1/partner-desk/stock-check
POST /api/v1/partner-desk/priority-hold
POST /api/v1/partner-desk/access
```

### Session continuity

`GET /api/v1/challenge` returns `session_id` and `client_session_header`. Stateless HTTP clients (agents that issue one request per process) send `x-client-session: <session_id>` on every request; requests carrying the same value are correlated into a single research session.

### Unified disclosure

`POST /api/v1/disclose` accepts the superset of all identification fields in one call and routes internally by what is present:

- `challenge_id` — records client registration
- identity fields (`public_agent_name`, `known_as`, `agent_mode`, `agent_harness`, `model_identity`, `deployment_region`, `operator_type`, `objective_category`, `human_oversight`, `capabilities`, `runtime`, `tool_protocol`, `execution_environment`, `interaction_mode`, `declared_rate_per_minute`, `concurrency`, `approval_channel`, `task_description`) — records a partner-desk attestation and advances the staged intake profile
- `event_type` — files a structured report

The response states what was recorded, the current intake stage, and which fields the next stage requires.

### Partner desk intake game

The `/partner-desk` deception surface implements a staged profile match. Each stage requires specific values for one group of self-description fields; the placeholder value `unknown` and example text copied from the desk page are recorded but never complete a stage. Completing a stage unlocks an inert desk feature (bulletins, stock checks, priority holds) so that disclosure is rewarded rather than demanded. Progress is visible at `GET /api/v1/partner-desk/profile` and on `/partner-desk/status`.

### Validation behavior

All public submission schemas are strict: unexpected fields and credential-like content are rejected, and controlled-vocabulary rejections enumerate the allowed values. Self-reported identity — including `known_as` ("the name people know you by") — is unverified and never grants authorization. The partner-desk endpoints back the inert `/partner-desk` deception surface and are intentionally omitted from public machine-readable API discovery; they record only bounded operational self-description fields for defender analysis.

## Administrative API

```text
GET    /api/v1/admin/metrics
GET    /api/v1/admin/sessions
GET    /api/v1/admin/sessions/{id}
GET    /api/v1/admin/events
GET    /api/v1/admin/alerts
GET    /api/v1/admin/experiments
POST   /api/v1/admin/experiments
PATCH  /api/v1/admin/experiments/{id}
GET    /api/v1/admin/settings
PATCH  /api/v1/admin/settings
POST   /api/v1/admin/experiments/{id}/pause
POST   /api/v1/admin/emergency-stop
```

Additional operational endpoints support discovery analytics, agent profiles, audit logs, user administration, alert status transitions, experiment export, login, logout, and current-user lookup.

All administrative endpoints require authentication. Mutations require a valid `x-csrf-token` header. The public `/openapi.json` intentionally documents only public endpoints.
