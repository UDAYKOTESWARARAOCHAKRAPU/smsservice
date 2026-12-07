import uuid
from datetime import datetime

import pytest

from app.core.clock import next_seq
from tests.helpers import create_template, key_header, new_account_key

TID = "1107160000000000001"
INBOX = "/v1/test/messages"


@pytest.fixture
def key(client):
    k = new_account_key(client)
    create_template(client, k)
    return k


def send_ok(client, key, to="9876543210"):
    r = client.post("/v1/sms/send", json={"to": to, "template_id": TID, "variables": ["1", "2"]},
                    headers=key_header(key))
    assert r.status_code == 201
    return r.json()


def send_bad(client, key):
    r = client.post("/v1/sms/send", json={"to": "9876543210", "template_id": TID, "message": "nope"},
                    headers=key_header(key))
    assert r.status_code == 422
    return r.json()["error"]["details"]


def inbox(client, key, **params):
    r = client.get(INBOX, params=params, headers=key_header(key))
    assert r.status_code == 200, r.text
    return r.json()


def test_lists_captured_and_rejected_newest_first(client, key):
    ok = send_ok(client, key)
    bad = send_bad(client, key)
    body = inbox(client, key)
    assert body["total"] == 2 and body["limit"] == 50 and body["offset"] == 0
    assert [m["id"] for m in body["items"]] == [bad["id"], ok["id"]]
    assert body["items"][0]["result"] == "rejected"
    assert body["items"][0]["errors"][0]["code"] == "content_mismatch"


def test_malformed_and_unauthenticated_sends_are_not_stored(client, key):
    client.post("/v1/sms/send", json={"to": "9876543210", "template_id": TID}, headers=key_header(key))
    client.post("/v1/sms/send", json={"to": "9876543210", "template_id": TID, "variables": ["1", "2"]},
                headers=key_header("sk_test_wrong"))
    assert inbox(client, key)["total"] == 0


def test_filter_by_number_in_any_format(client, key):
    send_ok(client, key, to="9876543210")
    send_ok(client, key, to="9123456789")
    items = inbox(client, key, to="98765 43210")["items"]
    assert [m["to"] for m in items] == ["+919876543210"]


def test_filter_by_result_status_and_template(client, key):
    send_ok(client, key)
    send_ok(client, key, to="9000000002")
    send_bad(client, key)
    assert inbox(client, key, result="rejected")["total"] == 1
    assert inbox(client, key, delivery_status="failed")["total"] == 1
    assert inbox(client, key, template_id=TID)["total"] == 3
    assert inbox(client, key, template_id="1107169999999999999")["total"] == 0


def test_bad_filter_value(client, key):
    r = client.get(INBOX, params={"result": "maybe"}, headers=key_header(key))
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"


def test_created_after_with_offset(client, db, key):
    user_id = db.api_keys.find_one({})["user_id"]
    for hour in (4, 5):
        db.messages.insert_one({
            "_id": str(uuid.uuid4()), "user_id": user_id, "api_key_id": None,
            "dlt_template_id": TID, "to": "+919876543210", "header": "ABCDEF", "text": f"h{hour}",
            "result": "captured", "delivery_status": "delivered", "errors": [], "segments": 1,
            "created_at": datetime(2026, 12, 7, hour, 0), "seq": next_seq(),
        })
    items = inbox(client, key, created_after="2026-12-07T10:00:00+05:30")["items"]
    assert [m["text"] for m in items] == ["h5"]


def test_paging(client, key):
    for _ in range(3):
        send_ok(client, key)
    page = inbox(client, key, limit=2)
    assert len(page["items"]) == 2 and page["total"] == 3
    assert len(inbox(client, key, limit=2, offset=2)["items"]) == 1
    r = client.get(INBOX, params={"limit": 0}, headers=key_header(key))
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"
    r = client.get(INBOX, params={"limit": 201}, headers=key_header(key))
    assert r.status_code == 422


def test_get_one(client, key):
    sent = send_ok(client, key)
    r = client.get(f"{INBOX}/{sent['id']}", headers=key_header(key))
    assert r.status_code == 200 and r.json() == sent


def test_other_account_cannot_read(client, key):
    sent = send_ok(client, key)
    other = new_account_key(client, "other@example.com")
    r = client.get(f"{INBOX}/{sent['id']}", headers=key_header(other))
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert inbox(client, other)["total"] == 0


def test_clear_only_own_messages(client, key):
    send_ok(client, key)
    other = new_account_key(client, "other@example.com")
    create_template(client, other)
    send_ok(client, other)
    r = client.delete(INBOX, headers=key_header(key))
    assert r.status_code == 204
    assert inbox(client, key)["total"] == 0
    assert inbox(client, other)["total"] == 1
