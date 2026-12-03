"""Motivo e início da manutenção de cada tablet."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tablets", sa.Column("maintenance_reason", sa.String(200), nullable=True))
    op.add_column(
        "tablets", sa.Column("maintenance_since", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("tablets", "maintenance_since")
    op.drop_column("tablets", "maintenance_reason")
