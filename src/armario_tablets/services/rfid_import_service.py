from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.repositories.rfid_reading_repository import RfidReadingRepository
from armario_tablets.schemas.rfid_schema import ImportedReading, RfidImportResult


def import_rfid_readings(
    db: Session, readings: list[ImportedReading], rejected: int
) -> RfidImportResult:
    repository = RfidReadingRepository(db)
    result = RfidImportResult(rejected=rejected)
    with unit_of_work(db):
        # Writers acquire unique-key locks in the same order across concurrent imports.
        for reading in sorted(readings, key=lambda item: item.import_key):
            added, conflict = repository.add_if_new(reading)
            if added:
                result.imported += 1
            elif conflict:
                result.rejected += 1
            else:
                result.duplicate += 1
    return result
