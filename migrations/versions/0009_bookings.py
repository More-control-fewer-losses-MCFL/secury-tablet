"""Agendamento de tablets por dia e turno."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("professor_id", sa.Integer(), nullable=False),
        sa.Column("booking_date", sa.Date(), nullable=False),
        sa.Column("slot", sa.String(3), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(200), nullable=False),
        sa.Column("class_name", sa.String(100), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("created_by", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('SCHEDULED','FULFILLED','CANCELLED')",
            name=op.f("ck_bookings_status_valid"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_bookings_quantity_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bookings")),
        sa.ForeignKeyConstraint(
            ["professor_id"], ["professors.id"], name=op.f("fk_bookings_professor_id_professors")
        ),
    )
    op.create_index("ix_bookings_booking_date", "bookings", ["booking_date"], unique=False)
    op.create_index("ix_bookings_professor_id", "bookings", ["professor_id"], unique=False)

    op.add_column("checkout_sessions", sa.Column("booking_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_checkout_sessions_booking_id_bookings"),
        "checkout_sessions",
        "bookings",
        ["booking_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_checkout_sessions_booking_id_bookings", "checkout_sessions", type_="foreignkey"
    )
    op.drop_column("checkout_sessions", "booking_id")
    op.drop_table("bookings")
