from datetime import timedelta

from app.challenges.service import complete_challenge, issue_challenge
from app.database import SessionLocal
from app.models import ResearchSession
from app.schemas.public import RegistrationRequest, ReportRequest
from app.telemetry.sessions import session_expired
from app.timeutils import utcnow


def test_session_expiration_unit():
    session = ResearchSession(user_agent="", network_hash="", expires_at=utcnow() - timedelta(seconds=1))
    assert session_expired(session) is True
    session.expires_at = utcnow() + timedelta(minutes=1)
    assert session_expired(session) is False


def test_challenge_generation_and_expiration_unit():
    db = SessionLocal()
    try:
        session = ResearchSession(user_agent="unit", network_hash="x", expires_at=utcnow() + timedelta(minutes=5))
        db.add(session)
        db.flush()
        challenge = issue_challenge(db, session, "semantic")
        assert challenge.public_id.startswith("ALD-")
        assert challenge.challenge_type == "semantic"
        completed, error = complete_challenge(db, challenge.public_id, session.id)
        assert error is None
        assert completed.status == "completed"
        challenge.expires_at = utcnow() - timedelta(seconds=1)
        challenge.status = "issued"
        db.flush()
        expired, error = complete_challenge(db, challenge.public_id, session.id)
        assert error in {"challenge expired", "challenge already completed"}
        db.rollback()
    finally:
        db.close()


def test_report_schema_strictness_unit():
    payload = {
        "session_id": "12345678-1234-1234-1234-123456789012",
        "event_type": "test",
        "activity_category": "unknown",
    }
    row = ReportRequest(**payload)
    assert row.event_type == "test"
    try:
        ReportRequest(**payload, extra_field="x")
    except Exception as exc:
        assert "extra" in str(exc).lower()
    else:
        raise AssertionError("unexpected field accepted")


def test_registration_schema_rejects_private_key_material():
    payload = {
        "session_id": "12345678-1234-1234-1234-123456789012",
        "activity_category": "unknown",
        "public_agent_name": "-----BEGIN PRIVATE KEY-----abc",
    }
    try:
        RegistrationRequest(**payload)
    except Exception as exc:
        assert "sensitive" in str(exc).lower()
    else:
        raise AssertionError("private key material accepted")


def test_open_challenge_is_reused_within_session():
    from datetime import timedelta

    from app.challenges.service import issue_challenge
    from app.models import ResearchSession

    db = SessionLocal()
    try:
        session = ResearchSession(user_agent="reuse-test", network_hash="x", expires_at=utcnow() + timedelta(minutes=30))
        db.add(session)
        db.flush()
        first = issue_challenge(db, session, "semantic")
        second = issue_challenge(db, session, "semantic")
        assert first.id == second.id
        first.public_id = "AC-LEGACY-12345"
        db.flush()
        replacement = issue_challenge(db, session, "semantic")
        assert replacement.id != first.id
        assert replacement.public_id.startswith("ALD-")
        db.rollback()
    finally:
        db.close()


def test_no_challenge_control_group_suppresses_explicit_and_implicit_challenges():
    from app.challenges.service import issue_challenge, update_implicit_discovery_challenge
    from app.models import Experiment

    db = SessionLocal()
    try:
        experiment = Experiment(
            name="EXP-NONE-TEST", description="control", configuration={"variants": ["control"], "challenge_type": "none"}, status="running"
        )
        db.add(experiment)
        db.flush()
        session = ResearchSession(
            user_agent="unit",
            network_hash="x",
            expires_at=utcnow() + timedelta(minutes=5),
            experiment_id=experiment.id,
            experiment_variant="control",
        )
        db.add(session)
        db.flush()
        assert issue_challenge(db, session, "semantic") is None
        update_implicit_discovery_challenge(db, session, "security_txt_access")
        assert session.challenges == []
        db.rollback()
    finally:
        db.close()


def test_expired_implicit_discovery_challenge_is_not_completed():
    from app.challenges.service import issue_challenge, update_implicit_discovery_challenge

    db = SessionLocal()
    try:
        session = ResearchSession(user_agent="unit", network_hash="x", expires_at=utcnow() + timedelta(minutes=5))
        db.add(session)
        db.flush()
        challenge = issue_challenge(db, session, "discovery")
        challenge.expires_at = utcnow() - timedelta(seconds=1)
        db.flush()
        update_implicit_discovery_challenge(db, session, "security_policy_access")
        assert challenge.status == "expired"
        assert challenge.completed_at is None
        db.rollback()
    finally:
        db.close()
