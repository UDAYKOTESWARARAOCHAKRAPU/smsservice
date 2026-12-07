from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.mongo import get_db
from app.providers.base import SmsProvider
from app.providers.capture import CaptureProvider
from app.services.accounts import find_active_api_key

_bearer = HTTPBearer(auto_error=False, description="JWT from POST /v1/auth/login")
_api_key_header = APIKeyHeader(
    name="X-API-Key", auto_error=False, description="API key from POST /v1/api-keys"
)


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


Db = Annotated[Database, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_app_settings)]


def current_user(
    db: Db,
    settings: AppSettings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict:
    if credentials is None:
        raise AppError(401, "invalid_token", "The access token is missing, invalid or expired.")
    user_id = decode_access_token(credentials.credentials, settings)
    user = db.users.find_one({"_id": user_id})
    if user is None:
        raise AppError(401, "invalid_token", "The access token is missing, invalid or expired.")
    return user


def current_api_key(db: Db, key: Annotated[str | None, Depends(_api_key_header)]) -> dict:
    doc = find_active_api_key(db, key) if key else None
    if doc is None:
        raise AppError(
            401, "invalid_api_key", "Send a valid, unrevoked API key in the X-API-Key header."
        )
    return doc


def get_provider() -> SmsProvider:
    return CaptureProvider()


CurrentUser = Annotated[dict, Depends(current_user)]
CurrentApiKey = Annotated[dict, Depends(current_api_key)]
