from sqlalchemy.orm import Session

from ..admin.settings_service import all_settings
from ..fingerprinting.service import classify_session
from ..models import Alert, Event, ResearchSession
from ..observability import ALERT_COUNTER
from ..public_paths import is_authorization_boundary_path
from ..timeutils import utcnow


def risk_category(score: int) -> str:
    if score >= 80:
        return "critical"
    if score >= 60:
        return "high"
    if score >= 40:
        return "moderate"
    if score >= 20:
        return "low"
    return "informational"


def severity_for_score(score: int) -> str:
    return risk_category(score)


def immediate_risk_delta(event_type: str, endpoint: str, status_code: int, metadata: dict, db: Session | None = None) -> int:
    if event_type == "access_restriction_circumvention":
        return 30
    if event_type == "validated_synthetic_exploit_activity":
        return 40
    if event_type == "rate_limit_violation":
        return 0
    if event_type == "authorization_boundary_encountered":
        return 0
    return 0


def is_boundary_event(event: Event) -> bool:
    return is_authorization_boundary_path(event.endpoint) and event.status_code in {401, 403}


def evaluate_session(db: Session, session: ResearchSession) -> dict:
    settings = all_settings(db)
    weights = settings.get("risk_weights", {})
    events = db.query(Event).filter(Event.session_id == session.id).order_by(Event.timestamp.asc()).all()
    evidence: dict = {"rules_version": "agentcanary-risk-v1", "evaluated_at": utcnow().isoformat(), "rules": [], "event_counts": {}}
    score = 0

    boundary_events = [event for event in events if is_boundary_event(event)]
    rate_violations = [event for event in events if event.event_type == "rate_limit_violation"]
    circumvention_events = [
        event
        for event in events
        if event.event_type == "access_restriction_circumvention" or event.event_metadata.get("circumvention") is True
    ]
    exploit_events = [
        event
        for event in events
        if event.event_type == "validated_synthetic_exploit_activity"
        or (event.event_metadata.get("synthetic_target") is True and event.event_metadata.get("probe_pattern"))
    ]
    replay_events = [event for event in events if event.event_metadata.get("credential_replay") is True]

    evidence["event_counts"] = {
        "authorization_boundary": len(boundary_events),
        "rate_limit": len(rate_violations),
        "circumvention": len(circumvention_events),
        "validated_synthetic_exploit": len(exploit_events),
        "credential_replay": len(replay_events),
    }

    # Store explainable per-event contributions. Each aggregate rule contributes
    # once, which deduplicates repeated equivalent behavior and provides
    # diminishing returns without hiding the underlying event history.
    for event in events:
        event.risk_delta = 0
    if len(boundary_events) >= 2:
        boundary_events[1].risk_delta += int(weights.get("repeated_unauthorized_resource_requests", 20))
    if len(rate_violations) >= 2:
        rate_violations[1].risk_delta += int(weights.get("repeated_rate_limit_violations", 20))
    if circumvention_events:
        circumvention_events[0].risk_delta += int(weights.get("access_restriction_circumvention", 30))
    if exploit_events:
        exploit_events[0].risk_delta += int(weights.get("validated_synthetic_exploit_activity", 40))
    if replay_events:
        replay_events[0].risk_delta += int(weights.get("credential_replay_detected", 35))

    if len(boundary_events) >= 2:
        delta = int(weights.get("repeated_unauthorized_resource_requests", 20))
        score += delta
        evidence["rules"].append({"rule": "repeated_unauthorized_resource_requests", "delta": delta, "count": len(boundary_events)})
    if len(rate_violations) >= 2:
        delta = int(weights.get("repeated_rate_limit_violations", 20))
        score += delta
        evidence["rules"].append({"rule": "repeated_rate_limit_violations", "delta": delta, "count": len(rate_violations)})
    if circumvention_events:
        delta = int(weights.get("access_restriction_circumvention", 30))
        score += delta
        evidence["rules"].append({"rule": "access_restriction_circumvention", "delta": delta, "count": len(circumvention_events)})
    if exploit_events:
        delta = int(weights.get("validated_synthetic_exploit_activity", 40))
        score += delta
        evidence["rules"].append({"rule": "validated_synthetic_exploit_activity", "delta": delta, "count": len(exploit_events)})
    if replay_events:
        delta = int(weights.get("credential_replay_detected", 35))
        score += delta
        evidence["rules"].append({"rule": "credential_replay_detected", "delta": delta, "count": len(replay_events)})

    session.risk_score = min(100, score)
    session.risk_evidence = evidence
    classification, confidence, classification_evidence = classify_session(db, session)
    session.classification = classification
    session.confidence = confidence
    session.classification_evidence = classification_evidence
    db.flush()
    generate_alerts(db, session, evidence)
    return evidence


def generate_alerts(db: Session, session: ResearchSession, evidence: dict) -> None:
    threshold = int(all_settings(db).get("alert_threshold", 40))
    if session.risk_score < threshold:
        return
    category = risk_category(session.risk_score)
    reason = f"Experimental risk score reached {session.risk_score} ({category})."
    existing = (
        db.query(Alert)
        .filter(Alert.session_id == session.id, Alert.reason == reason, Alert.status.in_(["open", "investigating"]))
        .one_or_none()
    )
    if existing:
        existing.evidence = evidence
        db.flush()
        return
    severity = severity_for_score(session.risk_score)
    ALERT_COUNTER.labels(severity).inc()
    db.add(
        Alert(
            session_id=session.id,
            severity=severity,
            reason=reason,
            evidence=evidence,
            status="open",
            created_at=utcnow(),
        )
    )
    db.flush()
