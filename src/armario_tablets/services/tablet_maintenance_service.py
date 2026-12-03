"""Manutenção de tablets: o admin tira um tablet de circulação e informa tudo sobre ela.

O admin informa o motivo, o dia em que o tablet saiu e o dia previsto para voltar; nenhum
dos três pode ficar em branco. Tablet em manutenção deixa de contar como disponível
(só `AVAILABLE` conta) e volta ao estoque quando o admin confirma a devolução. A data
prevista serve para planejar os agendamentos. Tablet retirado não pode entrar em
manutenção: primeiro precisa ser devolvido.
"""

import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.exceptions import (
    MaintenanceDateError,
    TabletNotFoundError,
    TabletStateError,
)
from armario_tablets.models import Tablet, TabletStatus
from armario_tablets.repositories.tablet_repository import TabletRepository
from armario_tablets.schemas.tablet_schema import TabletMaintenanceOut, TabletOut
from armario_tablets.services.schedule_service import ScheduleService
from armario_tablets.utils.datetime_utils import LOCAL_TZ, utcnow

MAX_DAYS_AHEAD = 365

logger = logging.getLogger(__name__)


class TabletMaintenanceService:
    def __init__(
        self,
        db: Session,
        tablets: TabletRepository,
        on_change: Callable[[], None] | None = None,
        clock: Callable[[], datetime] = utcnow,
        schedule: ScheduleService | None = None,
    ) -> None:
        self._db = db
        self._tablets = tablets
        self._on_change = on_change
        self._clock = clock
        self._schedule = schedule

    def start(
        self, tablet_id: int, reason: str, *, starts_on: date, return_on: date
    ) -> TabletMaintenanceOut:
        """Põe o tablet em manutenção (ou atualiza motivo e datas se já estiver).

        Os dias da manutenção ficam com um tablet a menos: reservas que passam da nova
        capacidade são reduzidas só nas unidades em excesso e o professor é avisado.
        """
        self._check_dates(starts_on, return_on)
        adjustments = []
        try:
            with unit_of_work(self._db):
                tablet = self._get(tablet_id)
                if tablet.status == TabletStatus.CHECKED_OUT:
                    raise TabletStateError(
                        f"{tablet.asset_code} está retirado; entra em manutenção só após a "
                        "devolução."
                    )
                tablet.status = TabletStatus.MAINTENANCE
                tablet.maintenance_reason = reason
                tablet.maintenance_starts_on = starts_on
                tablet.maintenance_return_on = return_on
                self._db.flush()
                if self._schedule is not None:
                    adjustments = self._schedule.reconcile_capacity()
                result = TabletMaintenanceOut(
                    **TabletOut.from_model(tablet).model_dump(),
                    adjusted_bookings=len(adjustments),
                    cancelled_bookings=sum(1 for a in adjustments if a.cancelled),
                )
        except Exception:
            if self._schedule is not None:
                self._schedule.discard_pending_emails()
            raise
        self._notify()
        if self._schedule is not None:
            self._schedule.deliver_pending_emails()
        return result

    def finish(self, tablet_id: int) -> TabletOut:
        """Encerra a manutenção e devolve o tablet ao estoque."""
        with unit_of_work(self._db):
            tablet = self._get(tablet_id)
            if tablet.status != TabletStatus.MAINTENANCE:
                raise TabletStateError(f"{tablet.asset_code} não está em manutenção.")
            tablet.status = TabletStatus.AVAILABLE
            tablet.maintenance_reason = None
            tablet.maintenance_starts_on = None
            tablet.maintenance_return_on = None
            result = TabletOut.from_model(tablet)
        self._notify()
        return result

    def _check_dates(self, starts_on: date, return_on: date) -> None:
        today = self._clock().astimezone(LOCAL_TZ).date()
        if starts_on > today:
            raise MaintenanceDateError("A saída para manutenção não pode ser uma data futura.")
        if return_on < starts_on:
            raise MaintenanceDateError("A devolução prevista não pode ser antes da saída.")
        if return_on < today:
            raise MaintenanceDateError("A devolução prevista não pode ser uma data que já passou.")
        if return_on > today + timedelta(days=MAX_DAYS_AHEAD):
            raise MaintenanceDateError("A devolução prevista está longe demais (máximo 1 ano).")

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
