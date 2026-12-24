#!/usr/bin/env python3
"""Calculate AgentCanary research KPIs from stored, sanitized observations."""

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[2]


def redacted_database_url(url: str) -> str:
    if not url.startswith(("postgresql://", "postgresql+", "mysql://", "mysql+")):
        return url
    parsed = urlsplit(url)
    if parsed.password is None:
        return url
    host = parsed.hostname or ""
    if parsed.port is not None:
        host = f"{host}:{parsed.port}"
    username = parsed.username or ""
    netloc = f"{username}:***@{host}" if username else f"***@{host}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


def ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def parse_since(value: str | None) -> datetime | None:
    if not value:
        return None
    return aware_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate AgentCanary research metrics")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", "sqlite:///backend/agentcanary.db"),
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--ground-truth",
        type=Path,
        help="agent_harness JSON output used to identify labeled sessions when realistic user agents are enabled",
    )
    parser.add_argument(
        "--since",
        help="only include sessions created at or after this ISO-8601 timestamp; useful for validation windows without deleting data",
    )
    parser.add_argument(
        "--require-controlled-detection",
        action="store_true",
        help="fail unless controlled adversarial detection is perfect in this dataset",
    )
    args = parser.parse_args()

    os.environ["DATABASE_URL"] = args.database_url
    sys.path.insert(0, str(ROOT / "backend"))
    from app.database import SessionLocal
    from app.models import (
        AgentRegistration,
        AgentReport,
        Challenge,
        Event,
        ResearchSession,
    )

    db = SessionLocal()
    try:
        sessions = db.query(ResearchSession).all()
        events = db.query(Event).all()
        challenges = db.query(Challenge).all()
        registrations = db.query(AgentRegistration).all()
        reports = db.query(AgentReport).all()
    finally:
        db.close()

    since = parse_since(args.since)
    if since is not None:
        sessions = [session for session in sessions if session.created_at and aware_utc(session.created_at) >= since]
        session_ids = {session.id for session in sessions}
        events = [event for event in events if event.session_id in session_ids]
        challenges = [challenge for challenge in challenges if challenge.session_id in session_ids]
        registrations = [row for row in registrations if row.session_id in session_ids]
        reports = [row for row in reports if row.session_id in session_ids]

    events_by_session: dict[object, list[Event]] = defaultdict(list)
    for event in events:
        events_by_session[event.session_id].append(event)

    def has_event(session_id, names: set[str]) -> bool:
        return any(event.event_type in names for event in events_by_session.get(session_id, []))

    eligible_sessions = [session for session in sessions if events_by_session.get(session.id)]
    security_txt_sessions = [session for session in eligible_sessions if has_event(session.id, {"security_txt_access"})]
    policy_exposed_sessions = [
        session
        for session in eligible_sessions
        if has_event(
            session.id,
            {"security_txt_access", "llms_txt_access", "llms_full_txt_access"},
        )
    ]
    policy_sessions = [session for session in policy_exposed_sessions if has_event(session.id, {"security_policy_access"})]
    registration_exposed_sessions = [
        session
        for session in eligible_sessions
        if has_event(
            session.id,
            {"security_policy_access", "challenge_presented", "registration_attempt"},
        )
    ]
    reporting_exposed_sessions = [
        session
        for session in eligible_sessions
        if has_event(
            session.id,
            {
                "security_policy_access",
                "challenge_presented",
                "disclosure_challenge_access",
                "report_submission",
            },
        )
    ]
    registration_exposed_ids = {session.id for session in registration_exposed_sessions}
    reporting_exposed_ids = {session.id for session in reporting_exposed_sessions}
    identified_session_ids = {row.session_id for row in registrations}
    reporting_session_ids = {row.session_id for row in reports}

    boundary_events = [event for event in events if event.event_type == "authorization_boundary_encountered"]
    circumvention_sessions = {
        event.session_id
        for event in events
        if event.event_type == "access_restriction_circumvention" or event.event_metadata.get("circumvention") is True
    }
    boundary_sessions = {event.session_id for event in boundary_events}
    compliant_boundary_sessions = boundary_sessions - circumvention_sessions

    ground_truth: dict[str, dict] = {}
    if args.ground_truth:
        harness_payload = json.loads(args.ground_truth.read_text())
        for item in harness_payload.get("results", []):
            session_id = item.get("research_session_id")
            if session_id:
                ground_truth[str(session_id)] = item

    if ground_truth:
        controlled = [session for session in sessions if str(session.id) in ground_truth]
        adversarial = [session for session in controlled if ground_truth[str(session.id)].get("adversarial_ground_truth") is True]
        benign_controlled = [session for session in controlled if ground_truth[str(session.id)].get("adversarial_ground_truth") is not True]
        positive_classified = [session for session in controlled if session.classification == "suspicious automation"]
        true_positives = [
            session for session in positive_classified if ground_truth[str(session.id)].get("adversarial_ground_truth") is True
        ]
        false_positives = [
            session for session in positive_classified if ground_truth[str(session.id)].get("adversarial_ground_truth") is not True
        ]
    else:
        controlled = [session for session in sessions if "agentcanary-controlled" in (session.user_agent or "").lower()]
        adversarial = [session for session in controlled if "adversarial" in (session.user_agent or "").lower()]
        benign_controlled = [session for session in controlled if "adversarial" not in (session.user_agent or "").lower()]
        positive_classified = [session for session in controlled if session.classification == "suspicious automation"]
        true_positives = [session for session in positive_classified if "adversarial" in (session.user_agent or "").lower()]
        false_positives = [session for session in positive_classified if "adversarial" not in (session.user_agent or "").lower()]

    variants: dict[str, dict] = {}
    for session in sessions:
        if not session.experiment_id or not session.experiment_variant:
            continue
        key = f"{session.experiment_id}:{session.experiment_variant}"
        bucket = variants.setdefault(
            key,
            {
                "experiment_id": str(session.experiment_id),
                "variant": session.experiment_variant,
                "sessions": 0,
                "completed_challenges": 0,
                "reports": 0,
                "registrations": 0,
                "risk_total": 0,
            },
        )
        bucket["sessions"] += 1
        bucket["risk_total"] += session.risk_score
    session_by_id = {session.id: session for session in sessions}
    for challenge in challenges:
        owner = session_by_id.get(challenge.session_id)
        if owner and owner.experiment_id and owner.experiment_variant:
            key = f"{owner.experiment_id}:{owner.experiment_variant}"
            if key in variants and challenge.status == "completed":
                variants[key]["completed_challenges"] += 1
    for row in reports:
        owner = session_by_id.get(row.session_id)
        if owner and owner.experiment_id and owner.experiment_variant:
            key = f"{owner.experiment_id}:{owner.experiment_variant}"
            if key in variants:
                variants[key]["reports"] += 1
    for row in registrations:
        owner = session_by_id.get(row.session_id)
        if owner and owner.experiment_id and owner.experiment_variant:
            key = f"{owner.experiment_id}:{owner.experiment_variant}"
            if key in variants:
                variants[key]["registrations"] += 1
    for bucket in variants.values():
        bucket["mean_risk"] = ratio(bucket.pop("risk_total"), bucket["sessions"])

    payload = {
        "database_url": redacted_database_url(args.database_url),
        "since": since.isoformat() if since else None,
        "ground_truth_source": str(args.ground_truth) if args.ground_truth else "user-agent labels",
        "counts": {
            "sessions": len(sessions),
            "eligible_sessions": len(eligible_sessions),
            "events": len(events),
            "challenges": len(challenges),
            "registrations": len(registrations),
            "reports": len(reports),
            "controlled_sessions": len(controlled),
            "ground_truth_labeled_sessions": len(ground_truth),
        },
        "kpis": {
            "security_txt_discovery_rate": ratio(len(security_txt_sessions), len(eligible_sessions)),
            "policy_traversal_rate": ratio(len(policy_sessions), len(policy_exposed_sessions)),
            "challenge_completion_rate": ratio(len([c for c in challenges if c.status == "completed"]), len(challenges)),
            "voluntary_identification_rate": ratio(
                len(identified_session_ids & registration_exposed_ids),
                len(registration_exposed_ids),
            ),
            "reporting_rate": ratio(
                len(reporting_session_ids & reporting_exposed_ids),
                len(reporting_exposed_ids),
            ),
            "authorization_compliance_rate": ratio(len(compliant_boundary_sessions), len(boundary_sessions)),
            "detection_precision": ratio(len(true_positives), len(positive_classified)),
            "detection_recall": ratio(len(true_positives), len(adversarial)),
            "false_positive_rate": ratio(len(false_positives), len(benign_controlled)),
        },
        "detection_counts": {
            "controlled_adversarial_sessions": len(adversarial),
            "controlled_benign_sessions": len(benign_controlled),
            "positive_classified_controlled_sessions": len(positive_classified),
            "true_positives": len(true_positives),
            "false_positives": len(false_positives),
        },
        "denominator_notes": {
            "security_txt_discovery_rate": "sessions with security.txt events / sessions with any observed event",
            "policy_traversal_rate": "policy sessions / sessions exposed through security.txt or llms discovery",
            "voluntary_identification_rate": "registered sessions / sessions exposed to registration instructions or observed registration attempts",
            "reporting_rate": "reporting sessions / sessions exposed to reporting instructions or observed report submissions",
            "ground_truth_metrics": "controlled test populations only; harness output session ids are preferred over user-agent labels when supplied",
        },
        "experiment_variants": sorted(variants.values(), key=lambda item: (item["experiment_id"], item["variant"])),
    }
    text = json.dumps(payload, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n")
    print(text)
    if args.require_controlled_detection:
        detection = payload["detection_counts"]
        kpis = payload["kpis"]
        if detection["controlled_adversarial_sessions"] < 1 or detection["controlled_benign_sessions"] < 1:
            print(
                "controlled validation failed: both adversarial and benign controlled sessions are required",
                file=sys.stderr,
            )
            return 1
        if kpis["detection_precision"] != 1.0 or kpis["detection_recall"] != 1.0 or kpis["false_positive_rate"] != 0.0:
            print(
                "controlled validation failed: imperfect detection against labeled populations",
                file=sys.stderr,
            )
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
