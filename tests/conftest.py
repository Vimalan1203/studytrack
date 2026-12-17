import os
import tempfile

# Must run before `backend` is imported: the engine reads DATABASE_URL at import time.
_TEST_DB = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["AI_MODE"] = "mock"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.database import Base, engine  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture()
def client():
    # Clean tables for every test; the app's startup hook re-seeds the sample roster.
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
