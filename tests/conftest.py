from pathlib import Path

import pytest
import pytest_asyncio

from app.config import load_config


TEST_CONFIG_PATH = Path(__file__).parent.parent / "config" / "test.toml"


@pytest.fixture(scope="session")
def test_config():
    return load_config(TEST_CONFIG_PATH)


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
