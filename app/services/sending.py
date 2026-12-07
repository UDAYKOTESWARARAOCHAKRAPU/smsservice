"""Validate a send request, hand good messages to the provider, store every outcome."""

import uuid

from pymongo.database import Database

from app.core.clock import next_seq, utcnow
from app.providers.base import OutgoingSms, SmsProvider
from app.schemas.sms import SendRequest
from app.validation.errors import ValidationFailure
from app.validation.phone import normalize_indian_mobile
from app.validation.segments import count_segments
from app.validation.template import match, render


def _err(failure: ValidationFailure) -> dict:
    return {"code": failure.code, "message": failure.message}


def send_sms(db: Database, api_key: dict, req: SendRequest, provider: SmsProvider) -> dict:
    errors: list[dict] = []

    try:
        to = normalize_indian_mobile(req.to)
    except ValidationFailure as f:
        errors.append(_err(f))
        to = req.to[:32]

    template = db.templates.find_one(
        {"user_id": api_key["user_id"], "dlt_template_id": req.template_id}
    )
    text = req.message
    if template is None:
        errors.append({
            "code": "template_not_found",
            "message": "No template with this DLT template ID exists in your account.",
        })
    elif not template["is_active"]:
        errors.append({"code": "template_inactive", "message": "This template is marked inactive."})
    else:
        try:
            if req.variables is not None:
                text = render(template["content"], req.variables)
            else:
                match(template["content"], req.message)
        except ValidationFailure as f:
            errors.append(_err(f))

    doc = {
        "_id": str(uuid.uuid4()),
        "user_id": api_key["user_id"],
        "api_key_id": api_key["_id"],
        "dlt_template_id": req.template_id[:30],
        "to": to,
        "header": template["header"] if template else None,
        "text": text,
        "errors": errors,
        "created_at": utcnow(),
        "seq": next_seq(),
    }

    if errors:
        doc.update(result="rejected", delivery_status=None, segments=None)
    else:
        result = provider.send(
            OutgoingSms(
                to=to,
                header=template["header"],
                text=text,
                dlt_template_id=template["dlt_template_id"],
                pe_id=template["pe_id"],
            )
        )
        doc.update(result="captured", delivery_status=result.delivery_status,
                   segments=count_segments(text))

    db.messages.insert_one(doc)
    return doc
