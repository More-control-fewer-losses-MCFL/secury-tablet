"""Contratos da lista de tablets vinda da planilha e do status enviado de volta."""

from pydantic import BaseModel, Field, field_validator

from armario_tablets.utils.validators import normalize_uid


class TabletImport(BaseModel):
    asset_code: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")
    rfid_tag_uid: str | None = None

    @field_validator("rfid_tag_uid")
    @classmethod
    def _normalize_tag(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_uid(value)


class TabletSyncResult(BaseModel):
    created: int = 0
    updated: int = 0
    unchanged: int = 0


class TabletPublishResult(BaseModel):
    sent: int
