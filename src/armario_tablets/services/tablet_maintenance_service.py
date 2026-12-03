"""Manutenção de tablets: o admin tira um tablet de circulação e informa o motivo.

Tablet em manutenção deixa de contar como disponível (só `AVAILABLE` conta) e volta
ao estoque quando o admin encerra a manutenção. Tablet retirado não pode entrar em
manutenção: primeiro precisa ser devolvido.
"""

import logging
from collections.abc import Callable

from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.exceptions import TabletNotFoundError, TabletStateError
from armario_tablets.models import Tablet, TabletStatus
from armario_tablets.repositories.tablet_repository import TabletRepository
from armario_tablets.schemas.tablet_schema import TabletOut
from armario_tablets.utils.datetime_utils import utcnow

logger = logging.getLogger(__name__)


class TabletMaintenanceService:
    def __init__(
        self,
        db: Session,
        tablets: TabletRepository,
        on_change: Callable[[], None] | None = None,
    ) -> None:
        self._db = db
        self._tablets = tablets
        self._on_change = on_change

    def start(self, tablet_id: int, reason: str) -> TabletOut:
        """Põe o tablet em manutenção (ou atualiza o motivo se já estiver)."""
        with unit_of_work(self._db):
            tablet = self._get(tablet_id)
            if tablet.status == TabletStatus.CHECKED_OUT:
                raise TabletStateError(
                    f"{tablet.asset_code} está retirado; entra em manutenção só após a devolução."
                )
            if tablet.status != TabletStatus.MAINTENANCE:
                tablet.status = TabletStatus.MAINTENANCE
                tablet.maintenance_since = utcnow()
            tablet.maintenance_reason = reason
            result = TabletOut.from_model(tablet)
        self._notify()
        return result

    def finish(self, tablet_id: int) -> TabletOut:
        """Encerra a manutenção e devolve o tablet ao estoque."""
        with unit_of_work(self._db):
            tablet = self._get(tablet_id)
            if tablet.status != TabletStatus.MAINTENANCE:
                raise TabletStateError(f"{tablet.asset_code} não está em manutenção.")
            tablet.status = TabletStatus.AVAILABLE
            tablet.maintenance_reason = None
            tablet.maintenance_since = None
            result = TabletOut.from_model(tablet)
        self._notify()
        return result

    def _get(self, tablet_id: int) -> Tablet:
        tablet = self._tablets.get_by_id(tablet_id, for_update=True)
        if tablet is None:
            raise TabletNotFoundError("Tablet não encontrado.")
        return tablet

    def _notify(self) -> None:
        """Avisa a planilha depois do commit; falha aqui nunca desfaz a manutenção."""
        if self._on_change is None:
            return
        try:
            self._on_change()
        except Exception:
            logger.exception("Falha ao preparar a atualização da planilha dos tablets.")
