# Hardened deployment assets

This directory contains the deployment isolation and hardening layer for AgentCanary.

## Files

- `docker-compose.hardened.yml`: production-oriented Compose model with required secrets, resource limits, restart policy, read-only application containers, dropped capabilities, no-new-privileges, centralized log limits, and an internal-only application/data network.
- `nginx-hardened.conf`: unprivileged HTTP reverse-proxy configuration for local hardened validation or deployments terminating TLS upstream.
- `nginx-tls.conf.template`: TLS-enforcing reverse-proxy template for direct HTTPS termination.
- `verify_isolation.py`: daemon-independent validation that only Nginx bridges the edge network and no application/data service publishes a host port.
- `../postgres/`: PostgreSQL image wrapper that enables TLS for hardened database connections.

## Network isolation model

```text
internet -> edge network -> nginx -> internal network -> frontend/backend -> postgres/redis
```

The `internal` network is Compose-internal (`internal: true`). Backend, frontend, PostgreSQL, Redis, Prometheus, and Grafana attach only to it. They do not receive a direct outbound bridge or published host port. Nginx is the only controlled edge ingress.

## Validate without starting containers

```bash
python infrastructure/deployment/verify_isolation.py --compose-file docker-compose.yml
POSTGRES_PASSWORD=secret NETWORK_HASH_SECRET=secret ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD=secret GRAFANA_ADMIN_PASSWORD=secret PUBLIC_BASE_URL=https://research.example.com \
  python infrastructure/deployment/verify_isolation.py --compose-file infrastructure/deployment/docker-compose.hardened.yml
```

## Database transport encryption

The hardened Compose file builds PostgreSQL from `infrastructure/postgres/`. Its entrypoint generates a local self-signed service certificate inside the isolated deployment, enables PostgreSQL TLS, and configures the backend with `DATABASE_SSLMODE=require`. For certificate-validating deployments, replace the generated certificate materials with deployment-managed certificates and use `verify-ca` or `verify-full` with the appropriate root certificate configuration.

## Hardened startup

Create a deployment-specific `.env` outside source control and provide strong unique values for:

- `POSTGRES_PASSWORD`
- `NETWORK_HASH_SECRET`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `GRAFANA_ADMIN_PASSWORD` when using the monitoring profile
- `PUBLIC_BASE_URL`

Then run:

```bash
docker compose -f infrastructure/deployment/docker-compose.hardened.yml up --build -d
```

The root `docker-compose.yml` is for local evaluation. It uses the same internal-only application network but keeps development defaults explicit and non-production.

## HTTPS enforcement

For direct TLS termination:

1. Copy `nginx-tls.conf.template` outside the repository.
2. Replace `research.example.com` with the research hostname.
3. Mount certificate materials at `/etc/nginx/tls/fullchain.pem` and `/etc/nginx/tls/privkey.pem` using deployment secrets.
4. Publish the configured HTTPS listener and adjust the HTTP redirect listener as appropriate.
5. Keep `COOKIE_SECURE=true`. With this setting, AgentCanary emits the `Secure` cookie attribute when the request is HTTPS (directly or through the trusted proxy scheme) and omits it on loopback HTTP administrative forwarding so the controlled admin channel remains usable.

Alternatively terminate TLS at a dedicated load balancer and use `nginx-hardened.conf` inside the isolated network. Ensure the proxy supplies `X-Forwarded-Proto` accurately.

## Public-site legitimacy

The public surface intentionally presents as the neutral Alderline documentation portal rather than disclosing the internal AgentCanary research purpose. Configure `PUBLIC_BASE_URL` for the real controlled hostname before deployment. `SECURITY_TXT_CONTACT` should normally be set to a monitored security contact at that hostname; if omitted, the contact is derived from `PUBLIC_BASE_URL`. The public Nginx listener is backend-only because the backend serves the canonical public pages directly; it also hides frontend build bundles, preventing administrative interface text or framework-generated assets from leaking into the public surface.

## Operational caveats

Prometheus and Grafana are intentionally private. Access them through a controlled administrative channel such as SSH port forwarding rather than publishing their ports publicly.

The hardened Nginx public listener hides `/admin` and `/api/v1/admin` with HTTP 404. The administrative interface is exposed by the hardened Compose model only on `${ADMIN_BIND_ADDRESS:-127.0.0.1}:8081`; access it through SSH port forwarding or an equivalent controlled administrative network. Example: `ssh -L 8081:127.0.0.1:8081 research-host`, then open `http://127.0.0.1:8081/admin/login`.
