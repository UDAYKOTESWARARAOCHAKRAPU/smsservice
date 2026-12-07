"""One log line per request: method, path, status, duration.

Never log bodies, query strings or headers: they hold phone numbers, OTPs,
passwords and keys.
"""

import logging
import time

from fastapi import FastAPI, Request

logger = logging.getLogger("app.request")


def add_request_logging(app: FastAPI) -> None:
    @app.middleware("http")
    async def _log_request(request: Request, call_next):
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            ms = (time.perf_counter() - start) * 1000
            logger.info("%s %s %s %.1fms", request.method, request.url.path, status, ms)
