from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.operational_auth import Principal, require_admin, require_principal
from armario_tablets.schemas.professor_schema import (
    ProfessorBadgeLookup,
    ProfessorCreate,
    ProfessorOut,
    ProfessorUpdate,
)
from armario_tablets.services.factory import Services
from armario_tablets.services.professor_admin_service import ProfessorAdminService

router = APIRouter(
    prefix="/professors", tags=["professores"], dependencies=[Depends(require_principal)]
)


@router.get("/by-badge/{badge_uid}", response_model=ProfessorOut)
def get_by_badge(
    badge_uid: str,
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> ProfessorOut:
    """Use só em rede local protegida. O UID não é gravado em logs."""
    if principal.role != "admin" and badge_uid.upper() != principal.badge_uid:
        raise HTTPException(403, "Cadastro de outro professor indisponível.")
    return ProfessorOut.model_validate(services.badges.identify(badge_uid))


admin_router = APIRouter(
    prefix="/admin/professors",
    tags=["cadastro de professores"],
    dependencies=[Depends(require_admin)],
)


@admin_router.post("/lookup", response_model=ProfessorOut)
def lookup_professor(body: ProfessorBadgeLookup, db: Session = Depends(get_db)) -> ProfessorOut:
    return ProfessorOut.model_validate(ProfessorAdminService(db).lookup(body.badge_uid))


@admin_router.post("", status_code=201, response_model=ProfessorOut)
def create_professor(body: ProfessorCreate, db: Session = Depends(get_db)) -> ProfessorOut:
    return ProfessorOut.model_validate(ProfessorAdminService(db).create(body))


@admin_router.post("/{professor_id}", response_model=ProfessorOut)
def update_professor(
    professor_id: int, body: ProfessorUpdate, db: Session = Depends(get_db)
) -> ProfessorOut:
    return ProfessorOut.model_validate(ProfessorAdminService(db).update(professor_id, body))
