import pytest

from tests.helpers import create_template, key_header, new_account_key

TID = "1107160000000000001"


@pytest.fixture
def key(client):
    k = new_account_key(client)
    create_template(client, k)
    return k


def send(client, key, **body):
    return client.post("/v1/sms/send", json=body, headers=key_header(key))


def error_codes(r) -> list[str]:
    return [e["code"] for e in r.json()["error"]["details"]["errors"]]


def test_send_with_variables(client, key):
    r = send(client, key, to="9876543210", template_id=TID, variables=["4821", "5"])
    assert r.status_code == 201, r.text
    m = r.json()
    assert m["result"] == "captured"
    assert m["delivery_status"] == "delivered"
    assert m["to"] == "+919876543210"
    assert m["text"] == "Your OTP is 4821. Valid for 5 min."
    assert m["segments"] == 1
    assert m["header"] == "ABCDEF"
    assert m["template_id"] == TID
    assert m["errors"] == []
    assert m["id"] and m["created_at"]


def test_send_with_message(client, key):
    r = send(client, key, to="9876543210", template_id=TID, message="Your OTP is 99. Valid for 10 min.")
    assert r.status_code == 201
    assert r.json()["result"] == "captured"
    assert r.json()["text"] == "Your OTP is 99. Valid for 10 min."


@pytest.mark.parametrize("to, status", [("9000000002", "failed"), ("9000000003", "pending")])
def test_simulated_statuses(client, key, to, status):
    r = send(client, key, to=to, template_id=TID, variables=["1", "2"])
    assert r.status_code == 201 and r.json()["delivery_status"] == status


def test_mismatched_message_is_rejected(client, key):
    r = send(client, key, to="9876543210", template_id=TID, message="Your OTP is 4821.")
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "message_rejected"
    assert err["details"]["result"] == "rejected"
    assert err["details"]["delivery_status"] is None
    assert err["details"]["id"]
    assert error_codes(r) == ["content_mismatch"]
    assert err["details"]["text"] == "Your OTP is 4821."


def test_all_problems_reported_together(client, key):
    r = send(client, key, to="12345", template_id=TID, variables=["1"])
    assert r.status_code == 422
    assert set(error_codes(r)) == {"invalid_number", "variable_count_mismatch"}
    assert r.json()["error"]["details"]["to"] == "12345"


def test_unknown_template(client, key):
    r = send(client, key, to="9876543210", template_id="9999999999", variables=[])
    assert error_codes(r) == ["template_not_found"]


def test_inactive_template(client):
    k = new_account_key(client)
    create_template(client, k, is_active=False)
    r = send(client, k, to="9876543210", template_id=TID, variables=["1", "2"])
    assert error_codes(r) == ["template_inactive"]


@pytest.mark.parametrize(
    "body",
    [
        {"variables": ["1", "2"], "message": "Your OTP is 1. Valid for 2 min."},
        {},
    ],
)
def test_needs_exactly_one_of_variables_or_message(client, key, body):
    r = send(client, key, to="9876543210", template_id=TID, **body)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_cannot_use_another_accounts_template(client, key):
    other = new_account_key(client, "other@example.com")
    r = send(client, other, to="9876543210", template_id=TID, variables=["1", "2"])
    assert error_codes(r) == ["template_not_found"]


def test_unicode_template(client):
    k = new_account_key(client)
    create_template(client, k, dlt_template_id="1107160000000000009", content="आपका OTP {#var#} है")
    r = send(client, k, to="9876543210", template_id="1107160000000000009", variables=["4821"])
    assert r.status_code == 201
    assert r.json()["text"] == "आपका OTP 4821 है" and r.json()["segments"] == 1


def test_long_message_segments(client):
    k = new_account_key(client)
    create_template(client, k, dlt_template_id="1107160000000000010", content="A" * 150 + " {#var#}")
    r = send(client, k, to="9876543210", template_id="1107160000000000010", variables=["x" * 20])
    assert r.status_code == 201 and r.json()["segments"] == 2


def test_requires_api_key(client):
    r = client.post("/v1/sms/send", json={"to": "9876543210", "template_id": TID, "variables": []})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_api_key"


def test_provider_receives_dlt_details(client, app, key):
    from app.api.deps import get_provider
    from app.providers.base import ProviderResult

    seen = []

    class Recorder:
        def send(self, sms):
            seen.append(sms)
            return ProviderResult(delivery_status="delivered")

    app.dependency_overrides[get_provider] = lambda: Recorder()
    send(client, key, to="9876543210", template_id=TID, variables=["1", "2"])
    send(client, key, to="9876543210", template_id=TID, message="wrong")
    assert len(seen) == 1, "rejected messages must never reach the provider"
    sms = seen[0]
    assert (sms.to, sms.header, sms.dlt_template_id, sms.pe_id) == (
        "+919876543210", "ABCDEF", TID, "1101234567890123456"
    )


def test_timestamps_are_utc_aware(client, key):
    from datetime import datetime

    created = send(client, key, to="9876543210", template_id=TID, variables=["1", "2"]).json()["created_at"]
    assert datetime.fromisoformat(created.replace("Z", "+00:00")).utcoffset().total_seconds() == 0
    t = client.get("/v1/templates", headers=key_header(key)).json()[0]
    assert t["created_at"].endswith("Z") and t["updated_at"].endswith("Z")
    assert created.endswith("Z")
