from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from armario_tablets.utils.validators import normalize_uid


class ProfessorOut(BaseModel):
    """Não devolve o badge_uid: o UID não deve circular além do necessário."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    registration: str
    active: bool
    created_at: datetime


class ProfessorDetails(BaseModel):
    registration: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    active: StrictBool

    @field_validator("registration", "name", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class ProfessorBadgeLookup(BaseModel):
    badge_uid: str = Field(min_length=4, max_length=32)

    @field_validator("badge_uid", mode="before")
    @classmethod
    def normalize_badge(cls, value):
        if not isinstance(value, str):
            raise ValueError("O UID deve estar em texto.")
        return normalize_uid(value)


class ProfessorCreate(ProfessorDetails, ProfessorBadgeLookup):
    pass


class ProfessorUpdate(ProfessorDetails):
    badge_uid: str | None = None

    @field_validator("badge_uid")
    @classmethod
    def normalize_badge(cls, value: str | None) -> str | None:
        return normalize_uid(value) if value is not None else None
