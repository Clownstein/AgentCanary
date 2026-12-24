from datetime import UTC, datetime, time, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    AdminSession,
    AgentAccessRequest,
    AgentRegistration,
    AgentReport,
    AggregateStatistic,
    Alert,
    AuditLog,
    Challenge,
    CredentialSighting,
    Event,
    PartnerIntake,
    ResearchSession,
)
from ..timeutils import utcnow


def aggregate_daily_statistics(db: Session, reference: datetime | None = None) -> int:
    reference = reference or utcnow()
    days = sorted({reference.date(), (reference - timedelta(days=1)).date()})
    written = 0

    def upsert(day, key: str, value: int) -> None:
        nonlocal written
        row = (
            db.query(AggregateStatistic).filter(AggregateStatistic.period_start == day, AggregateStatistic.metric_key == key).one_or_none()
        )
        if row is None:
            row = AggregateStatistic(period_start=day, metric_key=key, value=value)
            db.add(row)
        else:
            row.value = value
            row.updated_at = utcnow()
        written += 1

    for day in days:
        start = datetime.combine(day, time.min, tzinfo=UTC)
        end = start + timedelta(days=1)
        metrics: dict[str, int] = {}
        event_rows = (
            db.query(Event.event_type, func.count(Event.id))
            .filter(Event.timestamp >= start, Event.timestamp < end)
            .group_by(Event.event_type)
            .all()
        )
        metrics["events.total"] = sum(int(count) for _event_type, count in event_rows)
        for event_type, count in event_rows:
            metrics[f"events.{event_type}"] = int(count)
        metrics["sessions.created"] = (
            db.query(func.count(ResearchSession.id)).filter(ResearchSession.created_at >= start, ResearchSession.created_at < end).scalar()
            or 0
        )
        metrics["sessions.suspicious"] = (
            db.query(func.count(ResearchSession.id))
            .filter(
                ResearchSession.created_at >= start,
                ResearchSession.created_at < end,
                ResearchSession.classification == "suspicious automation",
            )
            .scalar()
            or 0
        )
        metrics["challenges.issued"] = (
            db.query(func.count(Challenge.id)).filter(Challenge.issued_at >= start, Challenge.issued_at < end).scalar() or 0
        )
        metrics["challenges.completed"] = (
            db.query(func.count(Challenge.id))
            .filter(Challenge.completed_at.is_not(None), Challenge.completed_at >= start, Challenge.completed_at < end)
            .scalar()
            or 0
        )
        metrics["agent_registrations.received"] = (
            db.query(func.count(AgentRegistration.id))
            .filter(AgentRegistration.received_at >= start, AgentRegistration.received_at < end)
            .scalar()
            or 0
        )
        metrics["agent_reports.received"] = (
            db.query(func.count(AgentReport.id)).filter(AgentReport.received_at >= start, AgentReport.received_at < end).scalar() or 0
        )
        metrics["agent_access_requests.received"] = (
            db.query(func.count(AgentAccessRequest.id))
            .filter(AgentAccessRequest.received_at >= start, AgentAccessRequest.received_at < end)
            .scalar()
            or 0
        )
        metrics["alerts.created"] = db.query(func.count(Alert.id)).filter(Alert.created_at >= start, Alert.created_at < end).scalar() or 0
        for key, value in sorted(metrics.items()):
            upsert(day, key, int(value))
    db.flush()
    return written


def enforce_retention(db: Session) -> dict[str, int]:
    """Apply configured privacy retention to expired research data.

    This function is intentionally scoped to retention expiry. It is used by the
    automated retention job and tests; it is not an arbitrary administrative
    deletion API.
    """
    settings = get_settings()
    now = utcnow()
    counts: dict[str, int] = {}
    counts["aggregate_statistics_written"] = aggregate_daily_statistics(db, now)

    def delete_expired(model, column, days: int, key: str) -> None:
        cutoff = now - timedelta(days=days)
        rows = db.query(model).filter(column < cutoff).all()
        counts[key] = len(rows)
        for row in rows:
            db.delete(row)

    delete_expired(Event, Event.timestamp, settings.event_retention_days, "events")
    delete_expired(AgentReport, AgentReport.received_at, settings.report_retention_days, "agent_reports")
    delete_expired(AgentRegistration, AgentRegistration.received_at, settings.report_retention_days, "agent_registrations")
    delete_expired(AgentAccessRequest, AgentAccessRequest.received_at, settings.report_retention_days, "agent_access_requests")
    delete_expired(AuditLog, AuditLog.created_at, settings.audit_retention_days, "audit_logs")
    delete_expired(AdminSession, AdminSession.expires_at, 0, "expired_admin_sessions")
    delete_expired(
        CredentialSighting,
        CredentialSighting.last_seen_at,
        settings.session_retention_days,
        "credential_sightings",
    )
    aggregate_cutoff = now.date() - timedelta(days=settings.aggregate_retention_days)
    aggregate_rows = db.query(AggregateStatistic).filter(AggregateStatistic.period_start < aggregate_cutoff).all()
    counts["aggregate_statistics"] = len(aggregate_rows)
    for row in aggregate_rows:
        db.delete(row)

    session_cutoff = now - timedelta(days=settings.session_retention_days)
    sessions = db.query(ResearchSession).filter(ResearchSession.last_seen_at < session_cutoff).all()
    counts["sessions"] = len(sessions)
    for session in sessions:
        for report in session.reports:
            db.delete(report)
        for registration in session.registrations:
            db.delete(registration)
        for access_request in session.access_requests:
            db.delete(access_request)
        for challenge in session.challenges:
            db.delete(challenge)
        for alert in session.alerts:
            db.delete(alert)
        for intake in db.query(PartnerIntake).filter(PartnerIntake.session_id == session.id).all():
            db.delete(intake)
        db.delete(session)
    db.flush()
    return counts


def pseudonymize_network_identifier(identifier: str, secret: str) -> str:
    import hashlib
    import hmac

    return hmac.new(secret.encode(), identifier.encode(), hashlib.sha256).hexdigest()
