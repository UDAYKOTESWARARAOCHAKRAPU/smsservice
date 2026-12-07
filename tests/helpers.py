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


def new_account_key(client, email: str = "dev@example.com") -> str:
    return create_api_key(client, register_and_login(client, email))["key"]
