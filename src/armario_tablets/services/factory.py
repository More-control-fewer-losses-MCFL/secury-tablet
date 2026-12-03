"""Monta os serviços já ligados entre si. Usado pela API, pelo Streamlit, scripts e testes."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from armario_tablets.config import Settings
from armario_tablets.integrations.google_mailer import AppsScriptMailer
from armario_tablets.integrations.google_tablet_sheet import SheetSnapshot, TabletSheetPublisher
from armario_tablets.integrations.simulated_hardware import Hardware
from armario_tablets.repositories.booking_repository import BookingRepository
from armario_tablets.repositories.cabinet_repository import CabinetRepository
from armario_tablets.repositories.checkout_repository import CheckoutRepository
from armario_tablets.repositories.event_repository import EventRepository
from armario_tablets.repositories.monitoring_repository import MonitoringRepository
from armario_tablets.repositories.notification_repository import NotificationRepository
from armario_tablets.repositories.professor_repository import ProfessorRepository
from armario_tablets.repositories.tablet_repository import TabletRepository
from armario_tablets.services.availability_service import AvailabilityService
from armario_tablets.services.badge_service import BadgeService
from armario_tablets.services.cabinet_service import CabinetService
from armario_tablets.services.checkout_service import CheckoutService
from armario_tablets.services.event_service import HardwareEventService
from armario_tablets.services.history_service import HistoryService
from armario_tablets.services.inventory_service import InventoryService
from armario_tablets.services.monitoring_service import MonitoringService
from armario_tablets.services.notification_service import (
    NotificationService,
    record_email_result,
)
from armario_tablets.services.professor_auth_service import ProfessorAuthService
from armario_tablets.services.professor_sync_service import ProfessorSyncService
from armario_tablets.services.return_service import ReturnService
from armario_tablets.services.schedule_service import ScheduleService
from armario_tablets.services.sheet_snapshot import build_sheet_snapshot
from armario_tablets.services.tablet_maintenance_service import TabletMaintenanceService
from armario_tablets.services.tablet_sync_service import TabletSyncService
from armario_tablets.utils.datetime_utils import LOCAL_TZ, utcnow

logger = logging.getLogger(__name__)


@dataclass
class Services:
    badges: BadgeService
    availability: AvailabilityService
    checkout: CheckoutService
    returns: ReturnService
    events: HardwareEventService
    history: HistoryService
    inventory: InventoryService
    cabinets: CabinetService
    professors: ProfessorRepository
    tablets: TabletRepository
    professor_auth: ProfessorAuthService
    professor_sync: ProfessorSyncService
    tablet_sync: TabletSyncService
    tablet_publisher: TabletSheetPublisher
    tablet_maintenance: TabletMaintenanceService
    schedule: ScheduleService
    # Reenvia o retrato à planilha (melhor esforço). Chamar depois do commit de qualquer
    # mudança que apareça lá (reserva, cadastro de professor, usuário de login).
    sheet_changed: Callable[[], None]
    sheet_snapshot: Callable[[], SheetSnapshot]
    notifications: NotificationService
    monitoring: MonitoringService


def build_services(
    db: Session,
    hardware: Hardware,
    settings: Settings,
    *,
    poll_interval_seconds: float = 0.1,
    tablet_publisher: TabletSheetPublisher | None = None,
    clock: Callable[[], datetime] | None = None,
    mailer: AppsScriptMailer | None = None,
    email_result_recorder: Callable[[int, bool], None] | None = None,
) -> Services:
    professors = ProfessorRepository(db)
    tablets = TabletRepository(db)
    cabinet_repo = CabinetRepository(db)
    checkouts = CheckoutRepository(db)
    events = EventRepository(db)

    badges = BadgeService(professors)
    cabinets = CabinetService(
        cabinet_repo,
        hardware.lock_controller,
        settings.lock_confirm_timeout_seconds,
        poll_interval_seconds,
    )
    inventory = InventoryService(tablets, hardware.tablet_reader)
    publisher = tablet_publisher or TabletSheetPublisher.from_settings(settings)
    booking_repo = BookingRepository(db)
    now = clock or utcnow

    def sheet_snapshot() -> SheetSnapshot:
        return build_sheet_snapshot(
            tablets=tablets,
            bookings=booking_repo,
            checkouts=checkouts,
            professors=professors,
            today=now().astimezone(LOCAL_TZ).date(),
            max_days_ahead=settings.schedule_max_days_ahead,
        )

    def publish_status() -> None:
        # Retrato lido aqui (mesma sessão); o envio HTTP roda em segundo plano.
        publisher.publish_in_background(sheet_snapshot())

    on_change = publish_status if publisher.enabled else None

    def sheet_changed() -> None:
        if on_change is None:
            return
        try:
            on_change()
        except Exception:
            logger.exception("Falha ao preparar a atualização da planilha.")

    schedule_kwargs = {"clock": clock} if clock is not None else {}
    mailer = mailer or AppsScriptMailer.from_settings(settings)
    notifications = NotificationService(
        db,
        NotificationRepository(db),
        mailer,
        email_result_recorder or (record_email_result if mailer.enabled else None),
    )
    schedule = ScheduleService(
        db,
        booking_repo,
        tablets,
        cabinets,
        settings.cabinet_code,
        settings.schedule_max_days_ahead,
        notifier=notifications,
        on_change=sheet_changed,
        **schedule_kwargs,
    )
    checkout = CheckoutService(
        db,
        badges,
        cabinets,
        checkouts,
        tablets,
        events,
        inventory,
        settings.reservation_ttl_minutes,
        on_inventory_change=on_change,
        schedule=schedule,
    )
    returns = ReturnService(
        db, cabinets, checkouts, tablets, events, inventory, on_inventory_change=on_change
    )
    return Services(
        badges=badges,
        professor_auth=ProfessorAuthService(db, professors),
        professor_sync=ProfessorSyncService(db, professors),
        tablet_sync=TabletSyncService(db, tablets),
        tablet_publisher=publisher,
        tablet_maintenance=TabletMaintenanceService(
            db, tablets, on_change, schedule=schedule, **schedule_kwargs
        ),
        schedule=schedule,
        sheet_changed=sheet_changed,
        sheet_snapshot=sheet_snapshot,
        notifications=notifications,
        availability=AvailabilityService(tablets),
        checkout=checkout,
        returns=returns,
        events=HardwareEventService(db, cabinets, checkouts, events, checkout, returns),
        history=HistoryService(checkouts, tablets),
        inventory=inventory,
        cabinets=cabinets,
        professors=professors,
        tablets=tablets,
        monitoring=MonitoringService(MonitoringRepository(db)),
    )
