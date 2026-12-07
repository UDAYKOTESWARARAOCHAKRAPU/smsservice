import os
import uuid

import mongomock
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.core.config import Settings
from app.main import create_app
from tests.helpers import drop_test_database


@pytest.fixture
def settings() -> Settings:
    return Settings(
        jwt_secret="test-secret-that-is-at-least-32-characters",
        mongodb_db=f"sms_test_{uuid.uuid4().hex[:12]}",
    )


@pytest.fixture
def mongo_client():
    url = os.getenv("TEST_MONGODB_URL")
    client = MongoClient(url, tz_aware=False) if url else mongomock.MongoClient()
    yield client
    client.close()


@pytest.fixture
def app(settings, mongo_client):
    application = create_app(settings, client=mongo_client)
    yield application
    drop_test_database(mongo_client, settings.mongodb_db)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db(app):
    return app.state.db
