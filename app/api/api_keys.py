from fastapi import APIRouter, Response

from app.api.deps import CurrentUser, Db
from app.schemas.api_keys import ApiKeyCreated, ApiKeyIn, ApiKeyOut, api_key_out
from app.services import accounts

router = APIRouter(prefix="/v1/api-keys", tags=["api keys"])


@router.post("", status_code=201, response_model=ApiKeyCreated)
def create_key(body: ApiKeyIn, user: CurrentUser, db: Db) -> ApiKeyCreated:
    doc, key = accounts.create_api_key(db, user["_id"], body.name)
    return ApiKeyCreated(
        id=doc["_id"], name=doc["name"], prefix=doc["prefix"], key=key, created_at=doc["created_at"]
    )


@router.get("", response_model=list[ApiKeyOut])
def list_keys(user: CurrentUser, db: Db) -> list[ApiKeyOut]:
    return [api_key_out(d) for d in accounts.list_api_keys(db, user["_id"])]


@router.delete("/{key_id}", status_code=204)
def revoke_key(key_id: str, user: CurrentUser, db: Db) -> Response:
    accounts.revoke_api_key(db, user["_id"], key_id)
    return Response(status_code=204)
