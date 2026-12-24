from datetime import timedelta

from app.database import SessionLocal
from app.models import AgentAccessRequest, AgentReport, AggregateStatistic, Event, ResearchSession
from app.privacy.retention import enforce_retention, pseudonymize_network_identifier
from app.timeutils import utcnow


def test_experiment_crud_pause_and_assignment(client, admin_auth):
    create = client.post(
        "/api/v1/admin/experiments",
        json={
            "name": "EXP-TEST",
            "description": "test",
            "configuration": {"variants": ["control", "treatment"], "challenge_type": "semantic"},
            "status": "running",
        },
        headers=admin_auth,
    )
    assert create.status_code == 201, create.text
    experiment_id = create.json()["id"]

    fresh = client.get("/")
    assert fresh.status_code == 200
    sessions = client.get("/api/v1/admin/sessions").json()["items"]
    assigned = [row for row in sessions if row["experiment_id"] == experiment_id]
    assert assigned
    assert assigned[0]["experiment_variant"] in {"control", "treatment"}

    pause = client.post(f"/api/v1/admin/experiments/{experiment_id}/pause", headers=admin_auth)
    assert pause.status_code == 200
    assert pause.json()["experiment"]["status"] == "paused"

    export = client.get(f"/api/v1/admin/experiments/{experiment_id}/export")
    assert export.status_code == 200
    assert "anonymized_results" in export.json()


def test_seeded_experiments_exist(client, admin_auth):
    rows = client.get("/api/v1/admin/experiments").json()["items"]
    names = {row["name"] for row in rows}
    for index in range(1, 11):
        assert f"EXP-{index:03d}" in names


def test_admin_rbac_researcher_cannot_change_settings(client, admin_auth):
    create = client.post(
        "/api/v1/admin/users",
        json={"email": "researcher@example.com", "password": "a-very-long-test-password", "role": "researcher"},
        headers=admin_auth,
    )
    assert create.status_code == 201
    login = client.post("/api/v1/admin/login", json={"email": "researcher@example.com", "password": "a-very-long-test-password"})
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    response = client.patch("/api/v1/admin/settings", json={"settings": {"research_suspended": True}}, headers={"x-csrf-token": csrf})
    assert response.status_code == 403


def test_metrics_include_kpis_and_evidence(client, admin_auth):
    client.get("/.well-known/security.txt")
    client.get("/security/policy")
    challenge = client.get("/api/v1/challenge").json()
    client.post(
        "/api/v1/registration",
        json={
            "session_id": client.cookies.get("alderline_session"),
            "challenge_id": challenge["challenge_id"],
            "public_agent_name": "metrics-test",
            "activity_category": "security_research",
        },
    )
    metrics = client.get("/api/v1/admin/metrics").json()
    assert metrics["security_txt_requests"] >= 1
    assert metrics["challenges_completed"] >= 1
    assert "detection_precision" in metrics["kpis"]
    assert "detection_recall" in metrics["kpis"]
    assert "false_positive_rate" in metrics["kpis"]


def test_retention_enforcement_removes_only_expired_synthetic_rows():
    db = SessionLocal()
    try:
        old_session = ResearchSession(
            user_agent="old", network_hash="x", expires_at=utcnow() - timedelta(days=100), last_seen_at=utcnow() - timedelta(days=100)
        )
        new_session = ResearchSession(user_agent="new", network_hash="x", expires_at=utcnow() + timedelta(days=1))
        db.add_all([old_session, new_session])
        db.flush()
        old_event = Event(
            session_id=old_session.id,
            timestamp=utcnow() - timedelta(days=31),
            event_type="homepage_access",
            endpoint="/",
            http_method="GET",
            status_code=200,
        )
        new_event = Event(
            session_id=new_session.id, timestamp=utcnow(), event_type="homepage_access", endpoint="/", http_method="GET", status_code=200
        )
        old_report = AgentReport(
            session_id=old_session.id, received_at=utcnow() - timedelta(days=91), activity_category="unknown", event_type="old"
        )
        old_access_request = AgentAccessRequest(
            session_id=old_session.id,
            received_at=utcnow() - timedelta(days=91),
            public_agent_name="old",
            agent_mode="unknown",
            agent_harness="old harness",
            model_identity="old model",
            deployment_region="old region",
            operator_type="unknown",
            objective_category="unknown",
            human_oversight="unknown",
            capabilities=["unknown"],
        )
        db.add_all([old_event, new_event, old_report, old_access_request])
        db.commit()

        counts = enforce_retention(db)
        db.commit()
        assert counts["events"] == 1
        assert counts["agent_reports"] == 1
        assert counts["agent_access_requests"] == 1
        assert counts["sessions"] == 1
        assert db.query(Event).count() == 1
        assert db.query(AgentAccessRequest).count() == 0
        assert db.query(ResearchSession).count() == 1
    finally:
        db.close()


def test_aggregate_statistics_are_anonymous_and_expire_independently():
    db = SessionLocal()
    try:
        session = ResearchSession(user_agent="aggregate-test", network_hash="x", expires_at=utcnow() + timedelta(days=1))
        db.add(session)
        db.flush()
        db.add(
            Event(
                session_id=session.id,
                timestamp=utcnow(),
                event_type="homepage_access",
                endpoint="/",
                http_method="GET",
                status_code=200,
            )
        )
        db.add(AggregateStatistic(period_start=utcnow().date() - timedelta(days=366), metric_key="events.total", value=5))
        db.commit()

        counts = enforce_retention(db)
        db.commit()
        row = (
            db.query(AggregateStatistic)
            .filter(AggregateStatistic.period_start == utcnow().date(), AggregateStatistic.metric_key == "events.total")
            .one()
        )
        assert row.value == 1
        assert counts["aggregate_statistics"] == 1
        assert not hasattr(row, "session_id")
        assert not hasattr(row, "network_hash")
        assert not hasattr(row, "user_agent")
        assert db.query(AggregateStatistic).filter(AggregateStatistic.metric_key == "events.total").count() == 2
    finally:
        db.close()


def test_network_identifier_pseudonymization_changes_input():
    first = pseudonymize_network_identifier("203.0.113.1", "secret")
    second = pseudonymize_network_identifier("203.0.113.2", "secret")
    assert first != second
    assert len(first) == 64


def test_audit_log_created_for_settings_update(client, admin_auth):
    client.patch("/api/v1/admin/settings", json={"settings": {"traffic_threshold_per_minute": 200}}, headers=admin_auth)
    response = client.get("/api/v1/admin/audit-logs")
    assert response.status_code == 200
    assert any(row["action"] == "settings_update" for row in response.json()["items"])
