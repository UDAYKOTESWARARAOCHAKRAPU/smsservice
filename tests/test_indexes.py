def test_messages_ttl_index(client, db, settings):
    info = db.messages.index_information()
    ttl = [i for i in info.values() if "expireAfterSeconds" in i]
    assert len(ttl) == 1 and ttl[0]["key"] == [("created_at", 1)]
    assert ttl[0]["expireAfterSeconds"] == settings.message_retention_days * 86400


def test_unique_indexes(client, db):
    assert any(
        i.get("unique") and i["key"] == [("email", 1)]
        for i in db.users.index_information().values()
    )
    assert any(
        i.get("unique") and i["key"] == [("user_id", 1), ("dlt_template_id", 1)]
        for i in db.templates.index_information().values()
    )
    assert any(
        i.get("unique") and i["key"] == [("key_hash", 1)]
        for i in db.api_keys.index_information().values()
    )


def test_changing_retention_updates_ttl_index(client, db, settings):
    from app.db.indexes import ensure_indexes

    ensure_indexes(db, settings.model_copy(update={"message_retention_days": 3}))
    ttl = [i for i in db.messages.index_information().values() if "expireAfterSeconds" in i]
    assert len(ttl) == 1 and ttl[0]["expireAfterSeconds"] == 3 * 86400
