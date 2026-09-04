import pytest
import pytest_asyncio
import asyncio


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def mock_db():
    """In-memory Mongo-compatible database for every test. Overrides the
    app's DB dependency so route-level tests never need a real MongoDB
    instance (or to explicitly call connect_db()/run app lifespan)."""
    from mongomock_motor import AsyncMongoMockClient
    from app.main import app
    from app.api.dependencies import get_database

    client = AsyncMongoMockClient()
    db = client["test_db"]

    app.dependency_overrides[get_database] = lambda: db
    yield db
    app.dependency_overrides.pop(get_database, None)
