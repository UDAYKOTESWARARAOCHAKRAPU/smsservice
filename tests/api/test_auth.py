from tests.helpers import PASSWORD


def _register(client, email="dev@example.com", password=PASSWORD):
    return client.post("/v1/auth/register", json={"email": email, "password": password})


def test_register(client):
    r = _register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "dev@example.com" and body["id"]
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_is_case_insensitive(client):
    _register(client)
    r = _register(client, email="DEV@example.com")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


def test_register_short_password(client):
    r = _register(client, password="1234567")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_register_bad_email(client):
    r = _register(client, email="not-an-email")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_login(client):
    _register(client)
    r = client.post("/v1/auth/login", json={"email": "Dev@Example.com", "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["access_token"] and body["expires_in"] == 3600


def test_login_wrong_password_and_unknown_email_look_the_same(client):
    _register(client)
    wrong = client.post("/v1/auth/login", json={"email": "dev@example.com", "password": "nope-nope"})
    unknown = client.post("/v1/auth/login", json={"email": "who@example.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "invalid_credentials"
