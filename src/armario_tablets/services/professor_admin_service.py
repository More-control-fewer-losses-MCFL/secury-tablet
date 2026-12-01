from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.exceptions import ProfessorNotFoundError, ProfessorRegistrationConflictError
from armario_tablets.models import Professor
from armario_tablets.repositories.professor_repository import ProfessorRepository
from armario_tablets.schemas.professor_schema import ProfessorCreate, ProfessorUpdate
from armario_tablets.utils.validators import normalize_uid


class ProfessorAdminService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.professors = ProfessorRepository(db)

    def lookup(self, badge_uid: str) -> Professor:
        professor = self.professors.get_by_badge(normalize_uid(badge_uid))
        if professor is None:
            raise ProfessorNotFoundError("Crachá não cadastrado.")
        return professor

    def create(self, data: ProfessorCreate) -> Professor:
        professor = Professor(**data.model_dump())
        try:
            with unit_of_work(self.db):
                self._check_registration(data.registration)
                self.professors.add(professor)
        except IntegrityError:
            raise ProfessorRegistrationConflictError("Matrícula ou crachá já cadastrado.") from None
        return professor

    def update(self, professor_id: int, data: ProfessorUpdate) -> Professor:
        try:
            with unit_of_work(self.db):
                professor = self.professors.get_by_id(professor_id, lock=True)
                if professor is None:
                    raise ProfessorNotFoundError("Professor não cadastrado.")
                self._check_registration(data.registration, professor_id)
                for field, value in data.model_dump(exclude_none=True).items():
                    setattr(professor, field, value)
        except IntegrityError:
            raise ProfessorRegistrationConflictError("Matrícula ou crachá já cadastrado.") from None
        return professor

    def _check_registration(self, registration: str, current_id: int | None = None) -> None:
        owner = self.professors.get_by_registration(registration)
        if owner is not None and owner.id != current_id:
            raise ProfessorRegistrationConflictError("Matrícula já cadastrada.")
