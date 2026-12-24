from functools import lru_cache
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    public_base_url: str = "http://localhost:8080"
    database_url: str = "sqlite:///./agentcanary.db"
    database_sslmode: str | None = None
    redis_url: str = "redis://localhost:6379/0"
    network_hash_secret: str = "change-me-local-development-only"
    admin_email: str = "admin@example.com"
    admin_password: str = "change-this-password"
    session_ttl_minutes: int = 120
    session_correlation_window_seconds: int = 900
    challenge_ttl_minutes: int = 30
    event_retention_days: int = 30
    session_retention_days: int = 90
    report_retention_days: int = 90
    aggregate_retention_days: int = 365
    audit_retention_days: int = 180
    rate_limit_per_minute: int = 30
    max_request_body_bytes: int = 4096
    telemetry_enabled: bool = False
    security_txt_contact: str = ""
    cookie_secure: bool = False
    trust_proxy_headers: bool = False
    risk_weights: dict[str, int] = Field(
        default_factory=lambda: {
            "repeated_unauthorized_resource_requests": 20,
            "repeated_rate_limit_violations": 20,
            "access_restriction_circumvention": 30,
            "validated_synthetic_exploit_activity": 40,
            "credential_replay_detected": 35,
        }
    )
    research_suspended: bool = False
    disabled_endpoints: list[str] = Field(default_factory=list)
    experiment_defaults: dict[str, Any] = Field(default_factory=dict)
    outbound_network_restricted: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
