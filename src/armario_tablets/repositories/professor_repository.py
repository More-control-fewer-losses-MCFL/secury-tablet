from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from armario_tablets.models import (
    CheckoutItem,
    CheckoutSession,
    ItemStatus,
    Professor,
    ProfessorCredential,
)
from armario_tablets.models.checkout_session import IN_FLIGHT_STATUSES


class ProfessorRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, professor_id: int, *, lock: bool = False) -> Professor | None:
        return self._db.get(Professor, professor_id, with_for_update=lock, populate_existing=lock)

    def get_by_badge(self, badge_uid: str, *, lock: bool = False) -> Professor | None:
        query = select(Professor).where(Professor.badge_uid == badge_uid)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self._db.scalar(query)

    def list_all(self) -> list[Professor]:
        return list(
            self._db.scalars(
                select(Professor).where(Professor.deleted_at.is_(None)).order_by(Professor.name)
            )
        )

    def list_with_usernames(self) -> list[tuple[Professor, str | None]]:
        """Professores ativos no cadastro (não excluídos) e o usuário de login, se houver.

        Devolve só o nome de usuário: a senha e o hash nunca saem do repositório de login.
        """
        query = (
            select(Professor, ProfessorCredential.username)
            .outerjoin(ProfessorCredential, ProfessorCredential.professor_id == Professor.id)
            .where(Professor.deleted_at.is_(None))
            .order_by(Professor.name, Professor.id)
        )
        return [(professor, username) for professor, username in self._db.execute(query)]

    def add(self, professor: Professor) -> Professor:
        self._db.add(professor)
        self._db.flush()
        return professor

    def get_by_registration(self, registration: str, *, lock: bool = False) -> Professor | None:
        query = select(Professor).where(func.lower(Professor.registration) == registration.lower())
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self._db.scalar(query)

    def search(
        self, term: str, badge_uid: str | None, active: bool | None, *, offset: int, limit: int
    ) -> list[Professor]:
        query = select(Professor).where(Professor.deleted_at.is_(None))
        if term:
            matches = [
                Professor.name.icontains(term, autoescape=True),
                Professor.registration.icontains(term, autoescape=True),
            ]
            if badge_uid is not None:
                badge_match = Professor.badge_uid == badge_uid
                matches.append(badge_match)
                query = query.order_by(case((badge_match, 0), else_=1))
            query = query.where(or_(*matches))
        if active is not None:
            query = query.where(Professor.active == active)
        query = query.order_by(Professor.name, Professor.id).offset(offset).limit(limit)
        return list(self._db.scalars(query))

    def has_open_session(self, professor_id: int) -> bool:
        """Retirada em andamento (pedida e ainda não concluída) do professor."""
        query = (
            select(func.count())
            .select_from(CheckoutSession)
            .where(
                CheckoutSession.professor_id == professor_id,
                CheckoutSession.status.in_(IN_FLIGHT_STATUSES),
            )
        )
        return (self._db.scalar(query) or 0) > 0

    def pending_tablets(self, professor_id: int) -> int:
        query = (
            select(func.count())
            .select_from(CheckoutItem)
            .join(CheckoutSession)
            .where(
                CheckoutSession.professor_id == professor_id,
                CheckoutItem.status == ItemStatus.ACTIVE,
            )
        )
        return self._db.scalar(query) or 0
