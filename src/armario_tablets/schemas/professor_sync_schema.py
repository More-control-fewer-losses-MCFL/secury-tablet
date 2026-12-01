"""Contracts for explicit administrative professor imports."""

from pydantic import BaseModel

from armario_tablets.schemas.professor_schema import ProfessorCreate


class ProfessorImport(ProfessorCreate):
    pass


class ProfessorSyncResult(BaseModel):
    created: int = 0
    updated: int = 0
    unchanged: int = 0
