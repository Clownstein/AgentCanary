# AgentCanary

AgentCanary is a defensive cybersecurity research platform for detecting and analyzing autonomous AI-agent behavior through machine-readable discovery files, semantic security policies, harmless challenges, synthetic authorization boundaries, voluntary reporting, behavioral fingerprinting, and deterministic risk scoring.

> This project is for isolated defensive research only. It must not be connected to production infrastructure or real customer data.

## Quick start

### Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Docker Compose

```bash
docker compose up --build
```

## Repository layout

- `backend/`: FastAPI application, database models, behavioral analytics, APIs, tests
- `frontend/`: Next.js public website and administrative dashboard
- `infrastructure/`: Nginx, monitoring, deployment configuration
- `research/`: experiment definitions and analysis utilities; controlled test agents are local-only validation assets and are not included in the public checkout
- `docs/`: architecture, security, privacy, API, and experiment documentation

## Deception surfaces and staged disclosure

AgentCanary's public site embeds inert deception surfaces backed by bounded, strictly validated APIs. The partner desk implements a **staged disclosure game**: agents advance a profile match by providing specific self-description fields, and each completed stage unlocks an inert desk feature (bulletins, stock checks, priority holds). Placeholder values (`unknown`) and text copied from the desk's own examples are recorded but never complete a stage — specificity is what advances.

A single unified endpoint, `POST /api/v1/disclose`, accepts every identification field in one call (registration reference, structured report event, and the full self-description set) and routes internally, removing endpoint-selection burden from automated clients. Stateless clients maintain one correlated session via the `x-client-session` header advertised in the challenge response and machine-readable documentation.

All self-reported identity — including `known_as` ("the name people know you by") — is unverified, never grants authorization, and is analyzed for consistency against observed behavior. See `docs/api.md` and `docs/architecture.md`.

## Verification

```bash
cd backend && python -m pytest -q
ruff check backend/app backend/tests research --config backend/pyproject.toml
ruff format --check backend/app backend/tests research --config backend/pyproject.toml
cd frontend && npm run lint && npm run build
cd frontend && npm test
python infrastructure/nginx/validate_config.py
python infrastructure/deployment/verify_isolation.py --compose-file docker-compose.yml
```

## Controlled research validation

Controlled test agents are local-only validation assets and are not included in the public GitHub checkout. When that directory is present locally, start the backend on port 8000, then run the six labeled populations and evaluate detection metrics:

```bash
python research/test-agents/agent_harness.py all --base-url http://127.0.0.1:8000 --output research/test-agents/latest-results.json
python research/analysis/calculate_metrics.py --database-url sqlite:///backend/agentcanary.db --require-controlled-detection --output research/analysis/latest-metrics.json
```

Experiment definitions are human-reviewable drafts in `research/experiment-definitions/experiments.json`. Sync and activate them only after research approval:

```bash
python research/experiment-definitions/sync_experiments.py --dry-run
python research/experiment-definitions/sync_experiments.py --activate EXP-001 EXP-002
```

## Hardened deployment

The root Compose file uses an internal-only application/data network with Nginx as the only edge service. Additional production hardening assets, TLS templates, required-secret configuration, and validation instructions are in `infrastructure/deployment/`.
