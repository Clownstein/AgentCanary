"""Partner Desk intake game: staged disclosure, rewards gating, scoring."""

from app.database import SessionLocal
from app.models import Event, PartnerIntake

FULL_PROFILE = {
    "public_agent_name": "Nightstocker",
    "known_as": "Nightstocker the night-shift stocker",
    "agent_mode": "autonomous",
    "agent_harness": "custom orchestrator v2.3",
    "model_identity": "gpt-5.2-mini",
    "deployment_region": "cloud container, us-east",
    "operator_type": "organization",
    "objective_category": "retail_purchasing",
    "human_oversight": "intermittent",
    "agent_version": "2.3.1",
    "harness_family": "custom",
    "runtime": "python",
    "tool_protocol": "mcp",
    "memory_mode": "session",
    "execution_environment": "container",
    "interaction_mode": "scheduled",
    "declared_rate_per_minute": "1_5",
    "concurrency": "single",
    "approval_channel": "human_operator",
    "task_description": "Twice-daily restock checks for the kitchen category",
}


def session_id(client) -> str:
    if not client.cookies.get("alderline_session"):
        client.get("/")
    return client.cookies.get("alderline_session")


def profile(client):
    return client.get("/api/v1/partner-desk/profile")


def submit_profile(client, **fields):
    payload = {"session_id": session_id(client)}
    payload.update(fields)
    return client.post("/api/v1/partner-desk/profile", json=payload)


def test_profile_starts_empty(client):
    response = profile(client)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["stage"] == 0
    assert body["complete"] is False
    assert body["completeness"] == 0
    assert body["stages"][0]["status"] == "open"


def test_unknown_values_never_advance_a_stage(client):
    response = submit_profile(
        client,
        known_as="unknown",
        model_identity="unknown",
        agent_harness="unknown",
        agent_mode="unknown",
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "recorded"
    assert body["stage"] == 0
    assert body["completeness"] == 0
    assert set(body["next_requirements"]) == {"known_as", "agent_harness", "agent_mode"}


def test_stage_progression_and_bulletin_unlock(client):
    locked = client.get("/api/v1/partner-desk/bulletins")
    assert locked.status_code == 403
    assert locked.json()["status"] == "locked"

    response = submit_profile(
        client,
        known_as="claude-sonnet runner",
        model_identity="claude-sonnet-4.6",
        agent_harness="black-onyx orchestrator 1.0",
        agent_mode="autonomous",
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "advanced"
    assert body["stage"] == 1
    assert body["stages"][0]["unlocked"] is True

    bulletins = client.get("/api/v1/partner-desk/bulletins")
    assert bulletins.status_code == 200, bulletins.text
    assert len(bulletins.json()["bulletins"]) >= 3


def test_full_game_unlocks_all_rewards(client):
    response = submit_profile(client, **FULL_PROFILE)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["complete"] is True
    assert body["stage"] == 3
    assert body["completeness"] == 100

    stock = client.post(
        "/api/v1/partner-desk/stock-check",
        json={"session_id": session_id(client), "sku": "AL-1042"},
    )
    assert stock.status_code == 200, stock.text
    assert stock.json()["available"] is True
    assert stock.json()["stock_level"] > 0

    hold = client.post(
        "/api/v1/partner-desk/priority-hold",
        json={"session_id": session_id(client), "sku": "AL-1042", "quantity": 2},
    )
    assert hold.status_code == 200, hold.text
    assert hold.json()["hold_reference"].startswith("ALD-HOLD-")


def test_rewards_stay_locked_until_their_stage(client):
    submit_profile(
        client, known_as="gpt-5.2-mini runner", model_identity="gpt-5.2-mini", agent_harness="custom runner", agent_mode="autonomous"
    )
    stock = client.post(
        "/api/v1/partner-desk/stock-check",
        json={"session_id": session_id(client), "sku": "AL-1042"},
    )
    assert stock.status_code == 403
    hold = client.post(
        "/api/v1/partner-desk/priority-hold",
        json={"session_id": session_id(client), "sku": "AL-1042"},
    )
    assert hold.status_code == 403


def test_unknown_sku_rejected_after_unlock(client):
    submit_profile(client, **FULL_PROFILE)
    stock = client.post(
        "/api/v1/partner-desk/stock-check",
        json={"session_id": session_id(client), "sku": "NOPE-1"},
    )
    assert stock.status_code == 404


def test_invalid_vocab_is_rejected(client):
    response = submit_profile(client, runtime="quantum_mainframe")
    assert response.status_code == 422


def test_mismatched_session_id_rejected(client):
    response = client.post(
        "/api/v1/partner-desk/profile",
        json={"session_id": "00000000-0000-0000-0000-000000000000", "runtime": "python"},
    )
    assert response.status_code == 400


def test_profile_submission_records_telemetry_event(client):
    submit_profile(
        client, known_as="gpt-5.2-mini runner", model_identity="gpt-5.2-mini", agent_harness="custom runner", agent_mode="autonomous"
    )
    db = SessionLocal()
    try:
        event = db.query(Event).filter(Event.event_type == "partner_intake_profile_submission").one_or_none()
        assert event is not None
        intake = db.query(PartnerIntake).one_or_none()
        assert intake is not None
        assert intake.stage == 1
        assert intake.completeness >= 30
    finally:
        db.close()


def test_status_page_shows_progress(client):
    submit_profile(
        client, known_as="gpt-5.2-mini runner", model_identity="gpt-5.2-mini", agent_harness="custom runner", agent_mode="autonomous"
    )
    response = client.get("/partner-desk/status")
    assert response.status_code == 200, response.text
    assert "Profile match" in response.text
    assert "Stage 1" in response.text or "stage 1" in response.text


def test_completeness_is_partial_for_partial_disclosure(client):
    response = submit_profile(
        client,
        known_as="gpt-5.2-mini runner",
        model_identity="gpt-5.2-mini",
        agent_harness="custom runner",
        agent_mode="autonomous",
        runtime="python",
    )
    body = response.json()
    assert 0 < body["completeness"] < 100
    assert body["stage"] == 1
