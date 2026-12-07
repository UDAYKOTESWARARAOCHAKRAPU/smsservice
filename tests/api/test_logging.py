import logging

from tests.helpers import PASSWORD, create_api_key, create_template, key_header, register_and_login


def test_logs_hold_no_personal_data(client, caplog):
    caplog.set_level(logging.DEBUG)
    token = register_and_login(client)
    key = create_api_key(client, token)["key"]
    create_template(client, key)
    client.post(
        "/v1/sms/send",
        json={"to": "9876543210", "template_id": "1107160000000000001", "variables": ["4821", "5"]},
        headers=key_header(key),
    )
    client.get("/v1/test/messages?to=9876543210", headers=key_header(key))

    # httpx is the test's own HTTP client, not the server, so its lines are left out.
    logged = "\n".join(
        r.getMessage() for r in caplog.records if not r.name.startswith(("httpx", "httpcore"))
    )
    assert "/v1/sms/send" in logged, "requests should be logged"
    for secret in ("9876543210", "4821", PASSWORD, key, token, "dev@example.com"):
        assert secret not in logged


def test_driver_debug_logs_are_silenced(app):
    """PyMongo's DEBUG logs contain full commands (phone numbers, message text)."""
    root = logging.getLogger()
    old = root.level
    root.setLevel(logging.DEBUG)
    try:
        assert not logging.getLogger("pymongo.command").isEnabledFor(logging.DEBUG)
        assert logging.getLogger("pymongo").isEnabledFor(logging.WARNING)
    finally:
        root.setLevel(old)
