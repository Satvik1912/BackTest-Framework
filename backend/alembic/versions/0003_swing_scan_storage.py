"""saved prices and results for the swing scan

Revision ID: 0003_swing_scan_storage
Revises: 0002_multi_symbol_results
Create Date: 2026-12-27

One row per stock and one row per Nifty list. Both are overwritten in place, so
the tables stay the same size however often scans run.
"""
from alembic import op

revision = "0003_swing_scan_storage"
down_revision = "0002_multi_symbol_results"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS swing_prices (
            symbol TEXT PRIMARY KEY,
            chart_gz BYTEA NOT NULL,
            fetched_at TIMESTAMPTZ NOT NULL
        );
    """)
    op.execute("""
        CREATE TABLE IF NOT EXISTS swing_scans (
            index_key TEXT PRIMARY KEY,
            result JSONB NOT NULL,
            finished_at TIMESTAMPTZ NOT NULL
        );
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS swing_scans;")
    op.execute("DROP TABLE IF EXISTS swing_prices;")
