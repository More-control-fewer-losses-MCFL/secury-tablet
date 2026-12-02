"""Administração: importar o cadastro dos tablets da planilha e reenviar o status."""

from fastapi import APIRouter, Depends

from armario_tablets.api.deps import get_services
from armario_tablets.api.routes.admin import get_admin_session
from armario_tablets.config import Settings, get_settings
from armario_tablets.integrations.google_tablet_sheet import read_tablets, snapshot_of
from armario_tablets.schemas.tablet_sync_schema import TabletPublishResult, TabletSyncResult
from armario_tablets.services.factory import Services

router = APIRouter(
    prefix="/admin/tablets",
    tags=["tablets na planilha"],
    dependencies=[Depends(get_admin_session)],
)


@router.post("/importar", response_model=TabletSyncResult)
def import_tablets(
    settings: Settings = Depends(get_settings), services: Services = Depends(get_services)
) -> TabletSyncResult:
    """Cria/atualiza tablets a partir da aba Tablets e atualiza o status na planilha."""
    result = services.tablet_sync.sync(read_tablets(settings))
    services.tablet_publisher.publish_in_background(snapshot_of(services.tablets.list_all()))
    return result


@router.post("/publicar", response_model=TabletPublishResult)
def publish_status(services: Services = Depends(get_services)) -> TabletPublishResult:
    """Reenvia o status de todos os tablets (útil depois de editar a planilha à mão)."""
    sent = services.tablet_publisher.publish(snapshot_of(services.tablets.list_all()))
    return TabletPublishResult(sent=sent)
