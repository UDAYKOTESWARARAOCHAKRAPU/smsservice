import pytest

from tests.helpers import (
    TEMPLATE_DEFAULTS,
    auth,
    create_api_key,
    create_template,
    key_header,
    new_account_key,
    register_and_login,
)


def test_create(client):
    key = new_account_key(client)
    t = create_template(client, key, header="abcdef")
    assert t["header"] == "ABCDEF"
    assert t["variable_count"] == 2
    assert t["is_active"] is True
    assert t["id"] and t["created_at"] and t["updated_at"]


@pytest.mark.parametrize(
    "field, value, code",
    [
        ("header", "123456", "invalid_header"),
        ("dlt_template_id", "123", "invalid_template_id"),
        ("pe_id", "abc", "invalid_pe_id"),
        ("category", "marketing", "invalid_category"),
        ("content", "   ", "invalid_content"),
    ],
)
def test_create_invalid(client, field, value, code):
    key = new_account_key(client)
    r = client.post("/v1/templates", json={**TEMPLATE_DEFAULTS, field: value}, headers=key_header(key))
    assert r.status_code == 422
    assert r.json()["error"]["code"] == code
    assert r.json()["error"]["details"] == {"field": field}


def test_duplicate_in_same_account(client):
    key = new_account_key(client)
    create_template(client, key)
    r = client.post("/v1/templates", json=TEMPLATE_DEFAULTS, headers=key_header(key))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "template_exists"


def test_same_dlt_id_in_two_accounts(client):
    create_template(client, new_account_key(client, "a@example.com"))
    create_template(client, new_account_key(client, "b@example.com"))


def test_list_and_get(client):
    key = new_account_key(client)
    first = create_template(client, key)
    second = create_template(client, key, dlt_template_id="1107160000000000002")
    r = client.get("/v1/templates", headers=key_header(key))
    assert r.status_code == 200
    assert [t["id"] for t in r.json()] == [second["id"], first["id"]]
    r = client.get(f"/v1/templates/{first['id']}", headers=key_header(key))
    assert r.status_code == 200 and r.json() == first


def test_update(client):
    key = new_account_key(client)
    t = create_template(client, key)
    body = {**TEMPLATE_DEFAULTS, "content": "Hello {#var#}", "is_active": False}
    r = client.put(f"/v1/templates/{t['id']}", json=body, headers=key_header(key))
    assert r.status_code == 200
    assert r.json()["content"] == "Hello {#var#}"
    assert r.json()["variable_count"] == 1
    assert r.json()["is_active"] is False


def test_update_validates(client):
    key = new_account_key(client)
    t = create_template(client, key)
    body = {**TEMPLATE_DEFAULTS, "header": "12"}
    r = client.put(f"/v1/templates/{t['id']}", json=body, headers=key_header(key))
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_header"


def test_update_to_existing_dlt_id(client):
    key = new_account_key(client)
    create_template(client, key)
    other = create_template(client, key, dlt_template_id="1107160000000000002")
    r = client.put(f"/v1/templates/{other['id']}", json=TEMPLATE_DEFAULTS, headers=key_header(key))
    assert r.status_code == 409 and r.json()["error"]["code"] == "template_exists"


def test_delete(client):
    key = new_account_key(client)
    t = create_template(client, key)
    assert client.delete(f"/v1/templates/{t['id']}", headers=key_header(key)).status_code == 204
    r = client.get(f"/v1/templates/{t['id']}", headers=key_header(key))
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_other_account_cannot_touch_template(client):
    a = new_account_key(client, "a@example.com")
    b = new_account_key(client, "b@example.com")
    t = create_template(client, a)
    url = f"/v1/templates/{t['id']}"
    assert client.get(url, headers=key_header(b)).status_code == 404
    assert client.put(url, json=TEMPLATE_DEFAULTS, headers=key_header(b)).status_code == 404
    assert client.delete(url, headers=key_header(b)).status_code == 404
    assert client.get("/v1/templates", headers=key_header(b)).json() == []
    assert client.get(url, headers=key_header(a)).status_code == 200


def test_missing_key(client):
    r = client.get("/v1/templates")
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_api_key"


def test_revoked_key(client):
    token = register_and_login(client)
    created = create_api_key(client, token)
    assert client.get("/v1/templates", headers=key_header(created["key"])).status_code == 200
    client.delete(f"/v1/api-keys/{created['id']}", headers=auth(token))
    r = client.get("/v1/templates", headers=key_header(created["key"]))
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_api_key"
