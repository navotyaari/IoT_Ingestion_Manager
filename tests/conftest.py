from pathlib import Path

import pytest
import pytest_asyncio

from app.config import load_config


TEST_CONFIG_PATH = Path(__file__).parent.parent / "config" / "test.toml"


@pytest.fixture(scope="session")
def test_config():
    return load_config(TEST_CONFIG_PATH)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest_asyncio.fixture
async def redis_client(test_config):
    # Real Redis against db 1; FLUSHDB between tests so state is isolated.
    import redis.asyncio as redis_async

    client = redis_async.from_url(
        test_config.redis.url, db=test_config.redis.db, decode_responses=False
    )
    await client.flushdb()
    try:
        yield client
    finally:
        await client.flushdb()
        await client.aclose()


@pytest.fixture
def client(test_config):
    # Full TestClient wiring; relies on real Redis db 1 via test.toml.
    from fastapi.testclient import TestClient

    from app.__main__ import create_app

    app = create_app(test_config)
    with TestClient(app) as test_client:
        yield test_client
