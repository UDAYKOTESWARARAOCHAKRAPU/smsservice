from fastapi import APIRouter

from app.api.deps import AppSettings, Db
from app.schemas.auth import Credentials, LoginRequest, TokenOut, UserOut
from app.services import accounts

router = APIRouter(prefix="/v1/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: Credentials, db: Db) -> UserOut:
    user = accounts.register(db, body.email, body.password)
    return UserOut(id=user["_id"], email=user["email"])


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, db: Db, settings: AppSettings) -> TokenOut:
    token = accounts.login(db, body.email, body.password, settings)
    return TokenOut(access_token=token, expires_in=settings.jwt_expire_minutes * 60)
