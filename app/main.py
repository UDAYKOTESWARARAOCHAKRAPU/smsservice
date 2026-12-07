"""Run with: uvicorn app.main:create_app --factory"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from pymongo import MongoClient

from app.api import api_keys, auth, health, inbox, sms, templates
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.db.indexes import ensure_indexes


def create_app(settings: Settings | None = None, client: MongoClient | None = None) -> FastAPI:
    settings = settings or get_settings()
    owns_client = client is None
    client = client or MongoClient(settings.mongodb_url, tz_aware=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        ensure_indexes(app.state.db, settings)
        yield
        if owns_client:
            client.close()

    app = FastAPI(lifespan=lifespan)
    app.state.settings = settings
    app.state.db = client[settings.mongodb_db]

    register_error_handlers(app)
    for module in (health, auth, api_keys, templates, sms, inbox):
        app.include_router(module.router)
    return app
