from datetime import datetime

from pymongo.database import Database

from app.core.clock import to_naive_utc
from app.core.errors import AppError
from app.validation.errors import ValidationFailure
from app.validation.phone import normalize_indian_mobile


def build_filter(
    user_id: str,
    to: str | None = None,
    result: str | None = None,
    delivery_status: str | None = None,
    template_id: str | None = None,
    created_after: datetime | None = None,
) -> dict:
    query: dict = {"user_id": user_id}
    if to is not None:
        try:
            query["to"] = normalize_indian_mobile(to)
        except ValidationFailure:
            query["to"] = to
    if result is not None:
        query["result"] = result
    if delivery_status is not None:
        query["delivery_status"] = delivery_status
    if template_id is not None:
        query["dlt_template_id"] = template_id
    if created_after is not None:
        query["created_at"] = {"$gt": to_naive_utc(created_after)}
    return query


def list_messages(db: Database, query: dict, limit: int, offset: int) -> tuple[list[dict], int]:
    total = db.messages.count_documents(query)
    items = list(
        db.messages.find(query).sort([("created_at", -1), ("seq", -1)]).skip(offset).limit(limit)
    )
    return items, total


def get_message(db: Database, user_id: str, message_id: str) -> dict:
    doc = db.messages.find_one({"_id": message_id, "user_id": user_id})
    if doc is None:
        raise AppError(404, "not_found", "Message not found.")
    return doc


def clear(db: Database, user_id: str) -> int:
    return db.messages.delete_many({"user_id": user_id}).deleted_count
