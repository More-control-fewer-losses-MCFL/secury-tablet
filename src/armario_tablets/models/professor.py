from datetime import datetime
from secrets import token_urlsafe

from sqlalchemy import Boolean, DateTime, String, true
from sqlalchemy.orm import Mapped, mapped_column

from armario_tablets.database.base import Base
from armario_tablets.utils.datetime_utils import utcnow

INITIAL_RFID_REVISION = "initial"
REMOVED_NAME = "Usuário removido"


class Professor(Base):
    __tablename__ = "professors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    registration: Mapped[str] = mapped_column(String(30), unique=True)  # matrícula
    badge_uid: Mapped[str] = mapped_column(String(32), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    rfid_revision: Mapped[str] = mapped_column(
        String(64), default=INITIAL_RFID_REVISION, server_default=INITIAL_RFID_REVISION
    )
    # E-mail de contato para avisos do sistema. Não é o login do site.
    email: Mapped[str | None] = mapped_column(String(254))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Preenchido quando o admin exclui o cadastro (dados pessoais são apagados; as linhas do
    # histórico de retiradas continuam, como "Usuário removido").
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def anonymize(self) -> None:
        """Apaga os dados pessoais e bloqueia o acesso. Não desfaz."""
        self.name = REMOVED_NAME
        self.registration = f"removido-{self.id}"
        self.badge_uid = f"REMOVIDO-{self.id}"
        self.email = None
        self.active = False
        self.rfid_revision = token_urlsafe(24)
        self.deleted_at = utcnow()

    def update_registration(self, *, name: str, registration: str) -> None:
        self.name = name
        self.registration = registration

    def set_badge(self, badge_uid: str) -> None:
        if badge_uid != self.badge_uid:
            self.badge_uid = badge_uid
            self.rfid_revision = token_urlsafe(24)

    def set_active(self, active: bool) -> None:
        if self.active and not active:
            self.rfid_revision = token_urlsafe(24)
        self.active = active
