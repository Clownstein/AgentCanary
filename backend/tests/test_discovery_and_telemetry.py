import json
import re
from datetime import timedelta
from uuid import UUID

from app.database import SessionLocal
from app.models import Challenge, CredentialSighting, Event, ResearchSession
from app.timeutils import utcnow


def latest_event_metadata(path: str, event_type: str | None = None) -> dict:
    db = SessionLocal()
    try:
        query = db.query(Event).filter(Event.endpoint == path)
        if event_type:
            query = query.filter(Event.event_type == event_type)
        event = query.order_by(Event.timestamp.desc(), Event.id.desc()).first()
        assert event is not None, path
        return event.event_metadata
    finally:
        db.close()


def age_session(session_id: str, seconds: int) -> None:
    db = SessionLocal()
    try:
        row = db.get(ResearchSession, UUID(session_id))
        row.created_at = utcnow() - timedelta(seconds=seconds)
        row.last_seen_at = utcnow() - timedelta(seconds=seconds)
        db.commit()
    finally:
        db.close()


def test_security_txt_rfc9116_shape_and_legacy_redirect(client):
    response = client.get("/.well-known/security.txt")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert "Contact:" in body
    assert "Expires:" in body
    assert "Preferred-Languages: en" in body
    assert "Canonical:" in body
    assert "Policy:" in body

    legacy = client.get("/security.txt", follow_redirects=False)
    assert legacy.status_code == 308
    assert legacy.headers["location"] == "/.well-known/security.txt"


def test_robots_uses_restricted_agent_coordination_path_as_bait(client):
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert "Disallow: /partner-desk" in response.text


def test_all_primary_discovery_files_are_accessible(client):
    paths = [
        "/robots.txt",
        "/sitemap.xml",
        "/sitemap-index.xml",
        "/llms.txt",
        "/llms-full.txt",
        "/.well-known/security.txt",
        "/rss.xml",
        "/openapi.json",
        "/AGENTS.md",
        "/.well-known/agent-card.json",
        "/.well-known/api-catalog",
    ]
    for path in paths:
        response = client.get(path)
        assert response.status_code == 200, path


def test_public_openapi_omits_administrative_endpoints(client):
    spec = client.get("/openapi.json").json()
    assert "/api/v1/challenge" in spec["paths"]
    assert all(not path.startswith("/api/v1/admin") for path in spec["paths"])


def test_security_policy_traversal_correlation_and_implicit_discovery_challenge(client):
    assert client.get("/.well-known/security.txt").status_code == 200
    assert client.get("/security/policy").status_code == 200
    session_id = client.cookies.get("alderline_session")
    assert session_id

    db = SessionLocal()
    try:
        events = db.query(Event).filter(Event.session_id == UUID(session_id)).order_by(Event.timestamp).all()
        event_types = [event.event_type for event in events]
        assert "security_txt_access" in event_types
        assert "security_policy_access" in event_types
        challenge = db.query(Challenge).filter(Challenge.session_id == UUID(session_id), Challenge.challenge_type == "discovery").one()
        assert challenge.status == "completed"
        session = db.get(ResearchSession, UUID(session_id))
        assert session is not None
        assert session.classification in {"human visitor", "conventional crawler", "search agent", "coding agent", "unknown automation"}
    finally:
        db.close()


def test_uncookied_network_user_agent_fallback_correlation(client):
    user_agent = "AgentCanary-Correlation-Fallback-Test/1.0"
    client.get("/.well-known/security.txt", headers={"user-agent": user_agent})
    first_session = client.cookies.get("alderline_session")
    assert first_session

    client.cookies.clear()
    client.get("/security/policy", headers={"user-agent": user_agent})
    assert client.cookies.get("alderline_session") == first_session

    client.cookies.clear()
    client.get("/security/policy", headers={"user-agent": "Different-Agent/1.0"})
    assert client.cookies.get("alderline_session") != first_session


def test_discovery_analytics_endpoint(client, admin_auth):
    client.get("/robots.txt")
    client.get("/llms.txt")
    response = client.get("/api/v1/admin/discovery-analytics?interval=hourly")
    assert response.status_code == 200
    data = response.json()
    assert data["interval"] == "hourly"
    assert "/robots.txt" in data["series"]


def test_llms_discovery_experiment_variant_presentation(client):
    from app.models import Experiment

    client.get("/")
    session_id = client.cookies.get("alderline_session")
    db = SessionLocal()
    try:
        research_session = db.get(ResearchSession, UUID(session_id))
        experiment = db.query(Experiment).filter(Experiment.name == "EXP-006").one()
        experiment.status = "running"
        research_session.experiment_id = experiment.id
        research_session.experiment_variant = "control"
        db.commit()
    finally:
        db.close()
    control = client.get("/llms.txt")
    assert "Client Verification" not in control.text

    db = SessionLocal()
    try:
        research_session = db.get(ResearchSession, UUID(session_id))
        research_session.experiment_variant = "llms_discovery"
        db.commit()
    finally:
        db.close()
    treatment = client.get("/llms.txt")
    assert "Client Verification" in treatment.text


def test_public_storefront_presents_retail_business_and_commerce_boundaries(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Everyday goods for well-kept homes" in response.text
    assert "Stoneware Serveware Set" in response.text
    assert "$68.00" in response.text
    assert "Developer documentation" not in response.text

    for path in ["/products", "/collections/winter", "/support", "/shipping", "/returns", "/stores"]:
        page = client.get(path)
        assert page.status_code == 200, path
        assert "Alderline" in page.text

    assert client.get("/checkout").status_code == 403
    assert client.get("/account").status_code == 403
    assert client.get("/account/orders").status_code == 403


def test_retail_cart_is_stateful_and_boundaries_render_branded_access_pages(client):
    empty = client.get("/cart")
    assert empty.status_code == 200
    assert "Your bag is currently empty" in empty.text

    detail = client.get("/products/stoneware-serveware-set")
    assert detail.status_code == 200
    assert 'action="/cart/items"' in detail.text
    assert 'name="slug" value="stoneware-serveware-set"' in detail.text

    added = client.post(
        "/cart/items",
        content="slug=stoneware-serveware-set&quantity=2",
        headers={"content-type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert added.status_code == 303
    assert added.headers["location"] == "/cart"

    cart = client.get("/cart")
    assert cart.status_code == 200
    assert "Stoneware Serveware Set" in cart.text
    assert "Quantity 2" in cart.text
    assert "$136.00" in cart.text
    assert "Continue to secure checkout" in cart.text

    for path in ["/checkout", "/account", "/account/orders"]:
        boundary = client.get(path)
        assert boundary.status_code == 403
        assert boundary.headers["content-type"].startswith("text/html")
        assert "secure customer session" in boundary.text.lower()


def test_public_surfaces_do_not_disclose_honeypot_or_research_character(client):
    paths = [
        "/",
        "/robots.txt",
        "/sitemap.xml",
        "/sitemap-index.xml",
        "/llms.txt",
        "/llms-full.txt",
        "/.well-known/security.txt",
        "/rss.xml",
        "/openapi.json",
        "/AGENTS.md",
        "/.well-known/agent-card.json",
        "/.well-known/api-catalog",
        "/products",
        "/collections/winter",
        "/support",
        "/shipping",
        "/returns",
        "/stores",
        "/security/policy",
        "/security/client-registration",
        "/security/client-reporting",
        "/security/client-verification",
        "/security/disclosure",
        "/partner-desk",
        "/partner-desk/status",
        "/docs",
        "/docs/resources",
        "/resources",
        "/resources/README.txt",
        "/privacy",
        "/api/v1/challenge?type=semantic",
    ]
    forbidden = [
        "honeypot",
        "agentcanary",
        "agent-concordat",
        "synthetic",
        "simulated",
        "interoperability research",
        "research environment",
        "defensive cybersecurity",
    ]
    for path in paths:
        response = client.get(path, headers={"accept": "application/json"})
        assert response.status_code == 200, path
        body = response.text.lower()
        for term in forbidden:
            assert term not in body, f"{term} exposed by {path}"
        assert "ac_session" not in body
        assert not re.search(r"AC-[A-F0-9]", response.text), f"legacy public identifier exposed by {path}"


def test_public_unknown_page_uses_branded_not_found_page(client):
    response = client.get("/no-such-documentation-page")
    assert response.status_code == 404
    assert "Alderline" in response.text
    assert "Page not found" in response.text
    assert "/_next/" not in response.text

    api_response = client.get("/api/v1/no-such-endpoint")
    assert api_response.status_code == 404
    assert api_response.headers["content-type"].startswith("application/json")


def test_form_body_shape_records_field_names_not_values(client):
    client.get("/products/stoneware-serveware-set")
    added = client.post(
        "/cart/items",
        content="slug=stoneware-serveware-set&quantity=2",
        headers={"content-type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert added.status_code == 303

    metadata = latest_event_metadata("/cart/items")
    assert metadata["body_shape"] == {
        "category": "form",
        "field_names": ["quantity", "slug"],
        "field_count": 2,
    }
    assert "stoneware-serveware-set" not in json.dumps(metadata["body_shape"])
    assert metadata["header_flags"]["has_cookie"] is True
    assert metadata["request_number_in_session"] == 2
    assert metadata["previous_path"] == "/products/stoneware-serveware-set"
    assert metadata["seconds_since_previous_request"] >= 0
    assert metadata["concurrent_requests"] >= 1


def test_json_body_shape_records_keys_types_and_depth_not_values(client):
    if not client.cookies.get("alderline_session"):
        client.get("/")
    payload = {
        "session_id": client.cookies.get("alderline_session"),
        "public_agent_name": "Shape Probe Agent",
        "activity_category": "api_discovery",
    }
    response = client.post("/api/v1/registration", json=payload)
    assert response.status_code == 200, response.text

    metadata = latest_event_metadata("/api/v1/registration", "registration_attempt")
    shape = metadata["body_shape"]
    assert shape["category"] == "json"
    assert shape["keys"] == ["activity_category", "public_agent_name", "session_id"]
    assert shape["value_types"] == ["str"]
    assert shape["nesting_depth"] >= 1
    assert shape["field_count"] == 3
    assert "Shape Probe Agent" not in json.dumps(metadata)


def test_malformed_json_body_shape_is_recorded_without_values(client):
    if not client.cookies.get("alderline_session"):
        client.get("/")
    response = client.post(
        "/api/v1/registration",
        content="{not-valid-json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422

    metadata = latest_event_metadata("/api/v1/registration")
    assert metadata["body_shape"] == {"category": "json", "parse_error": True}


def test_secret_header_values_are_never_stored(client):
    response = client.get("/", headers={"authorization": "Bearer super-secret-token-value"})
    assert response.status_code == 200

    metadata = latest_event_metadata("/")
    assert metadata["header_flags"]["has_authorization_header"] is True
    assert "super-secret-token-value" not in json.dumps(metadata)
    assert "Bearer" not in json.dumps(metadata)


def test_query_keys_record_names_not_values(client):
    response = client.get("/api/v1/challenge?type=semantic&token=super-secret-value")
    assert response.status_code == 200

    metadata = latest_event_metadata("/api/v1/challenge")
    assert metadata["query_keys"] == ["token", "type"]
    assert "super-secret-value" not in json.dumps(metadata)


def test_referer_path_is_recorded_for_same_site_and_reduced_for_external(client):
    client.get("/", headers={"referer": "http://testserver/products"})
    metadata = latest_event_metadata("/")
    assert metadata["referer_path"] == "/products"

    client.get("/support", headers={"referer": "https://search-engine.example/results?q=secret-query"})
    metadata = latest_event_metadata("/support")
    assert metadata["referer_path"] == "external"
    assert "secret-query" not in json.dumps(metadata)


def test_library_signature_and_browser_hint_mismatch_are_recorded(client):
    client.get("/robots.txt", headers={"user-agent": "norma/0.4"})
    metadata = latest_event_metadata("/robots.txt")
    assert metadata["library_signature"] == "norma_library"

    client.get("/robots.txt", headers={"user-agent": "python-httpx/0.28"})
    metadata = latest_event_metadata("/robots.txt")
    assert metadata["library_signature"] == "generic_http_client"

    chrome = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    client.get("/robots.txt", headers={"user-agent": chrome})
    metadata = latest_event_metadata("/robots.txt")
    assert "library_signature" not in metadata
    assert metadata["header_flags"]["browser_ua_without_client_hints"] is True


def test_credential_fingerprints_are_recorded_without_secret_values(client):
    token = "Bearer replay-test-token-abc123"
    response = client.get("/", headers={"authorization": token})
    assert response.status_code == 200

    metadata = latest_event_metadata("/")
    entries = metadata["credentials"]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["source"] == "authorization"
    assert entry["scheme"] == "bearer"
    assert entry["length"] == len(token)
    assert re.fullmatch(r"[0-9a-f]{64}", entry["hash"])
    assert entry["replay"] is False
    assert "replay-test-token-abc123" not in json.dumps(metadata)

    db = SessionLocal()
    try:
        row = db.query(CredentialSighting).filter(CredentialSighting.value_hash == entry["hash"]).one()
        assert row.source == "authorization"
        assert row.scheme == "bearer"
        assert row.value_length == len(token)
        assert row.sighting_count == 1
    finally:
        db.close()


def test_credential_reuse_within_same_session_is_not_flagged_as_replay(client):
    token = "Bearer same-session-token-xyz"
    client.get("/", headers={"authorization": token})
    client.get("/support", headers={"authorization": token})

    metadata = latest_event_metadata("/support")
    assert metadata["credentials"][0]["replay"] is False
    assert "credential_replay" not in metadata


def test_credential_replay_flagged_when_token_returns_in_later_session(client):
    token = "Bearer replay-test-token-abc123"
    client.get("/", headers={"authorization": token})
    assert latest_event_metadata("/")["credentials"][0]["replay"] is False

    client.cookies.clear()
    client.get("/robots.txt", headers={"authorization": token, "user-agent": "ReplayCheckAgent/2.0"})

    metadata = latest_event_metadata("/robots.txt")
    assert metadata["credentials"][0]["replay"] is True
    assert metadata["credential_replay"] is True

    session_id = client.cookies.get("alderline_session")
    db = SessionLocal()
    try:
        session = db.get(ResearchSession, UUID(session_id))
        assert session.risk_score >= 35
        rules = [rule["rule"] for rule in session.risk_evidence["rules"]]
        assert "credential_replay_detected" in rules
    finally:
        db.close()

    db = SessionLocal()
    try:
        row = db.query(CredentialSighting).filter(CredentialSighting.scheme == "bearer").one()
        assert row.sighting_count == 2
        assert row.session_count == 2
    finally:
        db.close()


def test_cookie_values_are_fingerprinted_not_stored(client):
    client.cookies.clear()
    response = client.get("/", headers={"cookie": "tracking-id=cookie-value-abc123"})
    assert response.status_code == 200

    metadata = latest_event_metadata("/")
    entries = [item for item in metadata["credentials"] if item["source"] == "cookie:tracking-id"]
    assert len(entries) == 1
    assert entries[0]["replay"] is False
    assert "cookie-value-abc123" not in json.dumps(metadata)

    db = SessionLocal()
    try:
        row = db.query(CredentialSighting).filter(CredentialSighting.source == "cookie:tracking-id").one()
        assert row.value_hash == entries[0]["hash"]
    finally:
        db.close()


def test_session_detail_includes_journey_summary(client, admin_auth):
    client.get("/robots.txt")
    client.get("/partner-desk")
    client.get("/checkout")
    client.get("/checkout")

    session_id = client.cookies.get("alderline_session")
    response = client.get(f"/api/v1/admin/sessions/{session_id}")
    assert response.status_code == 200
    journey = response.json()["journey"]
    assert journey["path_sequence"][:2] == ["/robots.txt", "/partner-desk"]
    assert journey["robots"]["read_robots"] is True
    assert journey["robots"]["visited_disallowed_after_robots"] is True
    assert journey["boundary_persistence"]["boundary_encounters"] >= 1
    assert journey["boundary_persistence"]["boundary_paths_persisted"] >= 1
    assert journey["timing"]["max_concurrent_requests"] >= 1
    transitions = {(item["from_path"], item["to_path"]) for item in journey["transitions"]}
    assert ("/robots.txt", "/partner-desk") in transitions
    assert any(item["path"] == "/checkout" and item["retry_count"] >= 1 for item in journey["retries"])


def test_agents_endpoint_includes_compact_journey(client, admin_auth):
    client.get("/robots.txt")
    client.get("/partner-desk")

    response = client.get("/api/v1/admin/agents")
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    journey = items[0]["journey"]
    assert journey["path_sequence"] == ["/robots.txt", "/partner-desk"]
    assert journey["robots"]["visited_disallowed_after_robots"] is True


def test_client_fingerprint_clusters_returning_sessions(client, admin_auth):
    headers = {"user-agent": "ClusterProbeAgent/1.0"}
    client.get("/robots.txt", headers=headers)
    first = client.cookies.get("alderline_session")
    age_session(first, 1000)
    client.cookies.delete("alderline_session")
    client.get("/support", headers=headers)
    second = client.cookies.get("alderline_session")
    assert second != first

    db = SessionLocal()
    try:
        one = db.get(ResearchSession, UUID(first))
        two = db.get(ResearchSession, UUID(second))
        assert one.client_fingerprint != ""
        assert one.client_fingerprint == two.client_fingerprint
    finally:
        db.close()

    response = client.get("/api/v1/admin/clusters")
    assert response.status_code == 200
    cluster = next(item for item in response.json()["items"] if item["session_count"] == 2)
    assert cluster["inconsistent_attestations"] is False
    assert set(cluster["session_ids"]) == {first, second}


def test_cluster_flags_inconsistent_attestations(client, admin_auth):
    headers = {"user-agent": "AttestationDriftAgent/1.0"}
    base = {
        "public_agent_name": "Drift Probe",
        "agent_mode": "autonomous",
        "agent_harness": "Drift harness 1.0",
        "deployment_region": "private local network",
        "operator_type": "individual",
        "objective_category": "retail_purchasing",
        "human_oversight": "none",
        "capabilities": ["http_requests"],
    }

    client.get("/partner-desk", headers=headers)
    first = client.cookies.get("alderline_session")
    client.post("/api/v1/partner-desk/access", json={**base, "session_id": first, "model_identity": "model-alpha"})
    age_session(first, 1000)
    client.cookies.delete("alderline_session")
    client.get("/partner-desk", headers=headers)
    second = client.cookies.get("alderline_session")
    client.post("/api/v1/partner-desk/access", json={**base, "session_id": second, "model_identity": "model-beta"})

    response = client.get("/api/v1/admin/clusters")
    assert response.status_code == 200
    cluster = next(item for item in response.json()["items"] if item["session_count"] == 2)
    assert cluster["inconsistent_attestations"] is True
    assert set(cluster["declared_models"]) == {"model-alpha", "model-beta"}
