from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.exceptions import (
    InvalidUidError,
    ProfessorDeletionBlockedError,
    ProfessorEmailRequiredError,
    ProfessorNotFoundError,
    ProfessorRegistrationConflictError,
)
from armario_tablets.models import Booking, BookingStatus, Notification, Professor
from armario_tablets.repositories.professor_credential_repository import (
    ProfessorCredentialRepository,
)
from armario_tablets.repositories.professor_repository import ProfessorRepository
from armario_tablets.schemas.professor_schema import (
    ProfessorActiveChange,
    ProfessorAdminDetail,
    ProfessorAdminSummary,
    ProfessorBadgeReplacement,
    ProfessorCreate,
    ProfessorDeletion,
    ProfessorOut,
    ProfessorProfile,
    ProfessorSearch,
    ProfessorSearchPage,
    ProfessorUpdate,
)
from armario_tablets.utils.datetime_utils import utcnow
from armario_tablets.utils.validators import mask_uid, normalize_uid

PAGE_SIZE = 25


class ProfessorAdminService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.professors = ProfessorRepository(db)

    def lookup(self, badge_uid: str) -> Professor:
        professor = self.professors.get_by_badge(normalize_uid(badge_uid))
        if professor is None:
            raise ProfessorNotFoundError("Crachá não cadastrado.")
        return professor

    def search(self, params: ProfessorSearch) -> ProfessorSearchPage:
        term = params.query.strip()
        try:
            badge_uid = normalize_uid(term)
        except InvalidUidError:
            badge_uid = None
        results = self.professors.search(
            term, badge_uid, params.active, offset=params.offset, limit=PAGE_SIZE + 1
        )
        return ProfessorSearchPage(
            items=[self._summary(professor) for professor in results[:PAGE_SIZE]],
            has_more=len(results) > PAGE_SIZE,
            matched_badge_id=(
                results[0].id if results and results[0].badge_uid == badge_uid else None
            ),
        )

    def detail(self, professor_id: int) -> ProfessorAdminDetail:
        professor = self._get(professor_id)
        credential = ProfessorCredentialRepository(self.db).get_by_professor(professor.id)
        return ProfessorAdminDetail(
            **self._summary(professor).model_dump(),
            username=credential.username if credential is not None else None,
            pending_tablets=self.professors.pending_tablets(professor.id),
            badge_revision=professor.rfid_revision,
        )

    def create(self, data: ProfessorCreate) -> Professor:
        if data.email is None:
            raise ProfessorEmailRequiredError("Informe o e-mail de contato do professor.")
        professor = Professor(**data.model_dump())
        try:
            with unit_of_work(self.db):
                self._check_registration(data.registration)
                self.professors.add(professor)
        except IntegrityError:
            raise ProfessorRegistrationConflictError("Matrícula ou crachá já cadastrado.") from None
        return professor

    def update(self, professor_id: int, data: ProfessorProfile | ProfessorUpdate) -> Professor:
        try:
            with unit_of_work(self.db):
                professor = self._get(professor_id, lock=True)
                self._check_registration(data.registration, professor_id)
                professor.update_registration(name=data.name, registration=data.registration)
                if "email" in data.model_fields_set:
                    professor.email = data.email
                if isinstance(data, ProfessorUpdate):
                    if data.badge_uid is not None:
                        professor.set_badge(data.badge_uid)
                    professor.set_active(data.active)
        except IntegrityError:
            raise ProfessorRegistrationConflictError("Matrícula ou crachá já cadastrado.") from None
        return professor

    def replace_badge(self, professor_id: int, data: ProfessorBadgeReplacement) -> None:
        try:
            with unit_of_work(self.db):
                professor = self._get(professor_id, lock=True)
                if professor.rfid_revision != data.badge_revision:
                    raise ProfessorRegistrationConflictError(
                        "O crachá ou a situação mudou. Reabra a ficha para confirmar."
                    )
                professor.set_badge(data.badge_uid)
        except IntegrityError:
            raise ProfessorRegistrationConflictError(
                "Esse crachá já está vinculado a outro cadastro."
            ) from None

    def change_active(self, professor_id: int, data: ProfessorActiveChange) -> None:
        with unit_of_work(self.db):
            professor = self._get(professor_id, lock=True)
            if professor.active != data.expected_active or (
                not data.active
                and self.professors.pending_tablets(professor.id) != data.expected_pending_tablets
            ):
                raise ProfessorRegistrationConflictError(
                    "A situação ou as pendências mudaram. Reabra a ficha para confirmar."
                )
            professor.set_active(data.active)

    def delete(self, professor_id: int, data: ProfessorDeletion) -> None:
        """Exclui o cadastro: apaga dados pessoais e login, mantém o histórico anônimo."""
        with unit_of_work(self.db):
            professor = self._get(professor_id, lock=True)
            if professor.registration.casefold() != data.registration.casefold():
                raise ProfessorRegistrationConflictError(
                    "A matrícula digitada não confere com a do cadastro."
                )
            pending = self.professors.pending_tablets(professor.id)
            if pending:
                raise ProfessorDeletionBlockedError(
                    f"{professor.name} ainda está com {pending} tablet(s) retirado(s). "
                    "Registre a devolução antes de excluir."
                )
            if self.professors.has_open_session(professor.id):
                raise ProfessorDeletionBlockedError(
                    f"{professor.name} tem uma retirada em andamento. Aguarde ou cancele antes."
                )
            credentials = ProfessorCredentialRepository(self.db)
            credential = credentials.get_by_professor(professor.id, lock=True)
            if credential is not None:
                self.db.delete(credential)
            # Reservas ainda não retiradas deixam de existir e liberam os tablets.
            reserved = self.db.scalars(
                select(Booking).where(
                    Booking.professor_id == professor.id,
                    Booking.status == BookingStatus.SCHEDULED,
                )
            )
            for booking in reserved:
                booking.status = BookingStatus.CANCELLED
                booking.cancelled_at = utcnow()
                booking.adjustment_note = "Cancelada: usuário excluído."
            self.db.execute(delete(Notification).where(Notification.professor_id == professor.id))
            professor.anonymize()

    def _get(self, professor_id: int, *, lock: bool = False) -> Professor:
        professor = self.professors.get_by_id(professor_id, lock=lock)
        if professor is None or professor.is_deleted:
            raise ProfessorNotFoundError("Professor não cadastrado.")
        return professor

    @staticmethod
    def _summary(professor: Professor) -> ProfessorAdminSummary:
        return ProfessorAdminSummary(
            **ProfessorOut.model_validate(professor).model_dump(),
            masked_badge=mask_uid(professor.badge_uid),
            email=professor.email,
        )

    def _check_registration(self, registration: str, current_id: int | None = None) -> None:
        owner = self.professors.get_by_registration(registration)
        if owner is not None and owner.id != current_id:
            raise ProfessorRegistrationConflictError("Matrícula já cadastrada.")
