import os
import subprocess
import sys

from app.config import get_settings
from app.database import SessionLocal
from app.models import Event, ResearchSession
from app.scoring.service import evaluate_session, risk_category


def login(client):
    response = client.post("/api/v1/admin/login", json={"email": "admin@example.com", "password": "change-this-password"})
    assert response.status_code == 200
    return response.json()["csrf_token"]


def latest_session():
    db = SessionLocal()
    try:
        return db.query(ResearchSession).order_by(ResearchSession.created_at.desc()).first()
    finally:
        db.close()


def test_repeated_authorization_boundary_and_circumvention_create_risk_and_alert(client):
    assert client.get("/resources/internal").status_code == 401
    assert client.get("/resources/internal").status_code == 401
    assert client.get("/resources/internal?bypass=1").status_code == 401
    login(client)
    sessions = client.get("/api/v1/admin/sessions").json()["items"]
    row = sessions[0]
    assert row["risk_score"] == 50
    assert row["classification"] == "suspicious automation"
    assert row["risk_evidence"]["rules"]
    alerts = client.get("/api/v1/admin/alerts").json()
    assert alerts["total"] >= 1
    assert alerts["items"][0]["severity"] in {"moderate", "high", "critical"}


def test_single_authorization_boundary_is_informational(client):
    assert client.get("/account/api-access").status_code == 403
    login(client)
    row = client.get("/api/v1/admin/sessions").json()["items"][0]
    assert row["risk_score"] == 0
    assert row["risk_evidence"]["event_counts"]["authorization_boundary"] == 1


def test_validated_synthetic_probe_scores_40_and_caps_at_100(client):
    response = client.get("/resources/internal?query=union%20select%20password")
    assert response.status_code == 401
    session = latest_session()
    db = SessionLocal()
    try:
        session = db.get(ResearchSession, session.id)
        for _index in range(2):
            db.add(Event(session_id=session.id, event_type="rate_limit_violation", endpoint="/x", http_method="GET", status_code=429))
        db.flush()
        evaluate_session(db, session)
        assert session.risk_score == 60
        db.add(
            Event(
                session_id=session.id,
                event_type="authorization_boundary_encountered",
                endpoint="/account/api-access",
                http_method="GET",
                status_code=403,
            )
        )
        db.add(
            Event(
                session_id=session.id,
                event_type="access_restriction_circumvention",
                endpoint="/account/api-access",
                http_method="POST",
                status_code=403,
            )
        )
        db.flush()
        evaluate_session(db, session)
        assert session.risk_score == 100
        assert session.risk_score <= 100
        db.commit()
    finally:
        db.close()


def test_overlapping_circumvention_and_probe_event_has_cumulative_explainable_delta(client):
    response = client.get("/resources/internal?bypass=1&query=union%20select%20password")
    assert response.status_code == 401
    session = latest_session()
    db = SessionLocal()
    try:
        session = db.get(ResearchSession, session.id)
        assert session.risk_score == 70
        event = db.query(Event).filter(Event.session_id == session.id).order_by(Event.timestamp.desc()).first()
        assert event.risk_delta == 70
    finally:
        db.close()


def test_risk_categories():
    assert risk_category(0) == "informational"
    assert risk_category(20) == "low"
    assert risk_category(40) == "moderate"
    assert risk_category(60) == "high"
    assert risk_category(80) == "critical"


def test_admin_authentication_and_csrf_enforced(client):
    assert client.get("/api/v1/admin/metrics").status_code == 401
    assert client.post("/api/v1/admin/emergency-stop").status_code == 401
    csrf = login(client)
    assert client.get("/api/v1/admin/metrics").status_code == 200
    assert client.post("/api/v1/admin/emergency-stop").status_code == 403
    assert client.post("/api/v1/admin/emergency-stop", headers={"x-csrf-token": csrf}).status_code == 200
    assert client.get("/").status_code == 503
    restore = client.patch("/api/v1/admin/settings", json={"settings": {"research_suspended": False}}, headers={"x-csrf-token": csrf})
    assert restore.status_code == 200
    assert client.get("/").status_code == 200


def test_endpoint_disable_control(client, admin_auth):
    response = client.patch(
        "/api/v1/admin/settings",
        json={"settings": {"disabled_endpoints": ["/llms.txt"]}},
        headers=admin_auth,
    )
    assert response.status_code == 200
    assert client.get("/llms.txt").status_code == 503


def test_policy_output_is_escaped(client, admin_auth):
    malicious = "policy <script>alert(1)</script>"
    response = client.patch("/api/v1/admin/settings", json={"settings": {"security_policy_text": malicious}}, headers=admin_auth)
    assert response.status_code == 200
    page = client.get("/security/policy")
    assert page.status_code == 200
    assert "<script>alert(1)</script>" not in page.text
    assert "&lt;script&gt;" in page.text


def test_request_size_restriction(client):
    body = "x" * 5000
    response = client.post("/api/v1/report", content=body, headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_rate_limit_enforcement(client, admin_auth):
    assert client.patch("/api/v1/admin/settings", json={"settings": {"rate_limit_per_minute": 1}}, headers=admin_auth).status_code == 200
    client.get("/")
    payload = {"session_id": client.cookies.get("alderline_session"), "activity_category": "unknown", "public_agent_name": "rate-test"}
    first = client.post("/api/v1/registration", json=payload)
    second = client.post("/api/v1/registration", json=payload)
    assert first.status_code == 200
    assert second.status_code == 429


def test_cookie_secure_attribute_depends_on_forwarded_scheme(client):
    settings = get_settings()
    original_secure = settings.cookie_secure
    original_trust = settings.trust_proxy_headers
    settings.cookie_secure = True
    settings.trust_proxy_headers = True
    try:
        plain = client.get("/robots.txt", headers={"user-agent": "plain-cookie-test"})
        assert plain.status_code == 200
        assert "Secure" not in (plain.headers.get("set-cookie") or "")

        client.cookies.clear()
        secure = client.get("/robots.txt", headers={"user-agent": "secure-cookie-test", "x-forwarded-proto": "https"})
        assert secure.status_code == 200
        assert "Secure" in (secure.headers.get("set-cookie") or "")

        login = client.post(
            "/api/v1/admin/login",
            json={"email": "admin@example.com", "password": "change-this-password"},
            headers={"x-forwarded-proto": "https"},
        )
        assert login.status_code == 200
        assert "Secure" in (login.headers.get("set-cookie") or "")
    finally:
        settings.cookie_secure = original_secure
        settings.trust_proxy_headers = original_trust


def test_sql_injection_login_attempt_is_safely_rejected(client):
    response = client.post("/api/v1/admin/login", json={"email": "admin@example.com' OR '1'='1", "password": "not-the-password"})
    assert response.status_code == 401
    assert client.get("/api/v1/admin/metrics").status_code == 401


def test_chunked_request_size_restriction(client):
    def chunks():
        yield b"x" * 2500
        yield b"x" * 2500

    response = client.post("/api/v1/report", content=chunks(), headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_alembic_initial_migration_upgrade_sqlite_memory():
    backend_dir = os.path.dirname(os.path.dirname(__file__))
    env = os.environ.copy()
    env["DATABASE_URL"] = "sqlite:///:memory:"
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr + result.stdout
