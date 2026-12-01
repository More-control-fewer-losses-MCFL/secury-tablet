"""Persist raw cart RFID readings imported from Google Sheets."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rfid_readings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("import_key", sa.String(64), nullable=False),
        sa.Column("event_id", sa.String(64), nullable=True),
        sa.Column("uid", sa.String(32), nullable=False),
        sa.Column("terminal", sa.String(120), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("import_key", name="uq_rfid_readings_import_key"),
    )
    op.create_index("ix_rfid_readings_occurred_at", "rfid_readings", ["occurred_at", "id"])


def downgrade() -> None:
    op.drop_table("rfid_readings")
