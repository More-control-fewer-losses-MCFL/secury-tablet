"""Apoio dos testes de agendamento: relógio fixo e atalho para reservar."""

from datetime import UTC, date, datetime

from armario_tablets.models import Professor

# Segunda-feira, 10:00 em Brasília (UTC-3) = parte 1 do turno 1.
NOW = datetime(2026, 12, 7, 13, 0, tzinfo=UTC)
TODAY = date(2026, 12, 7)
TOMORROW = date(2026, 12, 8)


def professor_id(db, registration):
    return db.query(Professor).filter_by(registration=registration).one().id


def book(svc, db, *, who="T-1", day=TOMORROW, slot="T1", quantity=2, created_by="professor"):
    return svc.schedule.create(
        professor_id=professor_id(db, who),
        day=day,
        slot=slot,
        quantity=quantity,
        purpose="Aula de pesquisa",
        class_name="9A",
        created_by=created_by,
    )
