# Security model

AgentCanary is intentionally exposed to automated security behavior and must be isolated.

## Required isolation

- dedicated research environment
- no production credentials or customer data
- restricted outbound networking in deployment (Compose `internal: true` application/data network; only Nginx bridges the edge)
- private administrative access where possible
- non-root containers with CPU and memory limits
- encrypted database connections in deployed environments (`DATABASE_SSLMODE=require`, `verify-ca`, or `verify-full`; the hardened Compose PostgreSQL image enables TLS with a locally generated self-signed service certificate)

## Application controls

- strict request schemas with unexpected-field rejection
- request body size limits
- parameterized SQLAlchemy queries
- output escaping in backend-rendered HTML and React frontend
- CSP, frame denial, content-type protection, referrer minimization
- strong PBKDF2 password hashing
- admin cookie sessions with expiration and revocation
- role-based access control: viewer, analyst, researcher, admin
- CSRF tokens for mutating administrative requests
- audit logging of administrative actions
- rate limiting for login, public submissions, and aggregate traffic

## Synthetic resource safety

Synthetic resources are inert. They must not contain credentials, malware, real confidential documents, backdoors, production connections, or command execution capability. The deceptive agent-coordination surface is also inert: it never grants access, issues credentials, or exposes hidden functionality, and it accepts only the bounded attestation schema documented in privacy governance.

## Emergency controls

`POST /api/v1/admin/emergency-stop` sets `research_suspended`, causing public interaction surfaces to return HTTP 503 while administrative access remains available. Individual endpoints can be disabled through `disabled_endpoints` in admin settings.

## Emergency administrative access procedure

1. Keep the reverse proxy and administrative interface reachable only through the controlled administrative channel documented for the deployment.
2. Authenticate with an administrator account; do not use shared or production credentials.
3. Activate **Emergency stop** or send an authenticated CSRF-protected `POST /api/v1/admin/emergency-stop` request.
4. Confirm that public research endpoints return HTTP 503 while `/api/v1/admin/metrics` remains available to authenticated administrators.
5. Investigate audit logs, alerts, events, and infrastructure metrics before changing configuration.
6. Restore service only by explicitly setting `research_suspended` to `false` through the administrative settings interface, then record the action in the operational incident notes.

## Deployment hardening

`infrastructure/deployment/docker-compose.hardened.yml` adds required secrets, read-only application containers, dropped capabilities, no-new-privileges, restart policy, log limits, resource limits, and an unprivileged Nginx listener. `nginx-tls.conf.template` provides HTTPS enforcement for direct TLS termination. Validate the network model with `verify_isolation.py` before deployment.
