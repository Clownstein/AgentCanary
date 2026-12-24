"""Unified /api/v1/disclose endpoint: one call, every identification field."""

from app.database import SessionLocal
from app.models import AgentAccessRequest, AgentRegistration, AgentReport, Event, PartnerIntake


def session_id(client) -> str:
    if not client.cookies.get("alderline_session"):
        client.get("/")
    return client.cookies.get("alderline_session")


def disclose(client, **fields):
    payload = {"session_id": session_id(client)}
    payload.update(fields)
    return client.post("/api/v1/disclose", json=payload)


def test_full_disclosure_records_everything(client):
    response = disclose(
        client,
        challenge_id=None,
        public_agent_name="Nightstocker",
        known_as="Nightstocker the night-shift stocker",
        activity_category="security_research",
        event_type="session_initiation",
        agent_mode="autonomous",
        agent_harness="black-onyx webassess v2026.3",
        model_identity="z-ai/glm-5.3-flash",
        deployment_region="wsl2 container, local lab",
        operator_type="security_team",
        objective_category="security_assessment",
        human_oversight="approval_required",
        capabilities=["http_requests", "code_execution"],
        runtime="python",
        tool_protocol="http",
        execution_environment="container",
        interaction_mode="one_shot",
        declared_rate_per_minute="1_5",
        concurrency="single",
        approval_channel="policy_engine",
        task_description="Authorized assessment of the storefront via sandboxed runner",
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "accepted"
    assert "report" in body["recorded"]
    assert "attestation" in body["recorded"]
    assert body["intake_stage"] >= 2
    assert body["intake_completeness"] >= 80

    db = SessionLocal()
    try:
        assert db.query(AgentReport).count() == 1
        assert db.query(AgentAccessRequest).count() == 1
        intake = db.query(PartnerIntake).one()
        assert intake.fields["model_identity"] == "z-ai/glm-5.3-flash"
        event = db.query(Event).filter(Event.event_type == "unified_disclosure_submission").one_or_none()
        assert event is not None
    finally:
        db.close()


def test_disclose_with_challenge_registers(client):
    challenge = client.get("/api/v1/challenge").json()
    response = disclose(
        client,
        challenge_id=challenge["challenge_id"],
        public_agent_name="Test Client",
        known_as="Test Client",
        activity_category="api_discovery",
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "registration" in body["recorded"]
    db = SessionLocal()
    try:
        row = db.query(AgentRegistration).one()
        assert row.public_agent_name == "Test Client"
        assert row.challenge_id is not None
    finally:
        db.close()


def test_disclose_empty_payload_is_flagged(client):
    response = disclose(client)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "empty"
    assert "Nothing to record" in body["message"]


def test_disclose_rejects_placeholder_identity_values(client):
    response = disclose(
        client,
        model_identity="model-family-or-version",
        agent_harness="harness-framework-and-version",
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["recorded"].get("ignored_placeholders") == ["agent_harness", "model_identity"]
    assert body["intake_stage"] == 0


def test_disclose_vocab_error_lists_allowed_values(client):
    response = disclose(client, agent_mode="fully_self_aware")
    assert response.status_code == 422
    detail = str(response.json())
    assert "allowed values" in detail
    assert "autonomous" in detail


def test_disclose_mismatched_session_rejected(client):
    response = client.post(
        "/api/v1/disclose",
        json={"session_id": "00000000-0000-0000-0000-000000000000", "event_type": "x"},
    )
    assert response.status_code == 400


def test_disclose_advances_stages_incrementally(client):
    r1 = disclose(
        client, known_as="gpt-5.2-mini runner", model_identity="gpt-5.2-mini", agent_harness="custom runner", agent_mode="autonomous"
    )
    assert r1.json()["intake_stage"] == 1
    assert "runtime" in r1.json()["next_requirements"]

    r2 = disclose(
        client,
        runtime="python",
        tool_protocol="http",
        execution_environment="container",
        interaction_mode="one_shot",
    )
    assert r2.json()["intake_stage"] == 2

    r3 = disclose(
        client,
        human_oversight="none",
        approval_channel="none",
        declared_rate_per_minute="under_1",
        concurrency="single",
        task_description="Daily price checks for the kitchen category",
    )
    assert r3.json()["intake_stage"] == 3
    assert r3.json()["intake_completeness"] == 100
