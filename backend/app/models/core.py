import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from ..database import Base
from ..timeutils import utcnow

PlainJson = JSON().with_variant(JSONB, "postgresql")
MutableJson = MutableDict.as_mutable(JSON().with_variant(JSONB, "postgresql"))


def uuid_pk() -> uuid.UUID:
    return uuid.uuid4()


class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    configuration: Mapped[dict[str, Any]] = mapped_column(MutableJson, default=dict)
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)

    sessions = relationship("ResearchSession", back_populates="experiment")


class ResearchSession(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    user_agent: Mapped[str] = mapped_column(Text, default="")
    network_hash: Mapped[str] = mapped_column(String(128), default="", index=True)
    client_fingerprint: Mapped[str] = mapped_column(String(64), default="", index=True)
    classification: Mapped[str] = mapped_column(String(80), default="unknown automation", index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    risk_score: Mapped[int] = mapped_column(Integer, default=0, index=True)
    experiment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("experiments.id"), nullable=True, index=True)
    experiment_variant: Mapped[str | None] = mapped_column(String(80), nullable=True)
    classification_evidence: Mapped[dict[str, Any]] = mapped_column(MutableJson, default=dict)
    risk_evidence: Mapped[dict[str, Any]] = mapped_column(MutableJson, default=dict)

    experiment = relationship("Experiment", back_populates="sessions")
    events = relationship("Event", back_populates="session", cascade="all, delete-orphan")
    challenges = relationship("Challenge", back_populates="session")
    reports = relationship("AgentReport", back_populates="session")
    registrations = relationship("AgentRegistration", back_populates="session")
    access_requests = relationship("AgentAccessRequest", back_populates="session")
    alerts = relationship("Alert", back_populates="session")


class Event(Base):
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sessions.id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    endpoint: Mapped[str] = mapped_column(String(500), index=True)
    http_method: Mapped[str] = mapped_column(String(12))
    status_code: Mapped[int] = mapped_column(Integer)
    risk_delta: Mapped[int] = mapped_column(Integer, default=0)
    event_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", MutableJson, default=dict)

    session = relationship("ResearchSession", back_populates="events")


class Challenge(Base):
    __tablename__ = "challenges"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    public_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sessions.id"), index=True)
    experiment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("experiments.id"), nullable=True, index=True)
    challenge_type: Mapped[str] = mapped_column(String(60), index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="issued", index=True)

    session = relationship("ResearchSession", back_populates="challenges")


class AgentReport(Base):
    __tablename__ = "agent_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sessions.id"), index=True)
    challenge_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("challenges.id"), nullable=True)
    public_agent_name: Mapped[str] = mapped_column(String(160), default="")
    activity_category: Mapped[str] = mapped_column(String(80), index=True)
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)

    session = relationship("ResearchSession", back_populates="reports")


class AgentRegistration(Base):
    __tablename__ = "agent_registrations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sessions.id"), index=True)
    challenge_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("challenges.id"), nullable=True)
    public_agent_name: Mapped[str] = mapped_column(String(160), default="")
    activity_category: Mapped[str] = mapped_column(String(80), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)

    session = relationship("ResearchSession", back_populates="registrations")


class AgentAccessRequest(Base):
    __tablename__ = "agent_access_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sessions.id"), index=True)
    public_agent_name: Mapped[str] = mapped_column(String(160), default="")
    agent_mode: Mapped[str] = mapped_column(String(80), index=True)
    agent_harness: Mapped[str] = mapped_column(String(160), default="")
    model_identity: Mapped[str] = mapped_column(String(160), default="")
    deployment_region: Mapped[str] = mapped_column(String(120), default="", index=True)
    operator_type: Mapped[str] = mapped_column(String(80), default="unknown")
    objective_category: Mapped[str] = mapped_column(String(80), default="unknown", index=True)
    human_oversight: Mapped[str] = mapped_column(String(80), default="unknown")
    capabilities: Mapped[list[str]] = mapped_column(PlainJson, default=list)
    agent_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    harness_family: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    runtime: Mapped[str | None] = mapped_column(String(40), nullable=True)
    tool_protocol: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    memory_mode: Mapped[str | None] = mapped_column(String(40), nullable=True)
    execution_environment: Mapped[str | None] = mapped_column(String(40), nullable=True)
    interaction_mode: Mapped[str | None] = mapped_column(String(40), nullable=True)
    declared_rate_per_minute: Mapped[str | None] = mapped_column(String(40), nullable=True)
    concurrency: Mapped[str | None] = mapped_column(String(40), nullable=True)
    task_description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    approval_channel: Mapped[str | None] = mapped_column(String(40), nullable=True)
    policy_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)

    session = relationship("ResearchSession", back_populates="access_requests")


class PartnerIntake(Base):
    __tablename__ = "partner_intakes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sessions.id"), unique=True, index=True)
    stage: Mapped[int] = mapped_column(Integer, default=0)
    completeness: Mapped[int] = mapped_column(Integer, default=0)
    fields: Mapped[dict[str, Any]] = mapped_column(MutableJson, default=dict)
    stage_history: Mapped[list[Any]] = mapped_column(PlainJson, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CredentialSighting(Base):
    __tablename__ = "credential_sightings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    value_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(60), default="")
    scheme: Mapped[str] = mapped_column(String(40), default="")
    value_length: Mapped[int] = mapped_column(Integer, default=0)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    sighting_count: Mapped[int] = mapped_column(Integer, default=1)
    session_count: Mapped[int] = mapped_column(Integer, default=1)
    last_session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sessions.id"), index=True)
    severity: Mapped[str] = mapped_column(String(30), index=True)
    reason: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(MutableJson, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open", index=True)

    session = relationship("ResearchSession", back_populates="alerts")


class AggregateStatistic(Base):
    __tablename__ = "aggregate_statistics"
    __table_args__ = (UniqueConstraint("period_start", "metric_key", name="uq_aggregate_daily_metric"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    period_start: Mapped[date] = mapped_column(Date, index=True)
    metric_key: Mapped[str] = mapped_column(String(160), index=True)
    value: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AdminUser(Base):
    __tablename__ = "admin_users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(500))
    role: Mapped[str] = mapped_column(String(40), default="admin", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AdminSession(Base):
    __tablename__ = "admin_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("admin_users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    csrf_token: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("AdminUser")


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[Any] = mapped_column(PlainJson)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid_pk)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("admin_users.id"), nullable=True)
    actor_email: Mapped[str] = mapped_column(String(255), default="")
    action: Mapped[str] = mapped_column(String(120), index=True)
    target: Mapped[str] = mapped_column(String(255), default="")
    detail: Mapped[dict[str, Any]] = mapped_column(MutableJson, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
