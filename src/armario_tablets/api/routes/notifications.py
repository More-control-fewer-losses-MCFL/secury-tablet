"""Avisos do professor (por exemplo, agendamento reduzido por manutenção)."""

from fastapi import APIRouter, Depends, HTTPException

from armario_tablets.api.deps import get_services
from armario_tablets.api.operational_auth import Principal, require_principal
from armario_tablets.schemas.notification_schema import NotificationListOut, NotificationOut
from armario_tablets.services.factory import Services

router = APIRouter(tags=["avisos"], dependencies=[Depends(require_principal)])


@router.get("/notifications", response_model=NotificationListOut)
def list_notifications(
    unread_only: bool = False,
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> NotificationListOut:
    """Avisos do professor logado. O admin não recebe avisos (lista vazia)."""
    if principal.role == "admin" or principal.professor_id is None:
        return NotificationListOut(unread=0, items=[])
    return services.notifications.list_for(principal.professor_id, unread_only=unread_only)


@router.post("/notifications/read-all")
def read_all(
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> dict[str, int]:
    if principal.role == "admin" or principal.professor_id is None:
        return {"marked": 0}
    return {"marked": services.notifications.mark_all_read(principal.professor_id)}


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def read_one(
    notification_id: int,
    principal: Principal = Depends(require_principal),
    services: Services = Depends(get_services),
) -> NotificationOut:
    if principal.role == "admin" or principal.professor_id is None:
        raise HTTPException(403, "Apenas professores têm avisos.")
    return services.notifications.mark_read(principal.professor_id, notification_id)
