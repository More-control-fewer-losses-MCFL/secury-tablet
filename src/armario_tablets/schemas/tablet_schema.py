from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TabletOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_code: str
    has_rfid_tag: bool
    status: str
    updated_at: datetime
    maintenance_reason: str | None = None
    maintenance_starts_on: date | None = None
    maintenance_return_on: date | None = None

    @classmethod
    def from_model(cls, tablet) -> "TabletOut":
        return cls(
            id=tablet.id,
            asset_code=tablet.asset_code,
            has_rfid_tag=tablet.rfid_tag_uid is not None,
            status=tablet.status,
            updated_at=tablet.updated_at,
            maintenance_reason=tablet.maintenance_reason,
            maintenance_starts_on=tablet.maintenance_starts_on,
            maintenance_return_on=tablet.maintenance_return_on,
        )


class TabletMaintenanceOut(TabletOut):
    """Resposta de salvar a manutenção: inclui o que mudou nos agendamentos."""

    adjusted_bookings: int = 0  # reservas reduzidas ou canceladas por causa da manutenção
    cancelled_bookings: int = 0  # destas, as canceladas por inteiro


class AvailabilityOut(BaseModel):
    available: int
    total: int
    # Tablets reservados por agendamentos de outros professores na parte do dia atual.
    reserved_now: int = 0
    tablets: list[TabletOut]


class MaintenanceIn(BaseModel):
    """Os três campos são obrigatórios: nenhum pode ficar em branco."""

    reason: str = Field(max_length=200)
    starts_on: date  # dia em que o tablet saiu para manutenção
    return_on: date  # dia previsto para a devolução

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Informe o motivo da manutenção.")
        return value

    @model_validator(mode="after")
    def _check_dates(self) -> "MaintenanceIn":
        if self.return_on < self.starts_on:
            raise ValueError("A devolução prevista não pode ser antes da saída.")
        return self
