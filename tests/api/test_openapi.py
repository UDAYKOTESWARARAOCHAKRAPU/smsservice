def test_openapi_metadata(client):
    spec = client.get("/openapi.json").json()
    assert spec["info"]["title"] == "SMS Test Inbox API"
    assert "not DLT approval" in spec["info"]["description"]
    assert "never sent" in spec["info"]["description"]


def test_paths_documented(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/v1/sms/send", "/v1/test/messages", "/v1/templates", "/v1/api-keys", "/v1/auth/login"):
        assert p in paths


def test_send_request_has_both_examples(client):
    schema = client.get("/openapi.json").json()["components"]["schemas"]["SendRequest"]
    examples = schema["examples"]
    assert any("variables" in e for e in examples) and any("message" in e for e in examples)


def test_docs_page(client):
    assert client.get("/docs").status_code == 200
