"""Revoke professor RFID sessions on a badge replacement or deactivation."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "professors",
        sa.Column("rfid_revision", sa.String(64), nullable=False, server_default="initial"),
    )


def downgrade() -> None:
    op.drop_column("professors", "rfid_revision")
