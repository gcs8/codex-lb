import pytest
from sqlalchemy import func, inspect, select, text

from app.db.models import AuditLog, Base, DashboardAuthProvider, DashboardRoleRecord
from app.db.session import SessionLocal, engine
from app.modules.auth_providers.seed import default_auth_provider_rows
from app.modules.dashboard_roles.seed import preset_role_rows

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


@pytest.mark.parametrize("schema_change", ["none", "column", "ledger", "none"])
async def test_reset_restores_seed_rows_and_identity(db_setup, schema_change):
    async with engine.begin() as conn:
        tables = await conn.run_sync(lambda sync: set(inspect(sync).get_table_names()))
        assert tables == set(Base.metadata.tables)
        columns = await conn.run_sync(lambda sync: inspect(sync).get_columns("audit_logs"))
        assert {column["name"] for column in columns} == set(AuditLog.__table__.columns.keys())
    async with SessionLocal() as session:
        roles = (await session.execute(select(DashboardRoleRecord.id, DashboardRoleRecord.name))).all()
        providers = (await session.execute(select(DashboardAuthProvider.id, DashboardAuthProvider.label))).all()
        assert {role_id: name for role_id, name in roles} == {row["id"]: row["name"] for row in preset_role_rows()}
        assert {provider_id: label for provider_id, label in providers} == {
            row["id"]: row["label"] for row in default_auth_provider_rows()
        }
        assert await session.scalar(select(func.count()).select_from(AuditLog)) == 0
        entry = AuditLog(action="fixture isolation")
        session.add(entry)
        await session.flush()
        assert entry.id == 1
        await session.execute(text("UPDATE dashboard_roles SET name = slug"))
        await session.execute(text("UPDATE dashboard_auth_providers SET label = 'changed'"))
        if schema_change == "column":
            await session.execute(text("ALTER TABLE audit_logs ADD COLUMN fixture_column INTEGER"))
        if schema_change == "ledger":
            await session.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        await session.commit()


def test_sqlite_template_restore_tolerates_open_wal_handle(tmp_path):
    import sqlite3
    from contextlib import closing

    from tests.conftest import _restore_sqlite_template

    template = tmp_path / "template.db"
    target = tmp_path / "target.db"
    with closing(sqlite3.connect(template)) as src:
        src.execute("PRAGMA journal_mode=WAL")
        src.execute("CREATE TABLE sentinels (name TEXT PRIMARY KEY, value TEXT)")
        src.commit()
    with closing(sqlite3.connect(target)) as dst:
        dst.execute("PRAGMA journal_mode=WAL")
        dst.execute("CREATE TABLE sentinels (name TEXT PRIMARY KEY, value TEXT)")
        dst.execute("INSERT INTO sentinels VALUES ('key', 'stale')")
        dst.commit()

    with closing(sqlite3.connect(target)) as dangling:
        assert dangling.execute("SELECT value FROM sentinels").fetchall() == [("stale",)]
        _restore_sqlite_template(template, target)

    with closing(sqlite3.connect(target)) as fresh:
        assert fresh.execute("SELECT value FROM sentinels").fetchall() == []
        fresh.execute("INSERT INTO sentinels VALUES ('key', 'current')")
        fresh.commit()
