from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TabletOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_code: str
    has_rfid_tag: bool
    status: str
    updated_at: datetime
    maintenance_reason: str | None = None
    maintenance_since: datetime | None = None

    @classmethod
    def from_model(cls, tablet) -> "TabletOut":
        return cls(
            id=tablet.id,
            asset_code=tablet.asset_code,
            has_rfid_tag=tablet.rfid_tag_uid is not None,
            status=tablet.status,
            updated_at=tablet.updated_at,
            maintenance_reason=tablet.maintenance_reason,
            maintenance_since=tablet.maintenance_since,
        )


class AvailabilityOut(BaseModel):
    available: int
    total: int
    tablets: list[TabletOut]


class MaintenanceIn(BaseModel):
    reason: str = Field(max_length=200)

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Informe o motivo da manutenção.")
        return value
