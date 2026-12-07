from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from app.api.deps import CurrentApiKey, Db
from app.schemas.messages import MessageOut, message_out
from app.services import inbox

router = APIRouter(prefix="/v1/test/messages", tags=["test inbox"])


class MessagePage(BaseModel):
    items: list[MessageOut]
    total: int
    limit: int
    offset: int


@router.get("", response_model=MessagePage)
def list_messages(
    key: CurrentApiKey,
    db: Db,
    to: Annotated[str | None, Query(max_length=32, description="Number in any accepted format")] = None,
    result: Literal["captured", "rejected"] | None = None,
    delivery_status: Literal["delivered", "failed", "pending"] | None = None,
    template_id: Annotated[str | None, Query(max_length=64, description="DLT template ID")] = None,
    created_after: Annotated[
        datetime | None, Query(description="ISO 8601; without an offset it is read as UTC")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MessagePage:
    """Messages your app sent with this account, newest first. Kept for 7 days."""
    query = inbox.build_filter(
        key["user_id"], to, result, delivery_status, template_id, created_after
    )
    items, total = inbox.list_messages(db, query, limit, offset)
    return MessagePage(items=[message_out(d) for d in items], total=total, limit=limit, offset=offset)


@router.get("/{message_id}", response_model=MessageOut)
def get_message(message_id: str, key: CurrentApiKey, db: Db) -> MessageOut:
    return message_out(inbox.get_message(db, key["user_id"], message_id))


@router.delete("", status_code=204)
def clear_messages(key: CurrentApiKey, db: Db) -> Response:
    """Delete every message in this account's inbox, e.g. at the start of a test run."""
    inbox.clear(db, key["user_id"])
    return Response(status_code=204)
