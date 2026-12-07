from typing import Literal

from pydantic import BaseModel

from app.schemas.common import UtcDatetime


class MessageError(BaseModel):
    code: str
    message: str


class MessageOut(BaseModel):
    id: str
    to: str
    header: str | None
    text: str | None
    template_id: str
    result: Literal["captured", "rejected"]
    delivery_status: Literal["delivered", "failed", "pending"] | None
    errors: list[MessageError]
    segments: int | None
    created_at: UtcDatetime


def message_out(doc: dict) -> MessageOut:
    return MessageOut(
        id=doc["_id"],
        to=doc["to"],
        header=doc["header"],
        text=doc["text"],
        template_id=doc["dlt_template_id"],
        result=doc["result"],
        delivery_status=doc["delivery_status"],
        errors=doc["errors"],
        segments=doc["segments"],
        created_at=doc["created_at"],
    )
