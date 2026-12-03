from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from armario_tablets.models import CheckoutItem, CheckoutSession, ItemStatus, Professor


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
        return list(self._db.scalars(select(Professor).order_by(Professor.name)))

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
        query = select(Professor)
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
