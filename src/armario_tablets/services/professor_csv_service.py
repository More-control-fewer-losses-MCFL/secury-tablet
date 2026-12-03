"""Review a local CSV against MySQL before applying an atomic batch."""

import csv
import hmac
import io
import json
from collections import Counter
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from armario_tablets.database.session import unit_of_work
from armario_tablets.exceptions import (
    InvalidUidError,
    ProfessorImportConflictError,
    ProfessorImportInvalidError,
)
from armario_tablets.models import Professor
from armario_tablets.repositories.professor_repository import ProfessorRepository
from armario_tablets.schemas.professor_sync_schema import (
    MAX_PROFESSOR_CSV_BYTES,
    ProfessorCsvApply,
    ProfessorCsvPreview,
    ProfessorCsvRow,
    ProfessorCsvValues,
    ProfessorImport,
    ProfessorSyncResult,
)
from armario_tablets.utils.validators import mask_uid

HEADERS = ("registration", "name", "badge_uid", "active")
FIELD_LABELS = {
    "registration": "matrícula",
    "name": "nome",
    "badge_uid": "crachá",
    "active": "active",
}


def parse_csv(
    content: str, limit: int
) -> tuple[list[tuple[int, ProfessorImport]], list[ProfessorCsvRow]]:
    if len(content.encode("utf-8")) > MAX_PROFESSOR_CSV_BYTES or "\x00" in content:
        raise ProfessorImportInvalidError("Envie um CSV UTF-8 de até 256 KiB.")
    text = content.removeprefix("\ufeff")
    first_line = text.partition("\n")[0]
    delimiter = ";" if ";" in first_line and "," not in first_line else ","
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        header = tuple(cell.strip() for cell in next(reader, []))
    except csv.Error:
        header = ()
    if header != HEADERS:
        return [], [_error(1, "Use o cabeçalho registration, name, badge_uid, active.")]

    records: list[tuple[int, ProfessorImport]] = []
    errors: list[ProfessorCsvRow] = []
    line = 2
    count = 0
    try:
        for cells in reader:
            if any(cell.strip() for cell in cells):
                count += 1
                if count > limit:
                    errors.append(_error(line, f"O arquivo excede o limite de {limit} registros."))
                    break
                try:
                    records.append((line, _parse_record(cells)))
                except (ProfessorImportInvalidError, InvalidUidError) as error:
                    errors.append(_error(line, str(error)))
            line = reader.line_num + 1
    except csv.Error:
        errors.append(_error(line, "Linha malformada. Confira delimitadores e aspas."))
    if not records and not errors:
        errors.append(_error(2, "O arquivo não contém cadastros."))
    return records, errors


def _parse_record(cells: list[str]) -> ProfessorImport:
    if len(cells) != len(HEADERS):
        raise ProfessorImportInvalidError("Preencha as quatro colunas.")
    active = {"TRUE": True, "FALSE": False}.get(cells[3].strip().upper())
    if active is None:
        raise ProfessorImportInvalidError("Use TRUE ou FALSE na coluna active.")
    try:
        return ProfessorImport(
            registration=cells[0], name=cells[1], badge_uid=cells[2], active=active
        )
    except ValidationError as error:
        fields = ", ".join(FIELD_LABELS[item["loc"][0]] for item in error.errors())
        raise ProfessorImportInvalidError(f"Confira os campos: {fields}.") from None


def _error(line: int, message: str) -> ProfessorCsvRow:
    return ProfessorCsvRow(line=line, action="error", message=message)


def _values(source: Professor | ProfessorImport) -> ProfessorCsvValues:
    return ProfessorCsvValues(
        name=source.name,
        registration=source.registration,
        masked_badge=mask_uid(source.badge_uid),
        active=source.active,
    )


@dataclass
class PlannedRow:
    review: ProfessorCsvRow
    record: ProfessorImport
    professor: Professor | None

    def snapshot(self) -> list:
        professor = self.professor
        return [
            self.review.line,
            None
            if professor is None
            else [
                professor.id,
                professor.registration,
                professor.name,
                professor.badge_uid,
                professor.active,
                professor.rfid_revision,
            ],
            self.review.pending_tablets,
        ]


class ProfessorCsvService:
    def __init__(self, db: Session, secret: bytes, limit: int):
        self.db = db
        self.professors = ProfessorRepository(db)
        self.secret = secret
        self.limit = limit

    def preview(self, content: str) -> ProfessorCsvPreview:
        review, _ = self._plan(content)
        return review

    def apply(self, request: ProfessorCsvApply) -> ProfessorSyncResult:
        try:
            with unit_of_work(self.db):
                review, planned = self._plan(request.csv_text, lock=True)
                if review.preview_token is None or not hmac.compare_digest(
                    review.preview_token, request.preview_token
                ):
                    raise ProfessorImportConflictError(
                        "O arquivo ou os cadastros mudaram. Gere uma nova prévia."
                    )
                if any(row.requires_confirmation for row in review.rows) and not (
                    request.confirm_sensitive
                ):
                    raise ProfessorImportInvalidError(
                        "Confirme a troca de crachá e a desativação antes de gravar."
                    )
                for item in planned:
                    if item.professor is None:
                        self.professors.add(Professor(**item.record.model_dump()))
                    elif item.review.action == "update":
                        item.professor.name = item.record.name
                        item.professor.set_badge(item.record.badge_uid)
                        item.professor.set_active(item.record.active)
        except IntegrityError:
            raise ProfessorImportConflictError(
                "Houve um conflito de cadastro. Gere uma nova prévia."
            ) from None
        except OperationalError as error:
            if error.orig.args[:1] not in ((1205,), (1213,)):
                raise
            raise ProfessorImportConflictError(
                "Outra gravação está em andamento. Gere uma nova prévia."
            ) from None
        return ProfessorSyncResult(
            created=review.created, updated=review.updated, unchanged=review.unchanged
        )

    def _plan(
        self, content: str, *, lock: bool = False
    ) -> tuple[ProfessorCsvPreview, list[PlannedRow]]:
        records, errors = parse_csv(content, self.limit)
        registrations = Counter(record.registration.casefold() for _, record in records)
        badges = Counter(record.badge_uid for _, record in records)
        planned: list[PlannedRow] = []
        for line, record in sorted(records, key=lambda pair: pair[1].registration.casefold()):
            if registrations[record.registration.casefold()] > 1 or badges[record.badge_uid] > 1:
                errors.append(_error(line, "Matrícula ou crachá repetido no arquivo."))
                continue
            professor = self.professors.get_by_registration(record.registration, lock=lock)
            owner = self.professors.get_by_badge(record.badge_uid, lock=lock)
            if owner is not None and (professor is None or owner.id != professor.id):
                errors.append(_error(line, "Crachá já vinculado a outro cadastro."))
                continue
            planned.append(PlannedRow(self._review(line, record, professor), record, professor))
        rows = [item.review for item in planned] + errors
        counts = Counter(row.action for row in rows)
        preview_token = None
        if not errors:
            snapshot = json.dumps(
                [content, [item.snapshot() for item in planned]], ensure_ascii=False
            )
            preview_token = hmac.digest(self.secret, snapshot.encode("utf-8"), "sha256").hex()
        return ProfessorCsvPreview(
            rows=sorted(rows, key=lambda row: row.line),
            created=counts["create"],
            updated=counts["update"],
            unchanged=counts["unchanged"],
            errors=counts["error"],
            preview_token=preview_token,
        ), planned

    def _review(
        self, line: int, record: ProfessorImport, professor: Professor | None
    ) -> ProfessorCsvRow:
        after = _values(record)
        if professor is None:
            return ProfessorCsvRow(line=line, action="create", after=after)
        before = _values(professor)
        after.registration = before.registration
        changed_fields = [
            field
            for field in ("name", "badge_uid", "active")
            if getattr(professor, field) != getattr(record, field)
        ]
        deactivating = professor.active and not record.active
        return ProfessorCsvRow(
            line=line,
            action="update" if changed_fields else "unchanged",
            before=before,
            after=after,
            changed_fields=changed_fields,
            pending_tablets=self.professors.pending_tablets(professor.id) if deactivating else 0,
            requires_confirmation=deactivating or "badge_uid" in changed_fields,
        )
