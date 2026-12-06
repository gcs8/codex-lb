import os
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.db.migrate import _build_alembic_config, run_upgrade
from app.db.migration_url import to_sync_database_url

pytestmark = pytest.mark.integration
PARENT = "20261205_010000_index_account_lookups"
REVISION = "20261206_000000_add_allowance_credits"
TABLES = (
    "account_usage_rollups",
    "api_key_usage_rollups",
    "request_usage_hourly_rollups",
    "request_demand_quarter_rollups",
    "request_report_hourly_rollups",
)


def test_backfill_retained_requests_and_folded_history(tmp_path):
    # Optional URL must point to an empty disposable database owned by this test.
    url = os.environ.get("ALLOWANCE_MIGRATION_TEST_URL") or f"sqlite:///{tmp_path / 'allowance.db'}"
    run_upgrade(url, PARENT, bootstrap_legacy=False)
    engine = create_engine(to_sync_database_url(url))
    requested = datetime(2026, 10, 12, 1)
    values = {
        "t": requested,
        "end": requested + timedelta(hours=1),
        "epoch": int(requested.replace(tzinfo=UTC).timestamp()),
        "nil": "\x1f",
        "blob": b"fixture",
    }
    with engine.begin() as conn:

        def insert(table, columns, sql_values):
            conn.execute(text(f"INSERT INTO {table} ({columns}) VALUES ({sql_values})"), values)

        insert(
            "accounts",
            "id,email,plan_type,access_token_encrypted,refresh_token_encrypted,id_token_encrypted,last_refresh,status,codex_installation_id",
            "'a','a@example.com','plus',:blob,:blob,:blob,:t,'active','fixture'",
        )
        insert("api_keys", "id,name,key_hash,key_prefix,is_active,created_at", "'k','k','k','k',true,:t")
        for tier, output in [("NULL", "0"), ("'fast'", "NULL")]:
            insert(
                "request_logs",
                "account_id,api_key_id,request_id,requested_at,model,status,input_tokens,output_tokens,reasoning_tokens,service_tier,cost_usd",
                "'a','k','dup',:t,'gpt-6.1-sol','success',300000," + output + ",0," + tier + ",123",
            )
            if tier == "NULL":
                # The winning duplicate is on the next migration page.
                conn.execute(
                    text(
                        "INSERT INTO request_logs (request_id,requested_at,model,status) "
                        "VALUES (:request,:at,'unknown','error')"
                    ),
                    [{"request": f"padding-{i}", "at": requested} for i in range(400)],
                )
        insert("request_logs", "request_id,requested_at,model,status", "'missing',:t,'unknown','error'")
        conn.execute(
            text(
                "UPDATE account_usage_rollup_state SET folded_through=:end, hourly_folded_through=:end, "
                "reports_folded_through=:end"
            ),
            values,
        )
        insert(TABLES[0], "account_id", "'a'")
        insert(TABLES[1], "api_key_id", "'k'")
        for tier in (":nil", "'fast'"):
            insert(
                TABLES[2],
                "bucket_epoch,account_id,api_key_id,model,service_tier,request_kind,is_deleted",
                ":epoch,'a','k','gpt-6.1-sol'," + tier + ",'normal',false",
            )
        insert(
            TABLES[3],
            "slot_epoch,account_id,api_key_id,model,reasoning_effort,request_kind,status,is_deleted",
            ":epoch,'a','k','gpt-6.1-sol',:nil,'normal','success',false",
        )
        insert(
            TABLES[4],
            "bucket_epoch,account_id,api_key_id,model,useragent_group,conversation_id,first_requested_at",
            ":epoch,'a','k','gpt-6.1-sol',:nil,:nil,:t",
        )

    config = _build_alembic_config(url)
    for _ in range(2):
        run_upgrade(url, REVISION, bootstrap_legacy=False)
        with engine.connect() as conn:
            assert conn.execute(
                text(
                    "SELECT allowance_credits, cost_usd FROM request_logs "
                    "WHERE request_id IN ('dup','missing') ORDER BY id"
                )
            ).all() == [
                (15, 123),
                (37.5, 123),
                (None, None),
            ]
            for table, expected in zip(TABLES, (37.5, 52.5, 52.5, 52.5, 52.5), strict=True):
                assert conn.scalar(text(f"SELECT sum(allowance_credits) FROM {table}")) == pytest.approx(expected)
        # Retry an interrupted migration after its data pages have committed.
        command.stamp(config, PARENT)
        run_upgrade(url, REVISION, bootstrap_legacy=False)
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT allowance_credits FROM api_key_usage_rollups")) == pytest.approx(52.5)
        command.downgrade(config, PARENT)
        for table in ("request_logs", *TABLES):
            assert "allowance_credits" not in {c["name"] for c in inspect(engine).get_columns(table)}
    engine.dispose()


def test_weekly_calibration_migration_preserves_allowance_and_manual_override(tmp_path):
    url = os.environ.get("ALLOWANCE_MIGRATION_TEST_URL") or f"sqlite:///{tmp_path / 'weekly.db'}"
    run_upgrade(url, REVISION, bootstrap_legacy=False)
    engine = create_engine(to_sync_database_url(url))
    parent = _build_alembic_config(url)
    now = datetime(2026, 11, 1)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO accounts (id,email,plan_type,access_token_encrypted,refresh_token_encrypted,"
                    "id_token_encrypted,last_refresh,status,codex_installation_id,quota_tier_multiplier,"
                    "quota_tier_multiplier_expires_at) VALUES ('weekly','weekly@example.test','pro',:b,:b,:b,"
                    ":t,'active','weekly-fixture',20,:t)"
                ),
                {"t": now, "b": b"fixture"},
            )
            conn.execute(
                text(
                    "INSERT INTO request_logs (account_id,request_id,model,status,allowance_credits)"
                    " VALUES ('weekly','weekly-fixture','fixture','success',123)"
                )
            )
        for _ in range(2):
            run_upgrade(url, "20261206_010000_add_calibrated_weekly_capacity", bootstrap_legacy=False)
            with engine.connect() as conn:
                assert conn.execute(
                    text(
                        "SELECT allowance_credits, allowance_rule_version FROM request_logs "
                        "WHERE request_id='weekly-fixture'"
                    )
                ).one() == (123, "2026-10-11")
                assert (
                    conn.scalar(text("SELECT calibrated_weekly_capacity_credits FROM accounts WHERE id='weekly'"))
                    is None
                )
            command.downgrade(parent, REVISION)
            assert not any(c["name"].startswith("calibrated_weekly_") for c in inspect(engine).get_columns("accounts"))
            with engine.connect() as conn:
                multiplier, expiry = conn.execute(
                    text(
                        "SELECT quota_tier_multiplier,quota_tier_multiplier_expires_at FROM accounts WHERE id='weekly'"
                    )
                ).one()
                assert multiplier == 20 and str(expiry) == str(now)
    finally:
        engine.dispose()
