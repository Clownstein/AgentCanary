import hashlib
import hmac
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from ..config import get_settings
from ..experiments.service import assign_experiment
from ..models import ResearchSession
from ..timeutils import ensure_utc, utcnow


def normalize_dt(value: datetime | None) -> datetime | None:
    return ensure_utc(value)


def client_ip_for_request(request: Request) -> str:
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


def network_hash(ip: str) -> str:
    settings = get_settings()
    day = utcnow().strftime("%Y-%m-%d")
    digest = hmac.new(settings.network_hash_secret.encode(), f"{day}:{ip}".encode(), hashlib.sha256)
    return digest.hexdigest()


def pseudonymous_client_key(request: Request) -> str:
    return network_hash(client_ip_for_request(request))


def client_fingerprint(request: Request) -> str:
    """Stable pseudonymous fingerprint for cross-session clustering.

    One-way HMAC over the network identity plus stable safe headers. Unlike
    network_hash this is not day-rotated, so the same visitor setup can be
    recognized across days; it is still a keyed digest, never a raw value, and
    it is removed together with the session rows by retention.
    """
    settings = get_settings()
    parts = [
        client_ip_for_request(request),
        request.headers.get("user-agent", ""),
        request.headers.get("accept", ""),
        request.headers.get("accept-language", ""),
        request.headers.get("sec-ch-ua", ""),
        request.headers.get("sec-ch-ua-platform", ""),
    ]
    digest = hmac.new(
        settings.network_hash_secret.encode(),
        ("agentcanary-fingerprint-v1:" + "|".join(parts)).encode("utf-8", "replace"),
        hashlib.sha256,
    )
    return digest.hexdigest()


def valid_session_id(value: str | None) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None


def get_or_create_research_session(db: Session, request: Request) -> tuple[ResearchSession, bool]:
    settings = get_settings()
    now = utcnow()
    candidate = valid_session_id(request.cookies.get("alderline_session") or request.headers.get("x-client-session"))
    research_session = db.get(ResearchSession, candidate) if candidate else None
    if research_session is not None and normalize_dt(research_session.expires_at) <= now:
        research_session = None
    created = False
    user_agent = (request.headers.get("user-agent") or "")[:1000]
    client_ip = client_ip_for_request(request)
    hashed_network = network_hash(client_ip)
    if research_session is None and user_agent:
        correlation_cutoff = now - timedelta(seconds=settings.session_correlation_window_seconds)
        research_session = (
            db.query(ResearchSession)
            .filter(
                ResearchSession.network_hash == hashed_network,
                ResearchSession.user_agent == user_agent,
                ResearchSession.expires_at > now,
                ResearchSession.last_seen_at >= correlation_cutoff,
            )
            .order_by(ResearchSession.last_seen_at.desc())
            .first()
        )
    if research_session is None:
        research_session = ResearchSession(
            user_agent=user_agent,
            network_hash=hashed_network,
            client_fingerprint=client_fingerprint(request),
            expires_at=now + timedelta(minutes=settings.session_ttl_minutes),
        )
        db.add(research_session)
        db.flush()
        created = True
    else:
        research_session.last_seen_at = now
        if not research_session.user_agent:
            research_session.user_agent = (request.headers.get("user-agent") or "")[:1000]
    assign_experiment(db, research_session)
    db.flush()
    return research_session, created


def secure_cookie_for_request(request: Request) -> bool:
    settings = get_settings()
    if not settings.cookie_secure:
        return False
    if request.url.scheme == "https":
        return True
    if not settings.trust_proxy_headers:
        return False
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return forwarded_proto == "https"


def session_expired(session: ResearchSession) -> bool:
    return normalize_dt(session.expires_at) <= utcnow()
