from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel


class RfidReadingOut(BaseModel):
    event_id: str | None
    occurred_at: datetime
    uid: str
    terminal: str


class RfidReadings(BaseModel):
    leituras: list[RfidReadingOut]


class RfidImportResult(BaseModel):
    imported: int = 0
    duplicate: int = 0
    rejected: int = 0


@dataclass(frozen=True)
class ImportedReading:
    import_key: str
    event_id: str | None
    uid: str
    terminal: str
    occurred_at: datetime
