import uuid

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.clock import utcnow
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    API_KEY_DISPLAY_LENGTH,
    DUMMY_PASSWORD_HASH,
    create_access_token,
    generate_api_key,
    hash_api_key,
    hash_password,
    verify_password,
)


def register(db: Database, email: str, password: str) -> dict:
    user = {
        "_id": str(uuid.uuid4()),
        "email": email.lower(),
        "password_hash": hash_password(password),
        "created_at": utcnow(),
    }
    try:
        db.users.insert_one(user)
    except DuplicateKeyError:
        raise AppError(409, "email_taken", "An account with this email already exists.")
    return user


def login(db: Database, email: str, password: str, settings: Settings) -> str:
    user = db.users.find_one({"email": email.lower()})
    if user is None:
        verify_password(DUMMY_PASSWORD_HASH, password)
        ok = False
    else:
        ok = verify_password(user["password_hash"], password)
    if not ok:
        raise AppError(401, "invalid_credentials", "The email or password is incorrect.")
    return create_access_token(user["_id"], settings)


def create_api_key(db: Database, user_id: str, name: str) -> tuple[dict, str]:
    key = generate_api_key()
    doc = {
        "_id": str(uuid.uuid4()),
        "user_id": user_id,
        "name": name,
        "prefix": key[:API_KEY_DISPLAY_LENGTH],
        "key_hash": hash_api_key(key),
        "created_at": utcnow(),
        "revoked_at": None,
    }
    db.api_keys.insert_one(doc)
    return doc, key


def list_api_keys(db: Database, user_id: str) -> list[dict]:
    return list(db.api_keys.find({"user_id": user_id}).sort("created_at", -1))


def revoke_api_key(db: Database, user_id: str, key_id: str) -> None:
    doc = db.api_keys.find_one({"_id": key_id, "user_id": user_id})
    if doc is None:
        raise AppError(404, "not_found", "API key not found.")
    if doc["revoked_at"] is None:
        db.api_keys.update_one({"_id": key_id}, {"$set": {"revoked_at": utcnow()}})


def find_active_api_key(db: Database, key: str) -> dict | None:
    return db.api_keys.find_one({"key_hash": hash_api_key(key), "revoked_at": None})
