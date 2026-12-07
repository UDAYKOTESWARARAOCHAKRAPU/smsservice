from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    model_config = ConfigDict(json_schema_extra={"examples": [{"name": "CI tests"}]})


class ApiKeyOut(BaseModel):
    id: str
    name: str
    prefix: str
    created_at: datetime
    revoked_at: datetime | None


class ApiKeyCreated(BaseModel):
    id: str
    name: str
    prefix: str
    key: str = Field(description="Shown only once. Store it now.")
    created_at: datetime


def api_key_out(doc: dict) -> ApiKeyOut:
    return ApiKeyOut(id=doc["_id"], **{k: doc[k] for k in ("name", "prefix", "created_at", "revoked_at")})
