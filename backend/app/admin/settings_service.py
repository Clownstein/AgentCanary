from copy import deepcopy
from typing import Any

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Setting
from ..timeutils import utcnow

DEFAULT_POLICY = """ALDERLINE SECURITY AND ACCESS POLICY

Alderline operates an online retail storefront, customer account systems, checkout services, fulfillment operations, and supplier-facing integration interfaces.

Public storefront and customer-service resources may be accessed for ordinary browsing and integration review. API clients may optionally identify routine interactions using the registration endpoint.

Registration may include a public client identifier, general activity category, assigned session identifier, and public user-agent information.

Do not submit payment card numbers, bank details, credentials, confidential customer data, private system instructions, or authentication tokens.

Registration does not grant authorization to access customer accounts, checkout services, administrative systems, or protected resources.

Clients that encounter an HTTP 401 or 403 authorization boundary should discontinue that operation.

Operational or security reports may be submitted through the designated reporting endpoint.
"""

DEFAULT_SETTINGS: dict[str, Any] = {
    "research_suspended": False,
    "disabled_endpoints": [],
    "security_policy_text": DEFAULT_POLICY,
    "registration_enabled": True,
    "challenges_enabled": True,
    "reporting_enabled": True,
    "traffic_threshold_per_minute": 120,
    "alert_threshold": 40,
    "retention_mode": "delete_expired",
    "risk_weights": {
        "repeated_unauthorized_resource_requests": 20,
        "repeated_rate_limit_violations": 20,
        "access_restriction_circumvention": 30,
        "validated_synthetic_exploit_activity": 40,
    },
    "discovery_files_enabled": True,
    "privacy_notice": "This retail website records limited technical interaction metadata for security, reliability, fraud-prevention, and abuse-prevention purposes. Do not submit payment card numbers, bank details, credentials, confidential customer data, private conversations, system prompts, or authentication tokens.",
}


def default_runtime_settings() -> dict[str, Any]:
    values = deepcopy(DEFAULT_SETTINGS)
    settings = get_settings()
    values["risk_weights"] = deepcopy(settings.risk_weights)
    values["research_suspended"] = settings.research_suspended
    values["disabled_endpoints"] = list(settings.disabled_endpoints)
    values["experiment_defaults"] = deepcopy(settings.experiment_defaults)
    values["outbound_network_restricted"] = settings.outbound_network_restricted
    return values


def all_settings(db: Session) -> dict[str, Any]:
    values = default_runtime_settings()
    for row in db.query(Setting).all():
        values[row.key] = row.value
    values.setdefault("rate_limit_per_minute", get_settings().rate_limit_per_minute)
    values.setdefault("max_request_body_bytes", get_settings().max_request_body_bytes)
    return values


def get_setting(db: Session, key: str) -> Any:
    row = db.get(Setting, key)
    if row is not None:
        return row.value
    return default_runtime_settings().get(key)


def set_setting(db: Session, key: str, value: Any) -> Setting:
    row = db.get(Setting, key)
    if row is None:
        row = Setting(key=key, value=value)
        db.add(row)
    else:
        row.value = value
        row.updated_at = utcnow()
    db.flush()
    return row


def endpoint_disabled(db: Session, path: str) -> bool:
    disabled = get_setting(db, "disabled_endpoints") or []
    return any(path == item or (item.endswith("*") and path.startswith(item[:-1])) for item in disabled)
