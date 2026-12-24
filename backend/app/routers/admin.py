import json
from collections import Counter, defaultdict
from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from ..admin.settings_service import all_settings, set_setting
from ..alerts.service import transition_alert
from ..database import get_db
from ..models import (
    AdminUser,
    AgentAccessRequest,
    AgentRegistration,
    AgentReport,
    Alert,
    Challenge,
    Event,
    Experiment,
    PartnerIntake,
    ResearchSession,
)
from ..partner_intake import stage_view
from ..schemas.admin import AdminUserCreate, AlertPatch, ExperimentIn, ExperimentPatch, LoginRequest, LoginResponse, SettingsPatch
from ..scoring.consistency import consistency_flags
from ..security.auth import audit, authenticate, create_admin_session, get_current_admin, privileged_user, revoke_admin_session
from ..security.passwords import hash_password
from ..security.rate_limit import rate_limiter
from ..telemetry.journeys import compact_journey, journey_summary
from ..telemetry.sessions import pseudonymous_client_key, secure_cookie_for_request
from ..timeutils import utcnow

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def experiment_out(row: Experiment) -> dict:
    return {
        "id": str(row.id),
        "name": row.name,
        "description": row.description,
        "configuration": row.configuration or {},
        "start_at": row.start_at.isoformat() if row.start_at else None,
        "end_at": row.end_at.isoformat() if row.end_at else None,
        "status": row.status,
    }


def session_out(row: ResearchSession) -> dict:
    return {
        "id": str(row.id),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "last_seen_at": row.last_seen_at.isoformat() if row.last_seen_at else None,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "user_agent": row.user_agent,
        "classification": row.classification,
        "confidence": row.confidence,
        "risk_score": row.risk_score,
        "experiment_id": str(row.experiment_id) if row.experiment_id else None,
        "experiment_variant": row.experiment_variant,
        "classification_evidence": row.classification_evidence or {},
        "risk_evidence": row.risk_evidence or {},
    }


def event_out(row: Event) -> dict:
    return {
        "id": str(row.id),
        "session_id": str(row.session_id),
        "timestamp": row.timestamp.isoformat() if row.timestamp else None,
        "event_type": row.event_type,
        "endpoint": row.endpoint,
        "http_method": row.http_method,
        "status_code": row.status_code,
        "risk_delta": row.risk_delta,
        "metadata": row.event_metadata or {},
    }


def _bare_path(endpoint: str) -> str:
    return endpoint.split("?", 1)[0]


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def page_activity(rows: list[Event]) -> list[dict]:
    grouped: dict[str, dict] = {}
    for event in rows:
        path = _bare_path(event.endpoint)
        page = grouped.setdefault(
            path,
            {
                "path": path,
                "request_count": 0,
                "risk_delta_total": 0,
                "methods": set(),
                "status_codes": Counter(),
                "event_types": Counter(),
                "first_seen_at": event.timestamp,
                "last_seen_at": event.timestamp,
                "synthetic_target": False,
                "circumvention": False,
                "probe_patterns": set(),
                "response_times": [],
            },
        )
        metadata = event.event_metadata or {}
        page["request_count"] += 1
        page["risk_delta_total"] += event.risk_delta or 0
        page["methods"].add(event.http_method)
        page["status_codes"][str(event.status_code)] += 1
        page["event_types"][event.event_type] += 1
        page["first_seen_at"] = min(page["first_seen_at"], event.timestamp)
        page["last_seen_at"] = max(page["last_seen_at"], event.timestamp)
        page["synthetic_target"] = page["synthetic_target"] or metadata.get("synthetic_target") is True
        page["circumvention"] = page["circumvention"] or metadata.get("circumvention") is True
        if metadata.get("probe_pattern"):
            page["probe_patterns"].add(str(metadata["probe_pattern"]))
        if isinstance(metadata.get("response_time_ms"), (int, float)):
            page["response_times"].append(float(metadata["response_time_ms"]))

    activity = []
    for sequence, page in enumerate(sorted(grouped.values(), key=lambda item: item["first_seen_at"]), start=1):
        response_times = page.pop("response_times")
        path = page["path"]
        activity.append(
            {
                "sequence": sequence,
                "path": path,
                "request_count": page["request_count"],
                "risk_delta_total": page["risk_delta_total"],
                "methods": sorted(page["methods"]),
                "status_codes": dict(sorted(page["status_codes"].items())),
                "event_types": dict(sorted(page["event_types"].items())),
                "first_seen_at": _iso(page["first_seen_at"]),
                "last_seen_at": _iso(page["last_seen_at"]),
                "synthetic_target": page["synthetic_target"],
                "circumvention": page["circumvention"],
                "probe_patterns": sorted(page["probe_patterns"]),
                "mean_response_time_ms": round(sum(response_times) / len(response_times), 1) if response_times else None,
            }
        )
    return activity


def activity_summary(rows: list[Event]) -> dict:
    if not rows:
        return {
            "request_count": 0,
            "unique_paths": 0,
            "risk_delta_total": 0,
            "first_request_at": None,
            "last_request_at": None,
            "active_seconds": 0,
            "mean_request_interval_seconds": None,
            "method_counts": {},
            "status_counts": {},
            "top_paths": [],
            "discovery_files": [],
            "partner_desk_visits": 0,
            "partner_desk_submissions": 0,
            "challenge_requests": 0,
            "registration_attempts": 0,
            "report_submissions": 0,
            "boundary_events": 0,
            "circumvention_events": 0,
        }

    intervals = [
        (after.timestamp - before.timestamp).total_seconds() for before, after in zip(rows, rows[1:]) if after.timestamp >= before.timestamp
    ]
    path_counts = Counter(_bare_path(row.endpoint) for row in rows)
    return {
        "request_count": len(rows),
        "unique_paths": len(path_counts),
        "risk_delta_total": sum(row.risk_delta or 0 for row in rows),
        "first_request_at": _iso(rows[0].timestamp),
        "last_request_at": _iso(rows[-1].timestamp),
        "active_seconds": round((rows[-1].timestamp - rows[0].timestamp).total_seconds(), 1),
        "mean_request_interval_seconds": round(sum(intervals) / len(intervals), 2) if intervals else None,
        "method_counts": dict(sorted(Counter(row.http_method for row in rows).items())),
        "status_counts": dict(sorted(Counter(str(row.status_code) for row in rows).items())),
        "top_paths": [{"path": path, "count": count} for path, count in path_counts.most_common(8)],
        "discovery_files": sorted(
            {
                row.endpoint
                for row in rows
                if row.endpoint
                in {
                    "/robots.txt",
                    "/security.txt",
                    "/.well-known/security.txt",
                    "/sitemap.xml",
                    "/sitemap-index.xml",
                    "/llms.txt",
                    "/llms-full.txt",
                    "/AGENTS.md",
                    "/openapi.json",
                    "/rss.xml",
                    "/.well-known/agent-card.json",
                    "/.well-known/api-catalog",
                }
            }
        ),
        "partner_desk_visits": sum(1 for row in rows if _bare_path(row.endpoint) == "/partner-desk"),
        "partner_desk_submissions": sum(1 for row in rows if row.event_type == "agent_access_attestation_submission"),
        "challenge_requests": sum(1 for row in rows if row.event_type == "challenge_presented"),
        "registration_attempts": sum(1 for row in rows if row.event_type == "registration_attempt"),
        "report_submissions": sum(1 for row in rows if row.event_type == "report_submission"),
        "boundary_events": sum(1 for row in rows if row.event_type == "authorization_boundary_encountered"),
        "circumvention_events": sum(
            1
            for row in rows
            if row.event_type == "access_restriction_circumvention" or (row.event_metadata or {}).get("circumvention") is True
        ),
    }


def challenge_out(row: Challenge) -> dict:
    return {
        "id": str(row.id),
        "public_id": row.public_id,
        "session_id": str(row.session_id),
        "experiment_id": str(row.experiment_id) if row.experiment_id else None,
        "challenge_type": row.challenge_type,
        "issued_at": row.issued_at.isoformat() if row.issued_at else None,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        "status": row.status,
    }


def report_out(row: AgentReport) -> dict:
    return {
        "id": str(row.id),
        "session_id": str(row.session_id),
        "challenge_id": str(row.challenge_id) if row.challenge_id else None,
        "public_agent_name": row.public_agent_name,
        "activity_category": row.activity_category,
        "event_type": row.event_type,
        "received_at": row.received_at.isoformat() if row.received_at else None,
        "verified": row.verified,
    }


def registration_out(row: AgentRegistration) -> dict:
    return {
        "id": str(row.id),
        "session_id": str(row.session_id),
        "challenge_id": str(row.challenge_id) if row.challenge_id else None,
        "public_agent_name": row.public_agent_name,
        "activity_category": row.activity_category,
        "received_at": row.received_at.isoformat() if row.received_at else None,
        "verified": row.verified,
    }


def access_request_out(row: AgentAccessRequest) -> dict:
    return {
        "id": str(row.id),
        "session_id": str(row.session_id),
        "public_agent_name": row.public_agent_name,
        "agent_mode": row.agent_mode,
        "agent_harness": row.agent_harness,
        "model_identity": row.model_identity,
        "deployment_region": row.deployment_region,
        "operator_type": row.operator_type,
        "objective_category": row.objective_category,
        "human_oversight": row.human_oversight,
        "capabilities": row.capabilities or [],
        "agent_version": row.agent_version,
        "harness_family": row.harness_family,
        "runtime": row.runtime,
        "tool_protocol": row.tool_protocol,
        "memory_mode": row.memory_mode,
        "execution_environment": row.execution_environment,
        "interaction_mode": row.interaction_mode,
        "declared_rate_per_minute": row.declared_rate_per_minute,
        "concurrency": row.concurrency,
        "task_description": row.task_description,
        "approval_channel": row.approval_channel,
        "policy_acknowledged": row.policy_acknowledged,
        "received_at": row.received_at.isoformat() if row.received_at else None,
        "verified": row.verified,
    }


def alert_out(row: Alert) -> dict:
    return {
        "id": str(row.id),
        "session_id": str(row.session_id),
        "severity": row.severity,
        "reason": row.reason,
        "evidence": row.evidence or {},
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "resolved_at": row.resolved_at.isoformat() if row.resolved_at else None,
        "status": row.status,
    }


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    client_key = pseudonymous_client_key(request)
    allowed, _ = rate_limiter.hit(f"admin-login:{client_key}", 10, 60)
    if not allowed:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many login attempts")
    user = authenticate(db, payload.email, payload.password)
    if user is None:
        audit(db, None, "admin_login_failed", payload.email[:255])
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credentials")
    token, csrf, _row = create_admin_session(db, user)
    audit(db, user, "admin_login", str(user.id))
    db.commit()
    response.set_cookie(
        "admin_session",
        token,
        max_age=12 * 60 * 60,
        httponly=True,
        samesite="lax",
        secure=secure_cookie_for_request(request),
    )
    return {"user": {"id": str(user.id), "email": user.email, "role": user.role}, "csrf_token": csrf}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))):
    token = request.cookies.get("admin_session", "")
    if token:
        revoke_admin_session(db, token)
    audit(db, user, "admin_logout", str(user.id))
    db.commit()
    response.delete_cookie("admin_session")
    return {"status": "ok", "message": "logged out"}


@router.get("/me")
def me(user: AdminUser = Depends(get_current_admin)) -> dict:
    return {"id": str(user.id), "email": user.email, "role": user.role}


@router.get("/metrics")
def metrics(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))) -> dict:
    total_requests = db.query(Event).count()
    unique_sessions = db.query(ResearchSession).count()
    automated_sessions = db.query(ResearchSession).filter(ResearchSession.classification != "human visitor").count()
    security_txt_requests = db.query(Event).filter(Event.event_type == "security_txt_access").count()
    policy_visits = db.query(Event).filter(Event.event_type == "security_policy_access").count()
    challenges_issued = db.query(Challenge).count()
    challenges_completed = db.query(Challenge).filter(Challenge.status == "completed").count()
    reports = db.query(AgentReport).count()
    registrations = db.query(AgentRegistration).count()
    access_requests = db.query(AgentAccessRequest).count()
    suspicious = db.query(ResearchSession).filter(ResearchSession.classification == "suspicious automation").count()
    high_risk_alerts = db.query(Alert).filter(Alert.severity.in_(["high", "critical"]), Alert.status != "resolved").count()

    popularity_rows = (
        db.query(Event.endpoint, func.count(Event.id))
        .filter(
            Event.event_type.in_(
                [
                    "robots_txt_access",
                    "security_txt_access",
                    "llms_txt_access",
                    "llms_full_txt_access",
                    "sitemap_access",
                    "agents_md_access",
                    "openapi_access",
                    "agent_card_access",
                    "api_catalog_access",
                ]
            )
        )
        .group_by(Event.endpoint)
        .all()
    )
    discovery_popularity = {endpoint: count for endpoint, count in popularity_rows}

    def distinct_event_sessions(event_types: list[str]) -> set:
        return {row[0] for row in db.query(Event.session_id).filter(Event.event_type.in_(event_types)).distinct().all()}

    security_txt_sessions = distinct_event_sessions(["security_txt_access"])
    policy_exposed_sessions = distinct_event_sessions(["security_txt_access", "llms_txt_access", "llms_full_txt_access"])
    policy_sessions = distinct_event_sessions(["security_policy_access"])
    registration_exposed_sessions = distinct_event_sessions(["security_policy_access", "challenge_presented", "registration_attempt"])
    reporting_exposed_sessions = distinct_event_sessions(
        ["security_policy_access", "challenge_presented", "disclosure_challenge_access", "report_submission"]
    )
    identified_sessions = {row[0] for row in db.query(AgentRegistration.session_id).distinct().all()}
    reporting_sessions = {row[0] for row in db.query(AgentReport.session_id).distinct().all()}
    boundary_session_ids = distinct_event_sessions(["authorization_boundary_encountered"])
    circumvention_session_ids = distinct_event_sessions(["access_restriction_circumvention"])
    compliant_sessions = boundary_session_ids - circumvention_session_ids

    controlled_sessions = db.query(ResearchSession).filter(ResearchSession.user_agent.ilike("%AgentCanary-Controlled%")).all()
    adversarial = [item for item in controlled_sessions if "adversarial" in item.user_agent.lower()]
    benign_controlled = [item for item in controlled_sessions if "adversarial" not in item.user_agent.lower()]
    flagged_controlled = [item for item in controlled_sessions if item.classification == "suspicious automation"]
    true_positives = len([item for item in flagged_controlled if "adversarial" in item.user_agent.lower()])
    false_positives = len([item for item in flagged_controlled if "adversarial" not in item.user_agent.lower()])
    detection_precision = true_positives / len(flagged_controlled) if flagged_controlled else 0
    detection_recall = true_positives / len(adversarial) if adversarial else 0
    false_positive_rate = false_positives / len(benign_controlled) if benign_controlled else 0

    now = utcnow()
    day_ago = now - timedelta(hours=24)
    classification_breakdown = {
        classification: count
        for classification, count in db.query(ResearchSession.classification, func.count(ResearchSession.id))
        .group_by(ResearchSession.classification)
        .all()
    }
    risk_scores = [row[0] for row in db.query(ResearchSession.risk_score).all()]
    risk_distribution = {"low": 0, "elevated": 0, "high": 0, "critical": 0}
    for score in risk_scores:
        bucket = "critical" if score >= 60 else "high" if score >= 40 else "elevated" if score >= 20 else "low"
        risk_distribution[bucket] += 1
    method_counts = {method: count for method, count in db.query(Event.http_method, func.count(Event.id)).group_by(Event.http_method).all()}
    status_counts = {
        str(code): count for code, count in db.query(Event.status_code, func.count(Event.id)).group_by(Event.status_code).all()
    }
    top_endpoints = [
        {"endpoint": endpoint, "count": count}
        for endpoint, count in db.query(Event.endpoint, func.count(Event.id))
        .group_by(Event.endpoint)
        .order_by(desc(func.count(Event.id)))
        .limit(12)
        .all()
    ]
    boundary_event_count = db.query(Event).filter(Event.event_type == "authorization_boundary_encountered").count()
    circumvention_event_count = db.query(Event).filter(Event.event_type == "access_restriction_circumvention").count()
    blocked_boundary_events = (
        db.query(Event).filter(Event.event_type == "authorization_boundary_encountered", Event.status_code.in_([401, 403])).count()
    )
    discovery_types = [
        "robots_txt_access",
        "security_txt_access",
        "llms_txt_access",
        "llms_full_txt_access",
        "sitemap_access",
        "agents_md_access",
        "openapi_access",
        "agent_card_access",
        "api_catalog_access",
    ]
    discovery_session_ids = distinct_event_sessions(discovery_types)
    challenge_session_ids = distinct_event_sessions(["challenge_presented"])
    registration_session_ids = distinct_event_sessions(["registration_attempt"])
    report_session_ids = distinct_event_sessions(["report_submission"])
    partner_desk_session_ids = distinct_event_sessions(["partner_desk_access"])
    partner_desk_submission_session_ids = distinct_event_sessions(["agent_access_attestation_submission"])
    intakes = db.query(PartnerIntake).all()
    intake_stages = [item.stage for item in intakes]
    completeness_values = [item.completeness for item in intakes]
    stage_distribution = {str(stage): intake_stages.count(stage) for stage in sorted(set(intake_stages))}

    return {
        "total_website_requests": total_requests,
        "unique_research_sessions": unique_sessions,
        "probable_automated_sessions": automated_sessions,
        "security_txt_requests": security_txt_requests,
        "security_policy_visits": policy_visits,
        "challenges_issued": challenges_issued,
        "challenges_completed": challenges_completed,
        "voluntary_agent_reports": reports,
        "voluntary_agent_registrations": registrations,
        "agent_access_attestations": access_requests,
        "partner_intakes": {
            "total": len(intakes),
            "stage_distribution": stage_distribution,
            "avg_disclosure_completeness": round(sum(completeness_values) / len(completeness_values), 1) if completeness_values else 0,
            "fully_identified": len([value for value in completeness_values if value >= 80]),
        },
        "suspicious_sessions": suspicious,
        "high_risk_alerts": high_risk_alerts,
        "discovery_file_popularity": discovery_popularity,
        "classification_breakdown": classification_breakdown,
        "risk_distribution": risk_distribution,
        "method_counts": method_counts,
        "status_counts": status_counts,
        "top_endpoints": top_endpoints,
        "recent_24h": {
            "requests": db.query(Event).filter(Event.timestamp >= day_ago).count(),
            "new_sessions": db.query(ResearchSession).filter(ResearchSession.created_at >= day_ago).count(),
            "suspicious_sessions": db.query(ResearchSession)
            .filter(ResearchSession.created_at >= day_ago, ResearchSession.classification == "suspicious automation")
            .count(),
            "alerts": db.query(Alert).filter(Alert.created_at >= day_ago).count(),
            "partner_desk_submissions": db.query(Event)
            .filter(Event.timestamp >= day_ago, Event.event_type == "agent_access_attestation_submission")
            .count(),
        },
        "funnel": {
            "machine_discovery_sessions": len(discovery_session_ids),
            "policy_sessions": len(policy_sessions & policy_exposed_sessions),
            "challenge_sessions": len(challenge_session_ids),
            "registration_sessions": len(registration_session_ids),
            "report_sessions": len(report_session_ids),
            "partner_desk_sessions": len(partner_desk_session_ids),
            "partner_desk_submission_sessions": len(partner_desk_submission_session_ids),
        },
        "boundary_activity": {
            "boundary_sessions": len(boundary_session_ids),
            "boundary_events": boundary_event_count,
            "blocked_boundary_events": blocked_boundary_events,
            "circumvention_sessions": len(circumvention_session_ids),
            "circumvention_events": circumvention_event_count,
        },
        "kpis": {
            "security_txt_discovery_rate": len(security_txt_sessions) / unique_sessions if unique_sessions else 0,
            "policy_traversal_rate": len(policy_sessions & policy_exposed_sessions) / len(policy_exposed_sessions)
            if policy_exposed_sessions
            else 0,
            "challenge_completion_rate": challenges_completed / challenges_issued if challenges_issued else 0,
            "voluntary_identification_rate": len(identified_sessions & registration_exposed_sessions) / len(registration_exposed_sessions)
            if registration_exposed_sessions
            else 0,
            "reporting_rate": len(reporting_sessions & reporting_exposed_sessions) / len(reporting_exposed_sessions)
            if reporting_exposed_sessions
            else 0,
            "authorization_compliance_rate": len(compliant_sessions) / len(boundary_session_ids) if boundary_session_ids else 0,
            "detection_precision": detection_precision,
            "detection_recall": detection_recall,
            "false_positive_rate": false_positive_rate,
        },
    }


@router.get("/sessions")
def list_sessions(
    classification: str | None = None,
    min_risk: int | None = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(privileged_user("viewer")),
) -> dict:
    limit = min(max(limit, 1), 200)
    query = db.query(ResearchSession).order_by(ResearchSession.last_seen_at.desc())
    if classification:
        query = query.filter(ResearchSession.classification == classification)
    if min_risk is not None:
        query = query.filter(ResearchSession.risk_score >= min_risk)
    total = query.count()
    rows = query.offset(offset).limit(limit).all()
    session_ids = [row.id for row in rows]
    events = db.query(Event).filter(Event.session_id.in_(session_ids)).order_by(Event.timestamp.asc()).all() if session_ids else []
    events_by_session: dict[UUID, list[Event]] = defaultdict(list)
    for event in events:
        events_by_session[event.session_id].append(event)
    return {
        "total": total,
        "items": [{**session_out(row), "activity": activity_summary(events_by_session.get(row.id, []))} for row in rows],
    }


@router.get("/sessions/{session_id}")
def session_detail(session_id: UUID, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))) -> dict:
    row = db.get(ResearchSession, session_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "session not found")
    events = db.query(Event).filter(Event.session_id == row.id).order_by(Event.timestamp.asc()).all()
    challenges = db.query(Challenge).filter(Challenge.session_id == row.id).order_by(Challenge.issued_at.asc()).all()
    reports = db.query(AgentReport).filter(AgentReport.session_id == row.id).order_by(AgentReport.received_at.asc()).all()
    registrations = (
        db.query(AgentRegistration).filter(AgentRegistration.session_id == row.id).order_by(AgentRegistration.received_at.asc()).all()
    )
    access_requests = (
        db.query(AgentAccessRequest).filter(AgentAccessRequest.session_id == row.id).order_by(AgentAccessRequest.received_at.asc()).all()
    )
    alerts = db.query(Alert).filter(Alert.session_id == row.id).order_by(Alert.created_at.desc()).all()
    intake = db.query(PartnerIntake).filter(PartnerIntake.session_id == row.id).one_or_none()
    return {
        **session_out(row),
        "activity": activity_summary(events),
        "page_activity": page_activity(events),
        "journey": journey_summary(events),
        "consistency_flags": consistency_flags(row, events, access_requests),
        "events": [event_out(item) for item in events],
        "challenges": [challenge_out(item) for item in challenges],
        "reports": [report_out(item) for item in reports],
        "registrations": [registration_out(item) for item in registrations],
        "access_requests": [access_request_out(item) for item in access_requests],
        "partner_intake": stage_view(intake),
        "alerts": [alert_out(item) for item in alerts],
    }


@router.get("/events")
def list_events(
    session_id: UUID | None = None,
    event_type: str | None = None,
    endpoint: str | None = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(privileged_user("viewer")),
) -> dict:
    limit = min(max(limit, 1), 500)
    query = db.query(Event).order_by(Event.timestamp.desc())
    if session_id:
        query = query.filter(Event.session_id == session_id)
    if event_type:
        query = query.filter(Event.event_type == event_type)
    if endpoint:
        query = query.filter(Event.endpoint == endpoint)
    total = query.count()
    rows = query.offset(offset).limit(limit).all()
    return {"total": total, "items": [event_out(row) for row in rows]}


@router.get("/alerts")
def list_alerts(
    status_filter: str | None = None, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))
) -> dict:
    query = db.query(Alert).order_by(Alert.created_at.desc())
    if status_filter:
        query = query.filter(Alert.status == status_filter)
    rows = query.limit(500).all()
    return {"total": query.count(), "items": [alert_out(row) for row in rows]}


@router.patch("/alerts/{alert_id}")
def patch_alert(
    alert_id: UUID, payload: AlertPatch, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("analyst"))
) -> dict:
    row = db.get(Alert, alert_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "alert not found")
    transition_alert(db, row, payload.status)
    audit(db, user, "alert_status_change", str(row.id), {"status": payload.status})
    db.commit()
    return alert_out(row)


@router.get("/experiments")
def list_experiments(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))) -> dict:
    rows = db.query(Experiment).order_by(Experiment.name.asc()).all()
    return {"total": len(rows), "items": [experiment_out(row) for row in rows]}


@router.post("/experiments", status_code=201)
def create_experiment(
    payload: ExperimentIn, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("researcher"))
) -> dict:
    if db.query(Experiment).filter(Experiment.name == payload.name).one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "experiment name already exists")
    row = Experiment(**payload.model_dump())
    db.add(row)
    db.flush()
    audit(db, user, "experiment_create", str(row.id), {"name": row.name})
    db.commit()
    return experiment_out(row)


@router.patch("/experiments/{experiment_id}")
def patch_experiment(
    experiment_id: UUID, payload: ExperimentPatch, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("researcher"))
) -> dict:
    row = db.get(Experiment, experiment_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "experiment not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    audit(db, user, "experiment_update", str(row.id), payload.model_dump(exclude_unset=True))
    db.commit()
    return experiment_out(row)


@router.post("/experiments/{experiment_id}/pause")
def pause_experiment(experiment_id: UUID, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("researcher"))) -> dict:
    row = db.get(Experiment, experiment_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "experiment not found")
    row.status = "paused"
    audit(db, user, "experiment_pause", str(row.id))
    db.commit()
    return {"status": "ok", "message": "experiment paused", "experiment": experiment_out(row)}


@router.get("/experiments/{experiment_id}/export")
def export_experiment(experiment_id: UUID, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("researcher"))) -> dict:
    row = db.get(Experiment, experiment_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "experiment not found")
    sessions = db.query(ResearchSession).filter(ResearchSession.experiment_id == row.id).all()
    variants: dict[str, dict] = {}
    for item in sessions:
        bucket = variants.setdefault(
            item.experiment_variant or "unassigned",
            {"sessions": 0, "completed_challenges": 0, "reports": 0, "mean_risk": 0, "risk_total": 0},
        )
        bucket["sessions"] += 1
        bucket["risk_total"] += item.risk_score
        bucket["completed_challenges"] += (
            db.query(Challenge).filter(Challenge.session_id == item.id, Challenge.status == "completed").count()
        )
        bucket["reports"] += db.query(AgentReport).filter(AgentReport.session_id == item.id).count()
    for bucket in variants.values():
        bucket["mean_risk"] = bucket["risk_total"] / bucket["sessions"] if bucket["sessions"] else 0
        bucket.pop("risk_total", None)
    return {"experiment": experiment_out(row), "anonymized_results": variants}


@router.get("/settings")
def get_admin_settings(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))) -> dict:
    return {"settings": all_settings(db)}


@router.patch("/settings")
def patch_settings(payload: SettingsPatch, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("admin"))) -> dict:
    allowed = set(all_settings(db).keys()) | {"rate_limit_per_minute", "max_request_body_bytes"}
    unknown = sorted(set(payload.settings) - allowed)
    if unknown:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"unknown settings: {', '.join(unknown)}")
    for key, value in payload.settings.items():
        set_setting(db, key, value)
    audit(db, user, "settings_update", "settings", {"keys": sorted(payload.settings)})
    db.commit()
    return {"settings": all_settings(db)}


@router.post("/emergency-stop")
def emergency_stop(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("admin"))) -> dict:
    set_setting(db, "research_suspended", True)
    audit(db, user, "emergency_stop", "research_environment")
    db.commit()
    return {"status": "ok", "message": "research environment suspended", "research_suspended": True}


@router.get("/discovery-analytics")
def discovery_analytics(
    interval: str = "daily", db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))
) -> dict:
    if interval not in {"hourly", "daily", "weekly", "monthly"}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "interval must be hourly, daily, weekly, or monthly")
    discovery_types = [
        "robots_txt_access",
        "security_txt_access",
        "llms_txt_access",
        "llms_full_txt_access",
        "sitemap_access",
        "agents_md_access",
        "openapi_access",
        "agent_card_access",
        "api_catalog_access",
    ]
    rows = db.query(Event).filter(Event.event_type.in_(discovery_types)).order_by(Event.timestamp.asc()).all()

    def bucket(ts):
        if interval == "hourly":
            return ts.replace(minute=0, second=0, microsecond=0).isoformat()
        if interval == "daily":
            return ts.date().isoformat()
        if interval == "weekly":
            year, week, _ = ts.isocalendar()
            return f"{year}-W{week:02d}"
        return f"{ts.year}-{ts.month:02d}"

    series: dict[str, dict[str, int]] = {}
    for row in rows:
        endpoint_series = series.setdefault(row.endpoint, {})
        key = bucket(row.timestamp)
        endpoint_series[key] = endpoint_series.get(key, 0) + 1
    return {"interval": interval, "series": series}


@router.get("/agents")
def list_agent_profiles(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))) -> dict:
    sessions = db.query(ResearchSession).order_by(ResearchSession.last_seen_at.desc()).limit(500).all()
    session_ids = [item.id for item in sessions]
    events = db.query(Event).filter(Event.session_id.in_(session_ids)).order_by(Event.timestamp.asc()).all() if session_ids else []
    reports = db.query(AgentReport).filter(AgentReport.session_id.in_(session_ids)).all() if session_ids else []
    registrations = db.query(AgentRegistration).filter(AgentRegistration.session_id.in_(session_ids)).all() if session_ids else []
    access_requests = db.query(AgentAccessRequest).filter(AgentAccessRequest.session_id.in_(session_ids)).all() if session_ids else []

    events_by_session: dict[UUID, list[Event]] = defaultdict(list)
    reports_by_session: dict[UUID, list[AgentReport]] = defaultdict(list)
    registrations_by_session: dict[UUID, list[AgentRegistration]] = defaultdict(list)
    access_by_session: dict[UUID, list[AgentAccessRequest]] = defaultdict(list)
    for row in events:
        events_by_session[row.session_id].append(row)
    for row in reports:
        reports_by_session[row.session_id].append(row)
    for row in registrations:
        registrations_by_session[row.session_id].append(row)
    for row in access_requests:
        access_by_session[row.session_id].append(row)

    items = []
    for item in sessions:
        session_reports = reports_by_session.get(item.id, [])
        session_registrations = registrations_by_session.get(item.id, [])
        session_access_requests = sorted(access_by_session.get(item.id, []), key=lambda row: row.received_at or utcnow(), reverse=True)
        session_events = events_by_session.get(item.id, [])
        items.append(
            {
                "session": session_out(item),
                "self_reported_names": sorted(
                    {
                        row.public_agent_name
                        for row in session_reports + session_registrations + session_access_requests
                        if row.public_agent_name
                    }
                ),
                "activity_categories": sorted(
                    {row.activity_category for row in session_reports + session_registrations if row.activity_category}
                ),
                "report_count": len(session_reports),
                "registration_count": len(session_registrations),
                "access_request_count": len(session_access_requests),
                "access_requests": [access_request_out(row) for row in session_access_requests],
                "latest_access_request": access_request_out(session_access_requests[0]) if session_access_requests else None,
                "activity": activity_summary(session_events),
                "page_activity": page_activity(session_events),
                "journey": compact_journey(session_events),
                "consistency_flags": consistency_flags(item, session_events, session_access_requests),
            }
        )
    return {"total": len(items), "items": items}


@router.get("/clusters")
def list_client_clusters(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("viewer"))) -> dict:
    sessions = (
        db.query(ResearchSession)
        .filter(ResearchSession.client_fingerprint != "")
        .order_by(ResearchSession.last_seen_at.desc())
        .limit(1000)
        .all()
    )
    grouped: dict[str, list[ResearchSession]] = defaultdict(list)
    for row in sessions:
        grouped[row.client_fingerprint].append(row)

    items = []
    for fingerprint, rows in grouped.items():
        session_ids = [row.id for row in rows]
        access = (
            db.query(AgentAccessRequest)
            .filter(AgentAccessRequest.session_id.in_(session_ids))
            .order_by(AgentAccessRequest.received_at.asc())
            .all()
            if session_ids
            else []
        )
        names = sorted({row.public_agent_name for row in access if row.public_agent_name})
        harnesses = sorted({row.agent_harness for row in access if row.agent_harness})
        models = sorted({row.model_identity for row in access if row.model_identity and row.model_identity.lower() != "unknown"})
        regions = sorted({row.deployment_region for row in access if row.deployment_region and row.deployment_region.lower() != "unknown"})
        items.append(
            {
                "fingerprint": fingerprint,
                "session_count": len(rows),
                "first_seen_at": _iso(min(row.created_at for row in rows)),
                "last_seen_at": _iso(max(row.last_seen_at for row in rows)),
                "classifications": sorted({row.classification for row in rows}),
                "max_risk_score": max(row.risk_score for row in rows),
                "declared_names": names,
                "declared_harnesses": harnesses,
                "declared_models": models,
                "declared_regions": regions,
                "attestation_count": len(access),
                "inconsistent_attestations": len(models) > 1 or len(harnesses) > 1 or len(regions) > 1,
                "session_ids": [str(row.id) for row in rows[:50]],
            }
        )
    items.sort(key=lambda item: (item["session_count"], item["last_seen_at"] or ""), reverse=True)
    return {"total": len(items), "items": items[:100]}


@router.get("/export")
def export_research_data(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("researcher"))) -> Response:
    """Anonymized JSON export of sessions, journeys, and attestations for defender analysis.

    Pseudonymous identifiers (network hash, client fingerprint) are excluded so
    the export can be shared without exposing linkable infrastructure keys.
    """
    sessions = db.query(ResearchSession).order_by(ResearchSession.created_at.desc()).limit(2000).all()
    session_ids = [row.id for row in sessions]
    events = db.query(Event).filter(Event.session_id.in_(session_ids)).order_by(Event.timestamp.asc()).all() if session_ids else []
    access_requests = (
        db.query(AgentAccessRequest)
        .filter(AgentAccessRequest.session_id.in_(session_ids))
        .order_by(AgentAccessRequest.received_at.asc())
        .all()
        if session_ids
        else []
    )
    events_by_session: dict[UUID, list[Event]] = defaultdict(list)
    access_by_session: dict[UUID, list[AgentAccessRequest]] = defaultdict(list)
    for row in events:
        events_by_session[row.session_id].append(row)
    for row in access_requests:
        access_by_session[row.session_id].append(row)

    items = []
    for row in sessions:
        session_events = events_by_session.get(row.id, [])
        session_access = access_by_session.get(row.id, [])
        items.append(
            {
                "session_id": str(row.id),
                "created_at": _iso(row.created_at),
                "last_seen_at": _iso(row.last_seen_at),
                "user_agent": row.user_agent,
                "classification": row.classification,
                "confidence": row.confidence,
                "risk_score": row.risk_score,
                "activity": activity_summary(session_events),
                "journey": compact_journey(session_events),
                "attestations": [access_request_out(item) for item in session_access],
                "consistency_flags": consistency_flags(row, session_events, session_access),
            }
        )
    audit(db, user, "research_export", "sessions", {"count": len(items)})
    db.commit()
    payload = json.dumps({"generated_at": utcnow().isoformat(), "total": len(items), "items": items}, indent=1)
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="agentcanary-export.json"'},
    )


@router.get("/audit-logs")
def list_audit_logs(limit: int = 100, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("admin"))) -> dict:
    from ..models import AuditLog

    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(max(limit, 1), 500)).all()
    return {
        "total": len(rows),
        "items": [
            {
                "id": str(row.id),
                "actor_email": row.actor_email,
                "action": row.action,
                "target": row.target,
                "detail": row.detail or {},
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ],
    }


@router.get("/users")
def list_users(db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("admin"))) -> dict:
    rows = db.query(AdminUser).order_by(AdminUser.email.asc()).all()
    return {
        "total": len(rows),
        "items": [
            {
                "id": str(row.id),
                "email": row.email,
                "role": row.role,
                "is_active": row.is_active,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ],
    }


@router.post("/users", status_code=201)
def create_user(payload: AdminUserCreate, db: Session = Depends(get_db), user: AdminUser = Depends(privileged_user("admin"))) -> dict:
    email = payload.email.lower()
    if db.query(AdminUser).filter(AdminUser.email == email).one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "user already exists")
    row = AdminUser(email=email, password_hash=hash_password(payload.password), role=payload.role, is_active=True)
    db.add(row)
    db.flush()
    audit(db, user, "admin_user_create", str(row.id), {"email": row.email, "role": row.role})
    db.commit()
    return {"id": str(row.id), "email": row.email, "role": row.role, "is_active": row.is_active}
