"""Manutenção de tablets: motivo, data de saída e data prevista de devolução."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tablets", sa.Column("maintenance_reason", sa.String(200), nullable=True))
    op.add_column("tablets", sa.Column("maintenance_starts_on", sa.Date(), nullable=True))
    op.add_column("tablets", sa.Column("maintenance_return_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("tablets", "maintenance_return_on")
    op.drop_column("tablets", "maintenance_starts_on")
    op.drop_column("tablets", "maintenance_reason")
