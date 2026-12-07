"""Run with: uvicorn app.main:create_app --factory"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from pymongo import MongoClient

from app.api import api_keys, auth, health, inbox, sms, templates
from app.api.deps import limit_by_ip
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import add_request_logging
from app.core.rate_limit import RateLimiter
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
    app.state.key_limiter = RateLimiter(settings.rate_limit_per_minute)
    app.state.ip_limiter = RateLimiter(settings.rate_limit_per_minute)

    register_error_handlers(app)
    add_request_logging(app)
    app.include_router(health.router)
    # Account routes have no API key, so they are limited per client IP.
    for module in (auth, api_keys):
        app.include_router(module.router, dependencies=[Depends(limit_by_ip)])
    # These are limited per API key through the CurrentApiKey dependency.
    for module in (templates, sms, inbox):
        app.include_router(module.router)
    return app
