from fastapi import APIRouter, Depends

from armario_tablets.api.deps import get_services
from armario_tablets.api.operational_auth import Principal, require_admin, require_principal
from armario_tablets.schemas.tablet_schema import (
    AvailabilityOut,
    MaintenanceIn,
    TabletMaintenanceOut,
    TabletOut,
)
from armario_tablets.services.factory import Services

router = APIRouter(prefix="/tablets", tags=["tablets"], dependencies=[Depends(require_principal)])


@router.get("/available", response_model=AvailabilityOut)
def list_available(
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> AvailabilityOut:
    snapshot = services.availability.snapshot(include_tablets=principal.role == "admin")
    snapshot.reserved_now = services.schedule.reserved_by_others_now(principal.professor_id)
    return snapshot


@router.get("", response_model=list[TabletOut], dependencies=[Depends(require_admin)])
def list_tablets(status: str | None = None, services: Services = Depends(get_services)):
    return [TabletOut.from_model(t) for t in services.tablets.list_all(status)]


@router.post(
    "/{tablet_id}/maintenance",
    response_model=TabletMaintenanceOut,
    dependencies=[Depends(require_admin)],
)
def start_maintenance(
    tablet_id: int, body: MaintenanceIn, services: Services = Depends(get_services)
) -> TabletMaintenanceOut:
    """Admin: tira o tablet de circulação (motivo, data de saída e devolução prevista)."""
    return services.tablet_maintenance.start(
        tablet_id, body.reason, starts_on=body.starts_on, return_on=body.return_on
    )


@router.post(
    "/{tablet_id}/maintenance/end", response_model=TabletOut, dependencies=[Depends(require_admin)]
)
def end_maintenance(tablet_id: int, services: Services = Depends(get_services)) -> TabletOut:
    """Admin: encerra a manutenção e devolve o tablet ao estoque."""
    return services.tablet_maintenance.finish(tablet_id)
