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


DESCRIPTION = """
Check that your application sends the right SMS, without sending any.

Messages sent to this API are **never sent to a real phone**. Each one is checked
against your DLT template and stored in a test inbox for 7 days.

**Getting started**
1. `POST /v1/auth/register`, then `POST /v1/auth/login` to get a token.
2. Click **Authorize**, paste the token under *HTTPBearer*, then `POST /v1/api-keys`.
3. Paste the key under *APIKeyHeader*. Add a template with `POST /v1/templates`.
4. `POST /v1/sms/send`, then read the result from `GET /v1/test/messages`.

**Simulated delivery:** `9000000002` fails, `9000000003` stays pending, any other
valid number is delivered.

The DLT format checks here come from general knowledge and have not been verified
against current TRAI or operator documents. Passing them is not DLT approval.
"""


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

    app = FastAPI(
        title="SMS Test Inbox API",
        version="0.1.0",
        description=DESCRIPTION,
        lifespan=lifespan,
    )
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
