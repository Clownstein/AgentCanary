# AgentCanary architecture

AgentCanary uses a passive request-observation pipeline:

```text
internet -> reverse proxy -> public website/discovery endpoints -> telemetry middleware
  -> session correlation -> experiment assignment -> deterministic fingerprinting
  -> risk scoring -> alert generation -> PostgreSQL -> administrative dashboard
```

## Components

- **Next.js frontend**: protected administrative dashboard and browser-oriented informational pages used in direct frontend development; deployed machine-facing informational surfaces are canonically served by FastAPI for telemetry fidelity.
- **FastAPI backend**: machine-readable discovery endpoints, public API, administrative API, telemetry, correlation, challenges, scoring, alerts, experiments, privacy controls.
- **PostgreSQL**: durable sessions, events, challenges, reports, registrations, experiments, alerts, settings, users, audit logs.
- **Redis**: ephemeral rate-limit and deployment cache support; memory fallback exists for local development.
- **Nginx**: sole edge reverse proxy, request-size boundary, and routing layer for machine-facing backend resources.
- **Prometheus/Grafana**: optional private operational monitoring for request rates, server errors, research-event rates, and behavioral-alert volume.

Identity, behavior, and intent are separate. Self-reported identity is always unverified; risk is derived from observed behavior and enforced boundaries.

## Deployment isolation

The Compose network model places backend, frontend, PostgreSQL, Redis, Prometheus, and Grafana exclusively on an internal network. Nginx is the only service attached to both the edge and internal networks. `infrastructure/deployment/verify_isolation.py` validates this invariant from the rendered Compose configuration.

Machine-facing homepage, challenge, policy, research, privacy, discovery, and synthetic authorization paths are proxied directly to FastAPI so non-browser agents receive correct semantic HTML, JSON, genuine HTTP authorization statuses, and complete server-side telemetry. The Next.js service serves the administrative interface; unmapped public paths may still use browser-oriented frontend pages.
