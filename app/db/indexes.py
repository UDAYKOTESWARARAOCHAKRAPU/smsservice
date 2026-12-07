from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.core.config import Settings


def ensure_indexes(db: Database, settings: Settings) -> None:
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.api_keys.create_index([("key_hash", ASCENDING)], unique=True)
    db.api_keys.create_index([("user_id", ASCENDING)])
    db.templates.create_index(
        [("user_id", ASCENDING), ("dlt_template_id", ASCENDING)], unique=True
    )
    db.messages.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    # MongoDB deletes messages on its own once they are older than the retention period.
    db.messages.create_index(
        [("created_at", ASCENDING)],
        expireAfterSeconds=settings.message_retention_days * 86400,
    )
