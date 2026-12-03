import re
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


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ProfessorProfile(BaseModel):
    registration: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    # E-mail de contato (avisos do sistema). Não é o login do site.
    email: str | None = Field(default=None, max_length=254)

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("O e-mail deve estar em texto.")
        value = value.strip().lower()
        if not value:
            return None
        if not EMAIL_PATTERN.match(value):
            raise ValueError("Informe um e-mail válido.")
        return value

    @field_validator("registration", "name", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class ProfessorDetails(ProfessorProfile):
    active: StrictBool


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


class ProfessorAdminSummary(ProfessorOut):
    masked_badge: str
    email: str | None = None


class ProfessorAdminDetail(ProfessorAdminSummary):
    username: str | None
    pending_tablets: int
    badge_revision: str


class ProfessorSearch(BaseModel):
    query: str = Field(default="", max_length=120)
    active: StrictBool | None = None
    offset: int = Field(default=0, ge=0)


class ProfessorSearchPage(BaseModel):
    items: list[ProfessorAdminSummary]
    has_more: bool
    matched_badge_id: int | None = None


class ProfessorBadgeReplacement(ProfessorBadgeLookup):
    badge_revision: str = Field(min_length=1, max_length=64)


class ProfessorActiveChange(BaseModel):
    active: StrictBool
    expected_active: StrictBool
    expected_pending_tablets: int = Field(ge=0)


class ProfessorDeletion(BaseModel):
    """Confirmação digitada pelo admin: a matrícula do professor que será excluído."""

    registration: str = Field(min_length=1, max_length=30)

    @field_validator("registration", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value
