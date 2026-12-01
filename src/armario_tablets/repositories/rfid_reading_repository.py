from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from armario_tablets.models.rfid_reading import RfidReading
from armario_tablets.schemas.rfid_schema import ImportedReading


class RfidReadingRepository:
    def __init__(self, db: Session):
        self.db = db

    def recent(self, limit: int) -> list[RfidReading]:
        query = select(RfidReading).order_by(RfidReading.occurred_at.desc(), RfidReading.id.desc())
        return list(self.db.scalars(query.limit(limit)))

    def add_if_new(self, reading: ImportedReading) -> tuple[bool, bool]:
        try:
            with self.db.begin_nested():
                self.db.add(
                    RfidReading(
                        import_key=reading.import_key,
                        event_id=reading.event_id,
                        uid=reading.uid,
                        terminal=reading.terminal,
                        occurred_at=reading.occurred_at,
                    )
                )
                self.db.flush()
            return True, False
        except IntegrityError:
            existing = self.db.scalar(
                select(RfidReading).where(RfidReading.import_key == reading.import_key)
            )
            if existing is None:
                raise
            return False, (existing.uid, existing.terminal) != (reading.uid, reading.terminal)
