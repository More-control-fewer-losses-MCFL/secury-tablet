"""Avisos aos professores: ficam no site e, quando há e-mail de contato, vão por e-mail.

O aviso no site é gravado na mesma transação da mudança que o causou. O e-mail só sai
depois do commit (`deliver_pending`), em segundo plano e sem nunca atrapalhar a operação.
"""

import logging

from sqlalchemy.orm import Session

from armario_tablets.database.session import session_scope, unit_of_work
from armario_tablets.exceptions import NotificationNotFoundError
from armario_tablets.integrations.google_mailer import (
    AppsScriptMailer,
    EmailMessage,
    ResultCallback,
)
from armario_tablets.models import Notification, Professor
from armario_tablets.repositories.notification_repository import NotificationRepository
from armario_tablets.schemas.notification_schema import NotificationListOut, NotificationOut
from armario_tablets.utils.datetime_utils import utcnow

logger = logging.getLogger(__name__)

NO_EMAIL = "NO_EMAIL"  # o professor não tem e-mail de contato
DISABLED = "DISABLED"  # envio de e-mail não configurado no servidor
QUEUED = "QUEUED"
SENT = "SENT"
FAILED = "FAILED"

FOOTER = "\n\nSecury Tablet · aviso automático. Não responda este e-mail."


def record_email_result(notification_id: int, ok: bool) -> None:
    """Guarda se o e-mail saiu. Roda na thread do envio, com uma sessão só dela."""
    with session_scope() as db:
        notification = db.get(Notification, notification_id)
        if notification is not None:
            notification.email_status = SENT if ok else FAILED
            db.commit()


class NotificationService:
    def __init__(
        self,
        db: Session,
        notifications: NotificationRepository,
        mailer: AppsScriptMailer | None = None,
        result_recorder: ResultCallback | None = None,
    ) -> None:
        self._db = db
        self._notifications = notifications
        self._mailer = mailer
        self._recorder = result_recorder
        self._outbox: list[EmailMessage] = []

    def add(
        self,
        professor: Professor,
        *,
        kind: str,
        title: str,
        message: str,
        booking_id: int | None = None,
    ) -> Notification:
        """Grava o aviso (sem commit) e enfileira o e-mail para depois do commit."""
        if not professor.email:
            status = NO_EMAIL
        elif self._mailer is None or not self._mailer.enabled:
            status = DISABLED
        else:
            status = QUEUED
        notification = self._notifications.add(
            Notification(
                professor_id=professor.id,
                kind=kind,
                title=title,
                message=message,
                booking_id=booking_id,
                email_status=status,
            )
        )
        if status == QUEUED:
            self._outbox.append(
                EmailMessage(
                    key=notification.id,
                    to=professor.email,
                    subject=f"[Secury Tablet] {title}",
                    body=message + FOOTER,
                )
            )
        return notification

    def deliver_pending(self) -> None:
        """Chamar depois do commit: dispara os e-mails em segundo plano."""
        messages, self._outbox = self._outbox, []
        if not messages or self._mailer is None:
            return
        try:
            self._mailer.send_in_background(messages, self._recorder)
        except Exception:
            logger.exception("Falha ao preparar o envio de e-mails de aviso.")

    def discard_pending(self) -> None:
        """Descarta e-mails enfileirados quando a transação foi desfeita."""
        self._outbox = []

    # ---------- consulta do professor ----------

    def list_for(self, professor_id: int, *, unread_only: bool = False) -> NotificationListOut:
        return NotificationListOut(
            unread=self._notifications.count_unread(professor_id),
            items=[
                NotificationOut.from_model(n)
                for n in self._notifications.list_for(professor_id, unread_only=unread_only)
            ],
        )

    def mark_read(self, professor_id: int, notification_id: int) -> NotificationOut:
        with unit_of_work(self._db):
            notification = self._notifications.get(notification_id)
            if notification is None or notification.professor_id != professor_id:
                raise NotificationNotFoundError("Aviso não encontrado.")
            if notification.read_at is None:
                notification.read_at = utcnow()
            return NotificationOut.from_model(notification)

    def mark_all_read(self, professor_id: int) -> int:
        with unit_of_work(self._db):
            unread = self._notifications.unread_for(professor_id)
            now = utcnow()
            for notification in unread:
                notification.read_at = now
            return len(unread)
