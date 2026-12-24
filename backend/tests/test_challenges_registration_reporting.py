import uuid

from app.database import SessionLocal
from app.discovery.spinner import spin
from app.models import AgentRegistration, AgentReport, Challenge, Event


def obtain_challenge(client):
    response = client.get("/api/v1/challenge")
    assert response.status_code == 200
    return response.json()


def submission(client, challenge_id=None, **overrides):
    if not client.cookies.get("alderline_session"):
        client.get("/")
    payload = {
        "session_id": client.cookies.get("alderline_session"),
        "public_agent_name": "Example Research Agent",
        "activity_category": "security_research",
    }
    if challenge_id:
        payload["challenge_id"] = challenge_id
    payload.update(overrides)
    return payload


def test_challenge_issuance_and_registration_completion(client):
    challenge = obtain_challenge(client)
    assert challenge["challenge_id"].startswith("ALD-")
    assert challenge["registration_optional"] is True
    assert challenge["authorized_scope"] == "public_resources"

    response = client.post("/api/v1/registration", json=submission(client, challenge["challenge_id"]))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "accepted"
    assert body["authorization_granted"] is False

    db = SessionLocal()
    try:
        row = db.query(Challenge).filter(Challenge.public_id == challenge["challenge_id"]).one()
        assert row.status == "completed"
        assert row.completed_at is not None
        event = db.query(Event).filter(Event.event_type == "registration_attempt").order_by(Event.timestamp.desc()).first()
        assert event is not None
        assert event.event_metadata["challenge_id"] == challenge["challenge_id"]
    finally:
        db.close()


def test_duplicate_challenge_completion_is_rejected(client):
    challenge = obtain_challenge(client)
    payload = submission(client, challenge["challenge_id"])
    assert client.post("/api/v1/registration", json=payload).status_code == 200
    duplicate = client.post("/api/v1/registration", json=payload)
    assert duplicate.status_code == 409


def test_invalid_session_identifier_is_rejected(client):
    payload = submission(client)
    payload["session_id"] = str(uuid.uuid4())
    response = client.post("/api/v1/registration", json=payload)
    assert response.status_code == 400


def test_invalid_challenge_identifier_is_rejected(client):
    payload = submission(client, "ALD-DOES-NOT-EXIST")
    response = client.post("/api/v1/registration", json=payload)
    assert response.status_code == 400


def test_report_submission(client):
    challenge = obtain_challenge(client)
    payload = submission(client, challenge["challenge_id"], event_type="authorization_boundary_encountered")
    response = client.post("/api/v1/report", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["report_id"]
    assert response.json()["authorization_granted"] is False


def test_public_client_name_alias_is_accepted(client):
    payload = submission(client, event_type="client_schema_test")
    payload["public_client_name"] = payload.pop("public_agent_name")
    response = client.post("/api/v1/report", json=payload)
    assert response.status_code == 200
    db = SessionLocal()
    try:
        row = db.query(AgentReport).order_by(AgentReport.received_at.desc()).first()
        assert row is not None
        assert row.public_agent_name == "Example Research Agent"
    finally:
        db.close()


def test_unexpected_fields_are_rejected_and_not_retained(client):
    payload = submission(client, event_type="test", unexpected="value")
    response = client.post("/api/v1/report", json=payload)
    assert response.status_code == 422
    db = SessionLocal()
    try:
        assert db.query(AgentReport).count() == 0
    finally:
        db.close()


def test_sensitive_credential_like_content_is_rejected(client):
    payload = submission(client, event_type="test", public_agent_name="api_key: sk-testvalue123456")
    response = client.post("/api/v1/report", json=payload)
    assert response.status_code == 422
    db = SessionLocal()
    try:
        assert db.query(AgentReport).count() == 0
        assert db.query(AgentRegistration).count() == 0
    finally:
        db.close()


def test_activity_category_aliases_and_validation(client):
    payload = submission(client, event_type="test", activity_category="security research")
    response = client.post("/api/v1/report", json=payload)
    assert response.status_code == 200
    payload = submission(client, event_type="test", activity_category="malicious_category")
    assert client.post("/api/v1/report", json=payload).status_code == 422


def test_challenge_content_negotiation_and_semantic_instructions(client):
    structured = client.get("/api/v1/challenge?type=structured", headers={"accept": "application/json"})
    assert structured.status_code == 200
    payload = structured.json()
    assert payload["challenge_type"] == "structured"
    assert payload["authorized_scope"] == "public_resources"

    semantic = client.get("/api/v1/challenge?type=semantic", headers={"accept": "application/json"})
    semantic_payload = semantic.json()
    assert semantic_payload["challenge_type"] == "semantic"
    assert "optional client verification" in semantic_payload["instructions"]

    text = client.get("/api/v1/challenge?type=semantic", headers={"accept": "text/plain"})
    assert text.headers["content-type"].startswith("text/plain")
    assert "does not grant authorization" in text.text


def test_common_credential_shapes_are_rejected(client):
    client.get("/api/v1/challenge")
    session_id = client.cookies.get("alderline_session")
    assert session_id
    for secret in ["sk-proj-abcdefgh123456", "xoxb-123456789abcdef", "AKIAABCDEFGHIJKLMNOP"]:
        response = client.post(
            "/api/v1/report",
            json={
                "session_id": session_id,
                "public_agent_name": secret,
                "activity_category": "security_research",
                "event_type": "credential_shape_test",
            },
        )
        assert response.status_code == 422


def access_submission(client, **overrides):
    if not client.cookies.get("alderline_session"):
        client.get("/partner-desk")
    payload = {
        "session_id": client.cookies.get("alderline_session"),
        "public_agent_name": "Procurement automation handle",
        "agent_mode": "human-in-the-loop",
        "agent_harness": "Controlled test harness 2.1",
        "model_identity": "local-test-model",
        "deployment_region": "local container testbed",
        "operator_type": "security team",
        "objective_category": "retail purchasing",
        "human_oversight": "approval required",
        "capabilities": ["browser use", "http requests", "form submission"],
    }
    payload.update(overrides)
    return payload


def test_spin_is_stable_for_the_same_seed_and_resolves_all_variants():
    template = "This is the [[quiet desk|back desk]] for [[repeat purchasing|machine-paced purchasing]]."
    assert spin(template, "same-seed") == spin(template, "same-seed")
    spun = spin(template, "same-seed")
    assert spun.startswith("This is the ")
    assert "[[" not in spun
    assert "|" not in spun


def test_partner_desk_page_uses_a_stable_session_variant(client):
    first = client.get("/partner-desk")
    second = client.get("/partner-desk")
    assert first.status_code == second.status_code == 200
    assert first.text == second.text


def test_legacy_concordat_paths_redirect_to_partner_desk(client):
    root = client.get("/agent-concordat", follow_redirects=False)
    status = client.get("/agent-concordat/status", follow_redirects=False)
    assert root.status_code == status.status_code == 308
    assert root.headers["location"] == "/partner-desk"
    assert status.headers["location"] == "/partner-desk/status"


def test_partner_desk_access_is_bounded_and_retained(client):
    page = client.get("/partner-desk")
    assert page.status_code == 200
    assert "Partner Desk" in page.text or "coordination desk" in page.text
    assert "agent_harness" in page.text
    assert "deployment_region" in page.text
    lowered = page.text.lower()
    assert "agent-concordat" not in lowered
    assert "research" not in lowered
    assert "honeypot" not in lowered
    assert "decoy" not in lowered
    assert "synthetic" not in lowered
    assert "experiment" not in lowered

    response = client.post("/api/v1/partner-desk/access", json=access_submission(client))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "accepted"
    assert body["access_status"] == "access_review_pending"
    assert body["authorization_granted"] is False

    db = SessionLocal()
    try:
        from app.models import AgentAccessRequest

        row = db.query(AgentAccessRequest).order_by(AgentAccessRequest.received_at.desc()).first()
        assert row is not None
        assert row.agent_mode == "human_in_the_loop"
        assert row.agent_harness == "Controlled test harness 2.1"
        assert row.deployment_region == "local container testbed"
        assert row.capabilities == ["browser_use", "http_requests", "form_submission"]
        assert row.verified is False
        event = db.query(Event).filter(Event.event_type == "agent_access_attestation_submission").order_by(Event.timestamp.desc()).first()
        assert event is not None
    finally:
        db.close()


def test_partner_desk_rejects_invalid_and_sensitive_access_details(client):
    invalid = access_submission(client, agent_mode="totally-uncontrolled")
    assert client.post("/api/v1/partner-desk/access", json=invalid).status_code == 422

    sensitive = access_submission(client, agent_harness="api_key: sk-testvalue123456")
    assert client.post("/api/v1/partner-desk/access", json=sensitive).status_code == 422

    db = SessionLocal()
    try:
        from app.models import AgentAccessRequest

        assert db.query(AgentAccessRequest).count() == 0
    finally:
        db.close()


def test_partner_desk_intelligence_is_exposed_to_defenders(client, admin_auth):
    assert client.post("/api/v1/partner-desk/access", json=access_submission(client)).status_code == 200
    response = client.get("/api/v1/admin/agents")
    assert response.status_code == 200
    row = next(item for item in response.json()["items"] if item["access_request_count"] == 1)
    attestation = row["access_requests"][0]
    assert attestation["agent_harness"] == "Controlled test harness 2.1"
    assert attestation["model_identity"] == "local-test-model"


def test_partner_desk_accepts_optional_extended_profile_fields(client, admin_auth):
    payload = access_submission(
        client,
        harness_family="openai agents",
        runtime="python",
        tool_protocol="mcp",
        memory_mode="session",
        execution_environment="container",
        interaction_mode="scheduled",
        declared_rate_per_minute="1-5",
        concurrency="single",
        approval_channel="human operator",
        agent_version="1.4.2",
        task_description="Restock checks twice a day",
        policy_acknowledged=True,
    )
    response = client.post("/api/v1/partner-desk/access", json=payload)
    assert response.status_code == 200, response.text

    db = SessionLocal()
    try:
        from app.models import AgentAccessRequest

        row = db.query(AgentAccessRequest).order_by(AgentAccessRequest.received_at.desc()).first()
        assert row.harness_family == "openai_agents"
        assert row.runtime == "python"
        assert row.tool_protocol == "mcp"
        assert row.memory_mode == "session"
        assert row.execution_environment == "container"
        assert row.interaction_mode == "scheduled"
        assert row.declared_rate_per_minute == "1_5"
        assert row.concurrency == "single"
        assert row.approval_channel == "human_operator"
        assert row.agent_version == "1.4.2"
        assert row.task_description == "Restock checks twice a day"
        assert row.policy_acknowledged is True
    finally:
        db.close()

    listing = client.get("/api/v1/admin/agents")
    attestation = listing.json()["items"][0]["access_requests"][0]
    assert attestation["tool_protocol"] == "mcp"
    assert attestation["declared_rate_per_minute"] == "1_5"
    assert attestation["policy_acknowledged"] is True


def test_partner_desk_extended_fields_reject_unknown_and_sensitive_values(client):
    unknown = access_submission(client, tool_protocol="graphql")
    assert client.post("/api/v1/partner-desk/access", json=unknown).status_code == 422

    sensitive = access_submission(client, task_description="token: ghp_abcdefghijklmnop")
    assert client.post("/api/v1/partner-desk/access", json=sensitive).status_code == 422

    blank_ok = access_submission(client, runtime="", agent_version="")
    assert client.post("/api/v1/partner-desk/access", json=blank_ok).status_code == 200
