from datetime import datetime

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from armario_tablets.database.base import Base


class RfidReading(Base):
    """Leitura bruta do carrinho, independente das movimentações do armário."""

    __tablename__ = "rfid_readings"
    __table_args__ = (Index("ix_rfid_readings_occurred_at", "occurred_at", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    import_key: Mapped[str] = mapped_column(String(64), unique=True)
    event_id: Mapped[str | None] = mapped_column(String(64))
    uid: Mapped[str] = mapped_column(String(32))
    terminal: Mapped[str] = mapped_column(String(120))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
