from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from alembic import command
from anyio import to_thread
from sqlalchemy import event, text
from sqlalchemy.engine import Engine

from app.core.config.settings import get_settings
from app.db.migrate import _build_alembic_config, run_startup_migrations, run_upgrade
from app.db.session import SessionLocal

pytestmark = pytest.mark.integration


def test_account_index_roundtrip(tmp_path):
    path = tmp_path / "indexes.db"
    url = f"sqlite+aiosqlite:///{path}"
    parent = "20261015_010000_add_reset_credit_key_permission"
    revision = "20261205_010000_index_account_lookups"
    expected = {
        "idx_bridge_sessions_account": [("account_id", 0)],
        "idx_automation_runs_account": [("account_id", 0)],
        "idx_report_hourly_account": [("account_id", 0)],
        "idx_additional_usage_account_time": [("account_id", 0), ("recorded_at", 1)],
    }

    def indexes():
        with closing(sqlite3.connect(path)) as db:
            return {
                name: [(row[2], row[3]) for row in db.execute(f"PRAGMA index_xinfo({name})") if row[5]]
                for name in expected
            }

    run_upgrade(url, parent, bootstrap_legacy=False)
    before = indexes()
    assert not any(before.values())
    run_upgrade(url, revision, bootstrap_legacy=False)
    assert indexes() == expected
    command.downgrade(_build_alembic_config(url), parent)
    assert indexes() == before
    run_upgrade(url, revision, bootstrap_legacy=False)
    assert indexes() == expected


@pytest.mark.asyncio
@pytest.mark.skipif(not get_settings().database_url.startswith("postgresql"), reason="PostgreSQL concurrent index DDL")
async def test_postgres_concurrent_account_index_roundtrip(db_setup):
    url = get_settings().database_url
    parent = "20261015_010000_add_reset_credit_key_permission"
    revision = "20261205_010000_index_account_lookups"
    names = {
        "idx_bridge_sessions_account",
        "idx_automation_runs_account",
        "idx_report_hourly_account",
        "idx_additional_usage_account_time",
    }
    await run_startup_migrations(url)
    statements = []

    def record_ddl(conn, cursor, statement, parameters, context, executemany):
        statement = statement.strip()
        if statement.startswith(("CREATE INDEX", "DROP INDEX")):
            statements.append(statement)

    event.listen(Engine, "before_cursor_execute", record_ddl)
    try:
        await to_thread.run_sync(lambda: command.downgrade(_build_alembic_config(url), parent))
        assert set(statements) == {f"DROP INDEX CONCURRENTLY IF EXISTS {name}" for name in names}
        async with SessionLocal() as session:
            # Model an interrupted concurrent build that IF NOT EXISTS would otherwise accept.
            await session.execute(text("CREATE INDEX idx_bridge_sessions_account ON http_bridge_sessions (account_id)"))
            await session.execute(
                text("UPDATE pg_index SET indisvalid=false WHERE indexrelid = 'idx_bridge_sessions_account'::regclass")
            )
            await session.commit()
        statements.clear()
        await to_thread.run_sync(lambda: run_upgrade(url, revision, bootstrap_legacy=False))
        assert {sql.split(" ON ")[0] for sql in statements if sql.startswith("CREATE")} == {
            f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name}" for name in names
        }
        async with SessionLocal() as session:
            valid = await session.scalars(
                text("SELECT indisvalid FROM pg_index WHERE indexrelid = 'idx_bridge_sessions_account'::regclass")
            )
            assert valid.one() is True
    finally:
        event.remove(Engine, "before_cursor_execute", record_ddl)
