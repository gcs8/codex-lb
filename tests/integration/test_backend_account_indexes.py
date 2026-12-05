from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from alembic import command

from app.db.migrate import _build_alembic_config, run_upgrade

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
