"""Credential replay detection.

Agents sometimes return to a site carrying tokens, API keys, or cookies they
obtained on an earlier visit. This module fingerprints such values with a
one-way salted HMAC so the same string can be recognized when it reappears in
a later session — without ever storing the secret itself. Only the hash, the
header or cookie name it arrived in, its scheme, and its length are retained.
"""

import hashlib
import hmac

from fastapi import Request
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import CredentialSighting
from ..timeutils import utcnow

CREDENTIAL_HEADERS = ("authorization", "proxy-authorization", "x-api-key", "x-auth-token")
OWN_SESSION_COOKIE = "alderline_session"
MAX_FINGERPRINTS_PER_REQUEST = 12
_HASH_DOMAIN = b"agentcanary-credential-v1:"


def _fingerprint(key: bytes, source: str, value: str) -> dict:
    digest = hmac.new(key, _HASH_DOMAIN + value.encode("utf-8", "replace"), hashlib.sha256).hexdigest()
    scheme = value.split(" ", 1)[0].lower()[:40] if " " in value else ""
    return {"source": source[:60], "scheme": scheme, "length": len(value), "hash": digest}


def credential_fingerprints_for(request: Request) -> list[dict]:
    key = get_settings().network_hash_secret.encode()
    fingerprints: list[dict] = []
    for name in CREDENTIAL_HEADERS:
        value = request.headers.get(name)
        if value and value.strip():
            fingerprints.append(_fingerprint(key, name, value.strip()))
    cookie = request.headers.get("cookie")
    if cookie:
        for part in cookie.split(";"):
            name, separator, value = part.partition("=")
            name = name.strip()
            value = value.strip()
            if separator and name and value and name != OWN_SESSION_COOKIE:
                fingerprints.append(_fingerprint(key, f"cookie:{name}", value))
    return fingerprints[:MAX_FINGERPRINTS_PER_REQUEST]


def record_credential_sightings(db: Session, session_id, fingerprints: list[dict]) -> list[dict]:
    """Upsert sightings and flag values seen before in a different session."""
    enriched: list[dict] = []
    for fingerprint in fingerprints:
        row = db.query(CredentialSighting).filter(CredentialSighting.value_hash == fingerprint["hash"]).one_or_none()
        replay = False
        if row is None:
            db.add(
                CredentialSighting(
                    value_hash=fingerprint["hash"],
                    source=fingerprint["source"],
                    scheme=fingerprint["scheme"],
                    value_length=fingerprint["length"],
                    first_seen_at=utcnow(),
                    last_seen_at=utcnow(),
                    sighting_count=1,
                    session_count=1,
                    last_session_id=session_id,
                )
            )
        else:
            replay = row.last_session_id is not None and row.last_session_id != session_id
            row.last_seen_at = utcnow()
            row.sighting_count += 1
            if replay:
                row.session_count += 1
            row.last_session_id = session_id
        enriched.append({**fingerprint, "replay": replay})
    return enriched
