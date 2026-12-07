import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.helpers import (
    PASSWORD,
    auth,
    create_api_key,
    drop_test_database,
    key_header,
    register_and_login,
)


@pytest.fixture
def tight_client(settings, mongo_client):
    s = settings.model_copy(update={"rate_limit_per_minute": 2})
    with TestClient(create_app(s, client=mongo_client)) as c:
        yield c
    drop_test_database(mongo_client, s.mongodb_db)


def test_api_key_limit(tight_client):
    # Setup calls use the IP budget, so lift it while creating the account and keys.
    c = tight_client
    c.app.state.ip_limiter.limit = 100
    token = register_and_login(c)
    k1 = create_api_key(c, token)["key"]
    k2 = create_api_key(c, token)["key"]
    c.app.state.ip_limiter.limit = 2

    assert c.get("/v1/templates", headers=key_header(k1)).status_code == 200
    assert c.get("/v1/templates", headers=key_header(k1)).status_code == 200
    r = c.get("/v1/templates", headers=key_header(k1))
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"
    assert r.headers["Retry-After"] == "60"
    assert c.get("/v1/templates", headers=key_header(k2)).status_code == 200


def test_login_limited_by_ip(tight_client):
    body = {"email": "dev@example.com", "password": PASSWORD}
    tight_client.post("/v1/auth/register", json=body)
    assert tight_client.post("/v1/auth/login", json=body).status_code == 200
    r = tight_client.post("/v1/auth/login", json=body)
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited"


def test_api_key_routes_limited_by_ip(tight_client):
    tight_client.app.state.ip_limiter.limit = 100
    token = register_and_login(tight_client)
    tight_client.app.state.ip_limiter.limit = 0
    r = tight_client.get("/v1/api-keys", headers=auth(token))
    assert r.status_code == 429
