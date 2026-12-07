from fastapi import APIRouter, Response

from app.api.deps import CurrentApiKey, Db
from app.schemas.templates import TemplateIn, TemplateOut, template_out
from app.services import templates

router = APIRouter(prefix="/v1/templates", tags=["templates"])


@router.post("", status_code=201, response_model=TemplateOut)
def create_template(body: TemplateIn, key: CurrentApiKey, db: Db) -> TemplateOut:
    return template_out(templates.create(db, key["user_id"], body))


@router.get("", response_model=list[TemplateOut])
def list_templates(key: CurrentApiKey, db: Db) -> list[TemplateOut]:
    return [template_out(d) for d in templates.list_for(db, key["user_id"])]


@router.get("/{template_id}", response_model=TemplateOut)
def get_template(template_id: str, key: CurrentApiKey, db: Db) -> TemplateOut:
    return template_out(templates.get(db, key["user_id"], template_id))


@router.put("/{template_id}", response_model=TemplateOut)
def update_template(template_id: str, body: TemplateIn, key: CurrentApiKey, db: Db) -> TemplateOut:
    return template_out(templates.update(db, key["user_id"], template_id, body))


@router.delete("/{template_id}", status_code=204)
def delete_template(template_id: str, key: CurrentApiKey, db: Db) -> Response:
    templates.delete(db, key["user_id"], template_id)
    return Response(status_code=204)
