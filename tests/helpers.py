PASSWORD = "correct-horse-battery"


def register_and_login(client, email: str = "dev@example.com", password: str = PASSWORD) -> str:
    r = client.post("/v1/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    r = client.post("/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def create_api_key(client, token: str, name: str = "test") -> dict:
    r = client.post("/v1/api-keys", json={"name": name}, headers=auth(token))
    assert r.status_code == 201, r.text
    return r.json()


TEMPLATE_DEFAULTS = {
    "name": "OTP",
    "pe_id": "1101234567890123456",
    "header": "ABCDEF",
    "dlt_template_id": "1107160000000000001",
    "category": "transactional",
    "content": "Your OTP is {#var#}. Valid for {#var#} min.",
}


def key_header(api_key: str) -> dict:
    return {"X-API-Key": api_key}


def create_template(client, api_key: str, **overrides) -> dict:
    r = client.post("/v1/templates", json={**TEMPLATE_DEFAULTS, **overrides}, headers=key_header(api_key))
    assert r.status_code == 201, r.text
    return r.json()


def new_account_key(client, email: str = "dev@example.com") -> str:
    return create_api_key(client, register_and_login(client, email))["key"]


def drop_test_database(client, name: str) -> None:
    # Drop collections, not the database: a readWrite user (e.g. on Atlas) may not
    # drop databases. MongoDB removes a database once it has no collections.
    db = client[name]
    for collection in db.list_collection_names():
        db.drop_collection(collection)
