from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from armario_tablets.api.deps import get_db
from armario_tablets.api.routes.admin import get_admin_session
from armario_tablets.config import Settings, get_settings
from armario_tablets.integrations.google_rfid_sheet import read_rfid_sheets
from armario_tablets.repositories.rfid_reading_repository import RfidReadingRepository
from armario_tablets.schemas.rfid_schema import RfidImportResult, RfidReadingOut, RfidReadings
from armario_tablets.services.rfid_import_service import import_rfid_readings
from armario_tablets.utils.datetime_utils import ensure_utc
from armario_tablets.utils.validators import normalize_uid

router = APIRouter(
    prefix="/admin/rfid",
    tags=["leituras RFID"],
    dependencies=[Depends(get_admin_session)],
)


@router.get("/leituras", response_model=RfidReadings)
def list_rfid_readings(
    response: Response,
    limite: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
) -> RfidReadings:
    response.headers["Cache-Control"] = "no-store"
    return RfidReadings(
        leituras=[
            RfidReadingOut(
                event_id=row.event_id,
                occurred_at=ensure_utc(row.occurred_at),
                uid=row.uid,
                terminal=row.terminal,
            )
            for row in RfidReadingRepository(db).recent(limite)
        ]
    )


@router.post("/importar", response_model=RfidImportResult)
def import_from_google_sheets(
    settings: Settings = Depends(get_settings), db: Session = Depends(get_db)
) -> RfidImportResult:
    readings, rejected = read_rfid_sheets(settings)
    return import_rfid_readings(db, readings, rejected)


@router.get("/ultima-leitura-planilha")
def latest_sheet_reading(
    response: Response, settings: Settings = Depends(get_settings)
) -> dict[str, str]:
    readings, _ = read_rfid_sheets(settings)
    if not readings:
        raise HTTPException(status_code=404, detail="Nenhuma leitura disponível na planilha.")
    # In case timestamps are equal, prefer the later row in the source.
    latest = max(reversed(readings), key=lambda reading: reading.occurred_at)
    response.headers["Cache-Control"] = "no-store"
    return {"uid": normalize_uid(latest.uid)}
