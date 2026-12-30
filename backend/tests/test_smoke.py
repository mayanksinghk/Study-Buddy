import os

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings


def test_settings_default_mode() -> None:
    settings = get_settings()
    assert settings.api_v1_prefix == "/api/v1"


async def test_baseline_tables_exist() -> None:
    database_url = os.environ.get("DATABASE_URL")
    assert database_url, "DATABASE_URL must be set to verify migrated schema"

    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
            tables = await conn.run_sync(
                lambda sync_conn: set(inspect(sync_conn).get_table_names())
            )
        assert {"alembic_version", "idempotency_keys", "outbox_events"} <= tables
    finally:
        await engine.dispose()
