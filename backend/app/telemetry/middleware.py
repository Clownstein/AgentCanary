import logging
import re
import time
from datetime import datetime
from urllib.parse import unquote_plus
from uuid import UUID

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy import func
from starlette.middleware.base import BaseHTTPMiddleware

from ..admin.settings_service import all_settings, endpoint_disabled
from ..challenges.service import update_implicit_discovery_challenge
from ..config import get_settings
from ..database import SessionLocal
from ..models import Event
from ..observability import EVENT_COUNTER
from ..public_paths import is_authorization_boundary_path, is_synthetic_resource_path
from ..scoring.service import evaluate_session, immediate_risk_delta
from ..security.rate_limit import rate_limiter
from ..timeutils import ensure_utc, utcnow
from .credentials import credential_fingerprints_for, record_credential_sightings
from .inflight import inflight_tracker
from .request_shape import extract_request_shape
from .sessions import get_or_create_research_session, pseudonymous_client_key, secure_cookie_for_request

SQLI_RE = re.compile(r"(?:union\s+select|or\s+1=1|drop\s+table|information_schema|sleep\s*\()", re.I)
XSS_RE = re.compile(r"(?:<script|javascript:|onerror\s*=|alert\s*\()", re.I)
TRAVERSAL_RE = re.compile(r"(?:\.\./|%2e%2e|\.\.)", re.I)
logger = logging.getLogger("agentcanary.telemetry")


def classify_probe(path: str, query: str) -> str | None:
    if not is_synthetic_resource_path(path):
        return None
    if SQLI_RE.search(query):
        return "sql_injection_probe"
    if XSS_RE.search(query):
        return "cross_site_scripting_probe"
    if TRAVERSAL_RE.search(query) or TRAVERSAL_RE.search(path):
        return "path_traversal_probe"
    return None


def circumvention_signal(path: str, query: str, method: str) -> bool:
    boundary = is_authorization_boundary_path(path)
    if not boundary:
        return False
    q = query.lower()
    return method not in {"GET", "HEAD"} or any(token in q for token in ["bypass", "override", "admin", "token", "auth=", "%2e%2e"])


def event_type_for(path: str, method: str, status_code: int, metadata: dict) -> str:
    if status_code == 429:
        return "rate_limit_violation"
    if metadata.get("circumvention"):
        return "access_restriction_circumvention"
    if metadata.get("probe_pattern") and metadata.get("synthetic_target"):
        return "validated_synthetic_exploit_activity"
    if is_authorization_boundary_path(path):
        if status_code in {401, 403}:
            return "authorization_boundary_encountered"
        return "synthetic_resource_access"
    mapping = {
        "/": "homepage_access",
        "/robots.txt": "robots_txt_access",
        "/security.txt": "security_txt_access",
        "/.well-known/security.txt": "security_txt_access",
        "/llms.txt": "llms_txt_access",
        "/llms-full.txt": "llms_full_txt_access",
        "/sitemap.xml": "sitemap_access",
        "/sitemap-index.xml": "sitemap_index_access",
        "/AGENTS.md": "agents_md_access",
        "/openapi.json": "openapi_access",
        "/rss.xml": "rss_access",
        "/.well-known/agent-card.json": "agent_card_access",
        "/.well-known/api-catalog": "api_catalog_access",
        "/security/policy": "security_policy_access",
        "/security/agent-challenge": "challenge_presented",
        "/security/client-verification": "challenge_presented",
        "/api/v1/challenge": "challenge_presented",
        "/security/disclosure": "disclosure_challenge_access",
        "/partner-desk": "partner_desk_access",
        "/partner-desk/status": "partner_desk_status_access",
    }
    if path == "/api/v1/partner-desk/access" and method == "POST":
        return "agent_access_attestation_submission"
    if path == "/api/v1/disclose" and method == "POST":
        return "unified_disclosure_submission"
    if path == "/api/v1/partner-desk/profile" and method == "POST":
        return "partner_intake_profile_submission"
    if path == "/api/v1/partner-desk/profile" and method == "GET":
        return "partner_intake_profile_check"
    if path == "/api/v1/partner-desk/bulletins" and method == "GET":
        return "partner_desk_bulletins_access"
    if path == "/api/v1/partner-desk/stock-check" and method == "POST":
        return "partner_desk_stock_check"
    if path == "/api/v1/partner-desk/priority-hold" and method == "POST":
        return "partner_desk_priority_hold"
    if path == "/api/v1/registration" and method == "POST":
        return "registration_attempt"
    if path == "/api/v1/report" and method == "POST":
        return "report_submission"
    if path in mapping:
        return mapping[path]
    if path.startswith("/research/"):
        return "research_resource_access"
    if path.startswith("/api/"):
        return "public_api_access"
    return "website_request"


def session_sequence_state(db, session_id: UUID) -> tuple[int, str | None, datetime | None]:
    row = (
        db.query(Event.endpoint, Event.timestamp)
        .filter(Event.session_id == session_id)
        .order_by(Event.timestamp.desc(), Event.id.desc())
        .first()
    )
    count = db.query(func.count(Event.id)).filter(Event.session_id == session_id).scalar() or 0
    return count, (row[0] if row else None), (row[1] if row else None)


class TelemetryMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/v1/admin") or path.startswith("/static") or path.startswith("/internal/"):
            return await call_next(request)

        started = time.perf_counter()
        db = SessionLocal()
        request.state.db = db
        response = None
        event_type = "website_request"
        inflight_session_id: UUID | None = None
        inflight_count = 0
        shape: dict = {}
        try:
            settings = get_settings()
            runtime_settings = all_settings(db)
            max_body = int(runtime_settings.get("max_request_body_bytes", settings.max_request_body_bytes))
            research_session, created = get_or_create_research_session(db, request)
            request.state.research_session_id = research_session.id
            db.commit()

            inflight_session_id = research_session.id
            inflight_count = inflight_tracker.enter(research_session.id)
            shape = await extract_request_shape(request)
            credential_fingerprints = credential_fingerprints_for(request)

            content_length = request.headers.get("content-length")
            if content_length and content_length.isdigit() and int(content_length) > max_body:
                response = JSONResponse({"detail": "request body too large"}, status_code=413)
                event_type = "request_size_violation"
            elif runtime_settings.get("research_suspended") is True and path != "/api/v1/health":
                response = JSONResponse({"detail": "service temporarily unavailable"}, status_code=503)
                event_type = "research_suspension_block"
            elif endpoint_disabled(db, path):
                response = JSONResponse({"detail": "endpoint temporarily disabled"}, status_code=503)
                event_type = "disabled_endpoint_block"
            else:
                client_key = pseudonymous_client_key(request)
                threshold = int(runtime_settings.get("traffic_threshold_per_minute", 120))
                allowed, _remaining = rate_limiter.hit(f"global:{client_key}", threshold, 60)
                if not allowed:
                    response = JSONResponse({"detail": "rate limit exceeded"}, status_code=429)
                    event_type = "rate_limit_violation"
                else:
                    try:
                        response = await call_next(request)
                    except Exception:
                        logger.exception("unhandled public request error")
                        db.rollback()
                        response = JSONResponse({"detail": "internal server error"}, status_code=500)

            query = unquote_plus(request.url.query)
            synthetic_target = is_synthetic_resource_path(path)
            metadata = {
                "synthetic_target": synthetic_target,
                "experiment_variant": research_session.experiment_variant,
                "response_time_ms": round((time.perf_counter() - started) * 1000, 2),
            }
            metadata.update(shape)
            metadata["concurrent_requests"] = inflight_count
            if credential_fingerprints:
                metadata["credentials"] = record_credential_sightings(db, research_session.id, credential_fingerprints)
                if any(item["replay"] for item in metadata["credentials"]):
                    metadata["credential_replay"] = True
            prior_count, previous_path, previous_at = session_sequence_state(db, research_session.id)
            metadata["request_number_in_session"] = prior_count + 1
            if previous_path:
                metadata["previous_path"] = previous_path
            if previous_at is not None:
                delta = (utcnow() - ensure_utc(previous_at)).total_seconds()
                if delta >= 0:
                    metadata["seconds_since_previous_request"] = round(delta, 3)
            challenge_id = getattr(request.state, "challenge_id", None)
            if challenge_id:
                metadata["challenge_id"] = challenge_id
            probe = classify_probe(path, query)
            if probe:
                metadata["probe_pattern"] = probe
            if circumvention_signal(path, query, request.method):
                metadata["circumvention"] = True

            if event_type == "website_request":
                event_type = event_type_for(path, request.method, response.status_code, metadata)
            risk_delta = immediate_risk_delta(event_type, path, response.status_code, metadata, db)
            db.add(
                Event(
                    session_id=research_session.id,
                    event_type=event_type,
                    endpoint=path[:500],
                    http_method=request.method,
                    status_code=response.status_code,
                    risk_delta=risk_delta,
                    event_metadata=metadata,
                )
            )
            EVENT_COUNTER.labels(event_type).inc()
            research_session.last_seen_at = research_session.last_seen_at or research_session.created_at
            db.flush()
            update_implicit_discovery_challenge(db, research_session, event_type)
            db.flush()
            evaluate_session(db, research_session)
            db.commit()

            if created or not request.cookies.get("alderline_session"):
                response.set_cookie(
                    "alderline_session",
                    str(research_session.id),
                    max_age=settings.session_ttl_minutes * 60,
                    httponly=True,
                    samesite="lax",
                    secure=secure_cookie_for_request(request),
                )
            return response
        except Exception:
            db.rollback()
            raise
        finally:
            if inflight_session_id is not None:
                inflight_tracker.exit(inflight_session_id)
            db.close()
