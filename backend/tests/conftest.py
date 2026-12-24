import os
import sys
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ADMIN_EMAIL"] = "admin@example.com"
os.environ["ADMIN_PASSWORD"] = "change-this-password"
os.environ["NETWORK_HASH_SECRET"] = "test-network-secret"
os.environ["REDIS_URL"] = "redis://localhost:1/0"

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pytest
from app.config import get_settings
from app.database import Base, engine
from app.main import app
from app.security.rate_limit import rate_limiter
from fastapi.testclient import TestClient

get_settings.cache_clear()


@pytest.fixture(autouse=True)
def reset_test_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    rate_limiter._memory.clear()
    yield
    rate_limiter._memory.clear()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_auth(client):
    response = client.post("/api/v1/admin/login", json={"email": "admin@example.com", "password": "change-this-password"})
    assert response.status_code == 200, response.text
    return {"x-csrf-token": response.json()["csrf_token"]}
