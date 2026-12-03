"""Turnos e horários do agendamento de tablets (horário de Brasília).

O dia tem 4 "partes" fixas. Cada opção de agendamento (turno todo ou só uma parte do
turno) cobre uma ou duas partes. A reserva vale para cada parte coberta.

    Turno 1: parte 1 = 07:30–11:30   parte 2 = 13:00–14:30
    Turno 2: parte 1 = 14:45–17:00   parte 2 = 18:00–21:45
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum

from armario_tablets.utils.datetime_utils import LOCAL_TZ


class Part(StrEnum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class Slot(StrEnum):
    T1 = "T1"  # turno 1 completo
    T1A = "T1A"  # turno 1, primeira parte
    T1B = "T1B"  # turno 1, segunda parte
    T2 = "T2"  # turno 2 completo
    T2A = "T2A"  # turno 2, primeira parte
    T2B = "T2B"  # turno 2, segunda parte


@dataclass(frozen=True)
class PartInfo:
    code: Part
    shift: int
    start: time
    end: time

    @property
    def label(self) -> str:
        return f"{self.start:%H:%M}–{self.end:%H:%M}"


@dataclass(frozen=True)
class SlotInfo:
    code: Slot
    label: str
    parts: tuple[Part, ...]


PARTS: tuple[PartInfo, ...] = (
    PartInfo(Part.P1, 1, time(7, 30), time(11, 30)),
    PartInfo(Part.P2, 1, time(13, 0), time(14, 30)),
    PartInfo(Part.P3, 2, time(14, 45), time(17, 0)),
    PartInfo(Part.P4, 2, time(18, 0), time(21, 45)),
)
PART_BY_CODE = {part.code: part for part in PARTS}

SLOTS: tuple[SlotInfo, ...] = (
    SlotInfo(Slot.T1, "Turno 1 completo", (Part.P1, Part.P2)),
    SlotInfo(Slot.T1A, "Turno 1 · 1ª parte", (Part.P1,)),
    SlotInfo(Slot.T1B, "Turno 1 · 2ª parte", (Part.P2,)),
    SlotInfo(Slot.T2, "Turno 2 completo", (Part.P3, Part.P4)),
    SlotInfo(Slot.T2A, "Turno 2 · 1ª parte", (Part.P3,)),
    SlotInfo(Slot.T2B, "Turno 2 · 2ª parte", (Part.P4,)),
)
SLOT_BY_CODE = {slot.code: slot for slot in SLOTS}


def parts_of(slot: str) -> tuple[Part, ...]:
    return SLOT_BY_CODE[Slot(slot)].parts


def slot_label(slot: str) -> str:
    return SLOT_BY_CODE[Slot(slot)].label


def slot_times(slot: str) -> str:
    """Ex.: '07:30–11:30 e 13:00–14:30'."""
    return " e ".join(PART_BY_CODE[part].label for part in parts_of(slot))


def part_window(day: date, part: Part) -> tuple[datetime, datetime]:
    info = PART_BY_CODE[part]
    return (
        datetime.combine(day, info.start, tzinfo=LOCAL_TZ),
        datetime.combine(day, info.end, tzinfo=LOCAL_TZ),
    )


def part_at(moment: datetime) -> Part | None:
    """Parte do dia em andamento no instante dado (None no intervalo entre partes)."""
    local = moment.astimezone(LOCAL_TZ)
    for info in PARTS:
        if info.start <= local.time() < info.end:
            return info.code
    return None
