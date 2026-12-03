from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.operational_auth import Principal, require_admin, require_principal
from armario_tablets.schemas.professor_schema import (
    ProfessorActiveChange,
    ProfessorAdminDetail,
    ProfessorBadgeLookup,
    ProfessorBadgeReplacement,
    ProfessorCreate,
    ProfessorDeletion,
    ProfessorOut,
    ProfessorProfile,
    ProfessorSearch,
    ProfessorSearchPage,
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


@admin_router.post("/search", response_model=ProfessorSearchPage)
def search_professors(body: ProfessorSearch, db: Session = Depends(get_db)) -> ProfessorSearchPage:
    return ProfessorAdminService(db).search(body)


@admin_router.get("/{professor_id}", response_model=ProfessorAdminDetail)
def professor_detail(professor_id: int, db: Session = Depends(get_db)) -> ProfessorAdminDetail:
    return ProfessorAdminService(db).detail(professor_id)


@admin_router.post("/lookup", response_model=ProfessorOut)
def lookup_professor(body: ProfessorBadgeLookup, db: Session = Depends(get_db)) -> ProfessorOut:
    return ProfessorOut.model_validate(ProfessorAdminService(db).lookup(body.badge_uid))


@admin_router.post("", status_code=201, response_model=ProfessorOut)
def create_professor(
    body: ProfessorCreate,
    db: Session = Depends(get_db),
    services: Services = Depends(get_services),
) -> ProfessorOut:
    created = ProfessorOut.model_validate(ProfessorAdminService(db).create(body))
    services.sheet_changed()
    return created


@admin_router.post("/{professor_id}", response_model=ProfessorOut)
def update_professor(
    professor_id: int,
    body: ProfessorUpdate,
    db: Session = Depends(get_db),
    services: Services = Depends(get_services),
) -> ProfessorOut:
    updated = ProfessorOut.model_validate(ProfessorAdminService(db).update(professor_id, body))
    services.sheet_changed()
    return updated


@admin_router.post("/{professor_id}/details", response_model=ProfessorAdminDetail)
def edit_profile(
    professor_id: int,
    body: ProfessorProfile,
    db: Session = Depends(get_db),
    services: Services = Depends(get_services),
) -> ProfessorAdminDetail:
    service = ProfessorAdminService(db)
    service.update(professor_id, body)
    services.sheet_changed()
    return service.detail(professor_id)


@admin_router.post("/{professor_id}/badge", response_model=ProfessorAdminDetail)
def replace_badge(
    professor_id: int, body: ProfessorBadgeReplacement, db: Session = Depends(get_db)
) -> ProfessorAdminDetail:
    service = ProfessorAdminService(db)
    service.replace_badge(professor_id, body)
    return service.detail(professor_id)


@admin_router.post("/{professor_id}/active", response_model=ProfessorAdminDetail)
def change_active(
    professor_id: int,
    body: ProfessorActiveChange,
    db: Session = Depends(get_db),
    services: Services = Depends(get_services),
) -> ProfessorAdminDetail:
    service = ProfessorAdminService(db)
    service.change_active(professor_id, body)
    services.sheet_changed()
    return service.detail(professor_id)


@admin_router.post("/{professor_id}/delete", status_code=204)
def delete_professor(
    professor_id: int,
    body: ProfessorDeletion,
    db: Session = Depends(get_db),
    services: Services = Depends(get_services),
) -> None:
    """Exclui o cadastro (irreversível): apaga dados pessoais e login, mantém o histórico."""
    ProfessorAdminService(db).delete(professor_id, body)
    services.sheet_changed()
