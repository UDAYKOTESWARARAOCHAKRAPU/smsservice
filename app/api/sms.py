from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentApiKey, Db, get_provider
from app.core.errors import AppError
from app.providers.base import SmsProvider
from app.schemas.messages import MessageOut, message_out
from app.schemas.sms import SendRequest
from app.services.sending import send_sms

router = APIRouter(prefix="/v1/sms", tags=["sms"])


@router.post(
    "/send",
    status_code=201,
    response_model=MessageOut,
    responses={
        422: {
            "description": "Rejected by a DLT check (stored in the inbox; details holds the "
            "message and its errors), or a malformed request (code invalid_request, not stored)."
        }
    },
)
def send(
    body: SendRequest,
    key: CurrentApiKey,
    db: Db,
    provider: Annotated[SmsProvider, Depends(get_provider)],
) -> MessageOut:
    """Validate and capture one SMS. Nothing is sent to a real phone."""
    out = message_out(send_sms(db, key, body, provider))
    if out.result == "rejected":
        raise AppError(
            422,
            "message_rejected",
            "The message failed DLT checks. See details.errors.",
            out.model_dump(),
        )
    return out
