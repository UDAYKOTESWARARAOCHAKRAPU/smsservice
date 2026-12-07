import uuid

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.clock import next_seq, utcnow
from app.core.errors import AppError
from app.schemas.templates import TemplateIn
from app.validation.dlt import check_category, check_content, check_dlt_id, check_header
from app.validation.errors import ValidationFailure


def _invalid(failure: ValidationFailure, field: str) -> AppError:
    return AppError(422, failure.code, failure.message, {"field": field})


def _validated_fields(body: TemplateIn) -> dict:
    checks = [
        ("category", lambda: check_category(body.category)),
        ("header", lambda: check_header(body.category, body.header)),
        ("pe_id", lambda: check_dlt_id(body.pe_id, "pe_id")),
        ("dlt_template_id", lambda: check_dlt_id(body.dlt_template_id, "template_id")),
        ("content", lambda: check_content(body.content)),
    ]
    out = {"name": body.name, "is_active": body.is_active}
    for field, check in checks:
        try:
            out[field] = check()
        except ValidationFailure as f:
            raise _invalid(f, field)
    return out


def _exists() -> AppError:
    return AppError(409, "template_exists", "This account already has a template with that DLT template ID.")


def _not_found() -> AppError:
    return AppError(404, "not_found", "Template not found.")


def create(db: Database, user_id: str, body: TemplateIn) -> dict:
    now = utcnow()
    doc = {
        "_id": str(uuid.uuid4()),
        "user_id": user_id,
        **_validated_fields(body),
        "created_at": now,
        "updated_at": now,
        "seq": next_seq(),
    }
    try:
        db.templates.insert_one(doc)
    except DuplicateKeyError:
        raise _exists()
    return doc


def list_for(db: Database, user_id: str) -> list[dict]:
    return list(db.templates.find({"user_id": user_id}).sort("seq", -1))


def get(db: Database, user_id: str, template_id: str) -> dict:
    doc = db.templates.find_one({"_id": template_id, "user_id": user_id})
    if doc is None:
        raise _not_found()
    return doc


def update(db: Database, user_id: str, template_id: str, body: TemplateIn) -> dict:
    get(db, user_id, template_id)
    fields = {**_validated_fields(body), "updated_at": utcnow()}
    try:
        db.templates.update_one({"_id": template_id, "user_id": user_id}, {"$set": fields})
    except DuplicateKeyError:
        raise _exists()
    return get(db, user_id, template_id)


def delete(db: Database, user_id: str, template_id: str) -> None:
    if db.templates.delete_one({"_id": template_id, "user_id": user_id}).deleted_count == 0:
        raise _not_found()
