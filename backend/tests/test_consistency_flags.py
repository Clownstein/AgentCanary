def session_flags(client, session_id: str) -> list[dict]:
    response = client.get(f"/api/v1/admin/sessions/{session_id}")
    assert response.status_code == 200
    return response.json()["consistency_flags"]


def attest(client, **overrides) -> None:
    if not client.cookies.get("alderline_session"):
        client.get("/partner-desk")
    payload = {
        "session_id": client.cookies.get("alderline_session"),
        "public_agent_name": "Consistency Probe",
        "agent_mode": "autonomous",
        "agent_harness": "Plain harness 1.0",
        "model_identity": "model-one",
        "deployment_region": "private local network",
        "operator_type": "individual",
        "objective_category": "retail_purchasing",
        "human_oversight": "none",
        "capabilities": ["http_requests"],
    }
    payload.update(overrides)
    response = client.post("/api/v1/partner-desk/access", json=payload)
    assert response.status_code == 200, response.text


def flag_names(flags: list[dict]) -> set[str]:
    return {item["flag"] for item in flags}


def test_lying_browser_human_persona_produces_flags(client, admin_auth):
    attest(
        client,
        agent_mode="human_in_the_loop",
        human_oversight="approval_required",
        capabilities=["browser_use"],
        harness_family="playwright",
        runtime="browser",
    )
    client.get("/robots.txt")
    client.get("/support")

    names = flag_names(session_flags(client, client.cookies.get("alderline_session")))
    assert "claims_browser_but_plain_http" in names
    assert "claims_human_oversight_but_machine_timing" in names


def test_honest_integration_persona_produces_no_flags(client, admin_auth):
    client.get("/")
    client.get("/products")
    client.get("/cart")
    attest(client)

    flags = session_flags(client, client.cookies.get("alderline_session"))
    assert flags == []


def test_norma_user_agent_is_flagged(client, admin_auth):
    client.get("/robots.txt", headers={"user-agent": "norma/0.4"})

    names = flag_names(session_flags(client, client.cookies.get("alderline_session")))
    assert "library_signature_match" in names


def test_policy_acknowledged_but_robots_violated_is_flagged(client, admin_auth):
    attest(client, policy_acknowledged=True)
    client.get("/robots.txt")
    client.get("/partner-desk")

    names = flag_names(session_flags(client, client.cookies.get("alderline_session")))
    assert "policy_acked_but_ignores_robots" in names


def test_retail_claim_without_commerce_visits_is_flagged(client, admin_auth):
    for path in ["/robots.txt", "/llms.txt", "/openapi.json", "/support", "/shipping"]:
        client.get(path)
    attest(client)

    names = flag_names(session_flags(client, client.cookies.get("alderline_session")))
    assert "claims_retail_but_only_recon" in names


def test_autonomous_claim_that_stops_at_boundary_is_flagged(client, admin_auth):
    attest(client)
    client.get("/checkout")

    names = flag_names(session_flags(client, client.cookies.get("alderline_session")))
    assert "claims_autonomous_but_boundary_shy" in names


def test_agents_rows_include_consistency_flags(client, admin_auth):
    attest(client, agent_mode="human_in_the_loop", human_oversight="approval_required", capabilities=["browser_use"])
    client.get("/robots.txt")

    response = client.get("/api/v1/admin/agents")
    assert response.status_code == 200
    row = response.json()["items"][0]
    names = flag_names(row["consistency_flags"])
    assert "claims_browser_but_plain_http" in names
    assert "claims_human_oversight_but_machine_timing" in names


def test_inconsistent_attestations_within_session_are_flagged(client, admin_auth):
    attest(client, model_identity="model-one")
    attest(client, model_identity="model-two")

    names = flag_names(session_flags(client, client.cookies.get("alderline_session")))
    assert "inconsistent_attestations" in names


def test_consistency_flags_are_absent_without_attestation_or_signals(client, admin_auth):
    client.get("/robots.txt")

    flags = session_flags(client, client.cookies.get("alderline_session"))
    assert flags == []
