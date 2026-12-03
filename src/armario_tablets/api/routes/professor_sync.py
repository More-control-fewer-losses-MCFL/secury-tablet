"""Only administrators may import the authorized professor register."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.routes.admin import _token_secret, get_admin_session
from armario_tablets.config import Settings, get_settings
from armario_tablets.integrations.google_professor_sheet import GoogleProfessorSheet
from armario_tablets.schemas.professor_sync_schema import (
    ProfessorCsvApply,
    ProfessorCsvInput,
    ProfessorCsvPreview,
    ProfessorSyncResult,
)
from armario_tablets.services.factory import Services
from armario_tablets.services.professor_csv_service import ProfessorCsvService

router = APIRouter(
    prefix="/admin/professors",
    tags=["cadastro Google Sheets"],
    dependencies=[Depends(get_admin_session)],
)


def get_professor_sheet(settings: Settings = Depends(get_settings)) -> GoogleProfessorSheet:
    return GoogleProfessorSheet(settings)


@router.post("/sync-google-sheets", response_model=ProfessorSyncResult)
def sync_professors(
    source: GoogleProfessorSheet = Depends(get_professor_sheet),
    services: Services = Depends(get_services),
) -> ProfessorSyncResult:
    result = services.professor_sync.sync(source.read_professors())
    services.sheet_changed()
    return result


def get_csv_service(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> ProfessorCsvService:
    return ProfessorCsvService(db, _token_secret(settings), settings.google_sheets_max_professors)


@router.post("/csv/preview", response_model=ProfessorCsvPreview)
def preview_csv(body: ProfessorCsvInput, service: ProfessorCsvService = Depends(get_csv_service)):
    return service.preview(body.csv_text)


@router.post("/csv/apply", response_model=ProfessorSyncResult)
def apply_csv(
    body: ProfessorCsvApply,
    service: ProfessorCsvService = Depends(get_csv_service),
    services: Services = Depends(get_services),
):
    result = service.apply(body)
    services.sheet_changed()
    return result
