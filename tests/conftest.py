import os

# Configure the app for tests BEFORE importing it: in-memory SQLite, in-memory queue.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["QUEUE_BACKEND"] = "memory"
os.environ["PASSWORD_HASH_ITERATIONS"] = "1000"
os.environ["PROVIDER_AUTO_CALLBACK"] = "false"
os.environ["MANDATE_TTL_SECONDS"] = "900"

import pytest
from fastapi.testclient import TestClient

from app.db import engine
from app.main import app
from app.models import Base
from app.queueing import get_queue


@pytest.fixture(autouse=True)
def clean_state():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    get_queue().clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)
