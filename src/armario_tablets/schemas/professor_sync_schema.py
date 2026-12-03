"""Contracts for explicit administrative professor imports."""

from typing import Literal

from pydantic import BaseModel, Field, StrictBool

from armario_tablets.schemas.professor_schema import ProfessorCreate

MAX_PROFESSOR_CSV_BYTES = 256 * 1024


class ProfessorImport(ProfessorCreate):
    pass


class ProfessorSyncResult(BaseModel):
    created: int = 0
    updated: int = 0
    unchanged: int = 0


class ProfessorCsvInput(BaseModel):
    csv_text: str = Field(min_length=1, max_length=MAX_PROFESSOR_CSV_BYTES)


class ProfessorCsvApply(ProfessorCsvInput):
    preview_token: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirm_sensitive: StrictBool = False


class ProfessorCsvValues(BaseModel):
    registration: str
    name: str
    masked_badge: str
    active: bool


class ProfessorCsvRow(BaseModel):
    line: int
    action: Literal["create", "update", "unchanged", "error"]
    before: ProfessorCsvValues | None = None
    after: ProfessorCsvValues | None = None
    changed_fields: list[str] = Field(default_factory=list)
    pending_tablets: int = 0
    requires_confirmation: bool = False
    message: str | None = None


class ProfessorCsvPreview(ProfessorSyncResult):
    rows: list[ProfessorCsvRow]
    errors: int
    preview_token: str | None = None
