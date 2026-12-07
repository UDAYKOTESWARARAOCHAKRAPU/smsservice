from tests.helpers import auth, create_api_key, register_and_login


def test_requires_token(client):
    r = client.get("/v1/api-keys")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_token"


def test_bad_token(client):
    r = client.get("/v1/api-keys", headers=auth("garbage"))
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_token"


def test_create_key(client):
    token = register_and_login(client)
    body = create_api_key(client, token, name="ci")
    assert body["key"].startswith("sk_test_")
    assert body["prefix"] == body["key"][:12]
    assert body["name"] == "ci" and body["id"]


def test_list_hides_key(client):
    token = register_and_login(client)
    created = create_api_key(client, token)
    r = client.get("/v1/api-keys", headers=auth(token))
    assert r.status_code == 200
    [item] = r.json()
    assert item["id"] == created["id"] and item["prefix"] == created["prefix"]
    assert "key" not in item and "key_hash" not in item
    assert item["revoked_at"] is None


def test_revoke(client):
    token = register_and_login(client)
    created = create_api_key(client, token)
    r = client.delete(f"/v1/api-keys/{created['id']}", headers=auth(token))
    assert r.status_code == 204
    [item] = client.get("/v1/api-keys", headers=auth(token)).json()
    assert item["revoked_at"] is not None


def test_cannot_revoke_other_accounts_key(client):
    a = register_and_login(client, "a@example.com")
    b = register_and_login(client, "b@example.com")
    key = create_api_key(client, a)
    r = client.delete(f"/v1/api-keys/{key['id']}", headers=auth(b))
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"
    [item] = client.get("/v1/api-keys", headers=auth(a)).json()
    assert item["revoked_at"] is None


def test_each_account_sees_only_its_keys(client):
    a = register_and_login(client, "a@example.com")
    b = register_and_login(client, "b@example.com")
    create_api_key(client, a)
    assert client.get("/v1/api-keys", headers=auth(b)).json() == []


def test_key_timestamps_are_utc_aware(client):
    token = register_and_login(client)
    created = create_api_key(client, token)
    assert created["created_at"].endswith("Z")
    client.delete(f"/v1/api-keys/{created['id']}", headers=auth(token))
    [item] = client.get("/v1/api-keys", headers=auth(token)).json()
    assert item["created_at"].endswith("Z") and item["revoked_at"].endswith("Z")
