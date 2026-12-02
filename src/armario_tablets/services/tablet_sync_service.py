"""Importa da planilha o cadastro dos tablets (patrimônio + etiqueta RFID).

A planilha só informa quais tablets existem e qual etiqueta cada um usa. O status
(disponível/retirado) nunca vem dela: é do MySQL e o sistema é quem o escreve.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.exceptions import TabletImportConflictError
from armario_tablets.models import Tablet, TabletStatus
from armario_tablets.repositories.tablet_repository import TabletRepository
from armario_tablets.schemas.tablet_sync_schema import TabletImport, TabletSyncResult


class TabletSyncService:
    def __init__(self, db: Session, tablets: TabletRepository) -> None:
        self._db = db
        self._tablets = tablets

    def sync(self, records: list[TabletImport]) -> TabletSyncResult:
        result = TabletSyncResult()
        try:
            with unit_of_work(self._db):
                for record in records:
                    self._apply(record, result)
        except IntegrityError:
            raise TabletImportConflictError(
                "Conflito de cadastro; nenhuma alteração foi salva."
            ) from None
        return result

    def _apply(self, record: TabletImport, result: TabletSyncResult) -> None:
        tablet = self._tablets.get_by_asset_code(record.asset_code)
        if record.rfid_tag_uid is not None:
            owner = next(iter(self._tablets.get_by_tags([record.rfid_tag_uid])), None)
            if owner is not None and (tablet is None or owner.id != tablet.id):
                raise TabletImportConflictError(
                    f"Etiqueta do {record.asset_code} já pertence a outro tablet; "
                    "importação cancelada."
                )
        if tablet is None:
            self._tablets.add(
                Tablet(
                    asset_code=record.asset_code,
                    rfid_tag_uid=record.rfid_tag_uid,
                    status=TabletStatus.AVAILABLE,
                )
            )
            result.created += 1
        elif tablet.rfid_tag_uid == record.rfid_tag_uid:
            result.unchanged += 1
        elif tablet.status == TabletStatus.CHECKED_OUT:
            raise TabletImportConflictError(
                f"{record.asset_code} está retirado; troque a etiqueta só depois da devolução."
            )
        else:
            tablet.rfid_tag_uid = record.rfid_tag_uid
            self._db.flush()
            result.updated += 1
