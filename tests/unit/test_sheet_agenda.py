"""Planilha: abas Agenda e Usuários, datas de manutenção e quando o retrato é reenviado."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.main import create_app
from armario_tablets.config import get_settings
from armario_tablets.integrations.google_tablet_sheet import (
    AGENDA_MAX_ROWS,
    AgendaRow,
    SheetSnapshot,
    TabletSheetPublisher,
    TabletSnapshot,
    UserRow,
)
from armario_tablets.models import (
    BookingStatus,
    CheckoutSession,
    Professor,
    ProfessorCredential,
    SessionStatus,
)
from armario_tablets.services.factory import build_services
from tests.factories import ACTIVE_BADGE, CABINET_CODE, OTHER_ACTIVE_BADGE, all_tags, tag_for
from tests.schedule_helpers import NOW, TODAY, TOMORROW, book, professor_id
from tests.unit.test_tablet_sheet import WEBAPP_URL, FakeAppsScript

PASSWORD = "senha-de-teste-bem-longa"


def agenda(svc):
    return svc.sheet_snapshot().agenda


def users(svc):
    return svc.sheet_snapshot().users


def withdraw(svc, db, badge, quantity, taken, event):
    session = svc.checkout.request_checkout(badge, quantity, "Aula", "9A", CABINET_CODE)
    present = all_tags() - {tag_for(n) for n in taken}
    svc.checkout.confirm_checkout(session.session_id, event, present)
    # A sessão grava a hora do banco; aqui fixamos na hora do relógio do teste (10:05).
    db.get(CheckoutSession, session.session_id).started_at = NOW + timedelta(minutes=5)
    db.commit()
    return session


# ---------- aba Agenda ----------


def test_agenda_lists_a_booking_with_its_time_windows(svc, db):
    book(svc, db, who="T-1", day=TOMORROW, slot="T1", quantity=2)

    (row,) = agenda(svc)

    assert row.day == TOMORROW
    assert row.when == "Turno 1 completo · 07:30–11:30 e 13:00–14:30"
    assert (row.professor, row.registration) == ("Ana Teste", "T-1")
    assert (row.class_name, row.purpose, row.quantity, row.status) == (
        "9A",
        "Aula de pesquisa",
        2,
        "Agendado",
    )
    assert row.windows == (
        ("2026-12-08T07:30:00-03:00", "2026-12-08T11:30:00-03:00"),
        ("2026-12-08T13:00:00-03:00", "2026-12-08T14:30:00-03:00"),
    )


def test_agenda_shows_one_window_for_a_single_part(svc, db):
    book(svc, db, who="T-1", slot="T2B", quantity=1)
    assert agenda(svc)[0].windows == (("2026-12-08T18:00:00-03:00", "2026-12-08T21:45:00-03:00"),)


def test_agenda_marks_cancelled_and_reduced_bookings(svc, db):
    first = book(svc, db, who="T-1", quantity=3)
    book(svc, db, who="T-2", quantity=2)  # 3 + 2 = os 5 tablets
    svc.tablet_maintenance.start(1, "Tela trincada", starts_on=TODAY, return_on=TOMORROW)
    svc.schedule.cancel(first.id, professor_id=None)

    rows = {r.professor: r for r in agenda(svc)}

    assert rows["Ana Teste"].status == "Cancelado"
    assert (rows["Bruno Teste"].status, rows["Bruno Teste"].quantity) == ("Agendado", 1)
    assert rows["Bruno Teste"].note.startswith("Reduzida de 2 para 1")


def test_agenda_shows_who_withdrew_and_when(svc, db):
    booking = book(svc, db, who="T-1", day=TODAY, slot="T1", quantity=2)
    withdraw(svc, db, ACTIVE_BADGE, 2, (1, 2), "evt-agenda-0001")

    (row,) = agenda(svc)

    assert booking.id and row.status == "Retirado"
    assert row.professor == "Ana Teste"
    assert row.withdrawn_at == "2026-12-07T10:05:00-03:00"
    assert row.returned_at == ""


def test_agenda_marks_a_returned_withdrawal(svc, db):
    book(svc, db, who="T-1", day=TODAY, slot="T1", quantity=2)
    session = withdraw(svc, db, ACTIVE_BADGE, 2, (1, 2), "evt-agenda-0002")
    stored = db.get(CheckoutSession, session.session_id)
    stored.status = SessionStatus.COMPLETED
    stored.completed_at = datetime(2026, 12, 7, 17, 0, tzinfo=UTC)
    db.commit()

    (row,) = agenda(svc)

    assert row.status == "Devolvido"
    assert row.returned_at == "2026-12-07T14:00:00-03:00"


def test_agenda_includes_withdrawals_without_a_booking(svc, db):
    withdraw(svc, db, OTHER_ACTIVE_BADGE, 2, (1, 2), "evt-agenda-0003")

    (row,) = agenda(svc)

    assert row.when == "Sem agendamento"
    assert (row.professor, row.quantity, row.status) == ("Bruno Teste", 2, "Retirado")
    assert row.windows == ()
    assert row.day == TODAY


def test_agenda_hides_old_days_and_keeps_removed_professors_anonymous(svc, db, clock_state):
    book(svc, db, who="T-1", day=TOMORROW, quantity=1)
    removed = Professor(name="Removido", registration="X-1", badge_uid="DE000777", active=True)
    db.add(removed)
    db.commit()
    book(svc, db, who="X-1", day=TOMORROW + timedelta(1), quantity=1)
    removed.anonymize()
    db.commit()

    names = [(r.professor, r.registration) for r in agenda(svc)]

    assert names == [("Ana Teste", "T-1"), ("Usuário removido", "")]

    clock_state["now"] = NOW + timedelta(days=45)  # os dois dias ficam há mais de 30 dias
    assert agenda(svc) == ()


def test_agenda_is_sorted_by_day_and_start_time(svc, db):
    book(svc, db, who="T-1", day=TOMORROW + timedelta(1), slot="T1A", quantity=1)
    book(svc, db, who="T-2", day=TOMORROW, slot="T2B", quantity=1)
    book(svc, db, who="T-1", day=TOMORROW, slot="T1A", quantity=1)

    assert [(r.day, r.windows[0][0][11:16]) for r in agenda(svc)] == [
        (TOMORROW, "07:30"),
        (TOMORROW, "18:00"),
        (TOMORROW + timedelta(1), "07:30"),
    ]


# ---------- aba Usuários ----------


def test_users_have_login_and_registration_but_no_secret(svc, db):
    ana = professor_id(db, "T-1")
    svc.professor_auth.set_credentials(ana, "Ana.Teste", PASSWORD)
    db.get(Professor, ana).email = "ana@escola.example"
    db.commit()

    by_registration = {u.registration: u for u in users(svc)}

    assert by_registration["T-1"] == UserRow(
        name="Ana Teste",
        registration="T-1",
        username="ana.teste",
        status="Ativo",
        created_on=by_registration["T-1"].created_on,
    )
    assert by_registration["T-2"].username == ""
    assert by_registration["T-9"].status == "Inativo"
    assert set(UserRow.__dataclass_fields__) == {
        "name",
        "registration",
        "username",
        "status",
        "created_on",
    }


def test_sheet_payload_never_carries_password_hash_badge_or_email(svc, db):
    ana = professor_id(db, "T-1")
    svc.professor_auth.set_credentials(ana, "ana.teste", PASSWORD)
    db.get(Professor, ana).email = "ana@escola.example"
    db.commit()
    stored_hash = db.scalar(select(ProfessorCredential.password_hash))
    script = FakeAppsScript()
    book(svc, db, who="T-1", quantity=1)

    published = TabletSheetPublisher(
        WEBAPP_URL, transport=httpx.MockTransport(script), background=False
    )
    published.publish(svc.sheet_snapshot())

    sent = json.dumps(script.posts, ensure_ascii=False)
    assert "ana.teste" in sent
    for secret in (PASSWORD, stored_hash, ACTIVE_BADGE, OTHER_ACTIVE_BADGE, "ana@escola.example"):
        assert secret not in sent
    assert "password" not in sent and "badge" not in sent and "email" not in sent


def test_deleted_professors_leave_the_users_tab(svc, db):
    ana = db.get(Professor, professor_id(db, "T-1"))
    ana.anonymize()
    db.commit()

    assert "T-1" not in {u.registration for u in users(svc)}
    assert "Usuário removido" not in {u.name for u in users(svc)}


# ---------- envio ----------


def sheet_services(db, settings, clock_state, script):
    return build_services(
        db,
        _hardware(),
        settings,
        poll_interval_seconds=0.01,
        clock=lambda: clock_state["now"],
        tablet_publisher=TabletSheetPublisher(
            WEBAPP_URL, transport=httpx.MockTransport(script), background=False
        ),
    )


def _hardware():
    from armario_tablets.integrations.simulated_hardware import build_simulated_hardware

    return build_simulated_hardware()


@pytest.fixture
def mirrored(db, settings, services, clock_state):
    script = FakeAppsScript()
    return sheet_services(db, settings, clock_state, script), script


def kinds(script):
    return [next(iter(post)) for post in script.posts]


def test_publish_sends_tablets_then_agenda_then_users(mirrored, db):
    svc, script = mirrored
    book(svc, db, who="T-1", quantity=1)

    assert kinds(script)[-3:] == ["tablets", "agenda", "usuarios"]
    agenda_post = script.posts[-2]["agenda"]
    assert agenda_post[0]["status"] == "Agendado" and agenda_post[0]["quantity"] == 1
    assert len(agenda_post[0]["windows"]) == 2


def test_cancel_a_booking_updates_the_sheet(mirrored, db):
    svc, script = mirrored
    booking = book(svc, db, who="T-1", quantity=1)
    svc.schedule.cancel(booking.id, professor_id=None)

    assert script.posts[-2]["agenda"][0]["status"] == "Cancelado"


def test_a_withdrawal_updates_tablets_and_agenda_together(mirrored, db):
    svc, script = mirrored
    session = svc.checkout.request_checkout(ACTIVE_BADGE, 2, "Aula", "9A", CABINET_CODE)
    svc.checkout.confirm_checkout(
        session.session_id, "evt-agenda-0004", all_tags() - {tag_for(1), tag_for(2)}
    )

    assert kinds(script)[-3:] == ["tablets", "agenda", "usuarios"]
    assert script.posts[-2]["agenda"][0]["status"] == "Retirado"
    statuses = [t["status"] for t in script.posts[-3]["tablets"]]
    assert statuses.count("Retirado") == 2


def test_maintenance_dates_reach_the_tablets_tab(mirrored):
    svc, script = mirrored
    svc.tablet_maintenance.start(
        1, "Tela trincada", starts_on=TODAY, return_on=TODAY + timedelta(days=5)
    )

    first = script.posts[-3]["tablets"][0]
    assert first["status"] == "Manutenção"
    assert first["maintenance_reason"] == "Tela trincada"
    assert first["maintenance_starts_on"] == "2026-12-07"
    assert first["maintenance_return_on"] == "2026-12-12"
    assert script.posts[-3]["tablets"][1]["maintenance_starts_on"] == ""


def test_a_failing_sheet_never_undoes_a_booking(db, settings, services, clock_state):
    svc = sheet_services(db, settings, clock_state, FakeAppsScript(fail=True))

    booking = book(svc, db, who="T-1", quantity=1)

    assert svc.schedule.list_bookings(TOMORROW, TOMORROW)[0].id == booking.id
    assert svc.schedule.list_bookings(TOMORROW, TOMORROW)[0].status == BookingStatus.SCHEDULED


def test_agenda_is_capped_to_the_most_recent_rows():
    rows = tuple(
        AgendaRow(
            day=TODAY + timedelta(days=n),
            when="x",
            professor="P",
            registration="1",
            class_name="9A",
            purpose="Aula",
            quantity=1,
            status="Agendado",
        )
        for n in range(AGENDA_MAX_ROWS + 5)
    )
    script = FakeAppsScript()
    TabletSheetPublisher(
        WEBAPP_URL, transport=httpx.MockTransport(script), background=False
    ).publish(SheetSnapshot(tablets=(TabletSnapshot("TAB-1", "AVAILABLE", None),), agenda=rows))

    sent = script.posts[-1]["agenda"]
    assert len(sent) == AGENDA_MAX_ROWS
    assert sent[-1]["date"] == rows[-1].day.isoformat()
    assert "usuarios" not in {key for post in script.posts for key in post}


# ---------- rotas que mexem em cadastro ----------


@pytest.fixture
def client(db, settings, mirrored):
    svc, _ = mirrored
    settings.admin_password = SecretStr("test-administrator-password")
    settings.admin_token_secret = SecretStr("a" * 32)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_services] = lambda: svc
    with TestClient(app) as test_client:
        token = test_client.post(
            "/admin/login", json={"username": "admin", "password": "test-administrator-password"}
        ).json()["access_token"]
        test_client.headers["Authorization"] = f"Bearer {token}"
        yield test_client


def users_post(script):
    return [post["usuarios"] for post in script.posts if "usuarios" in post][-1]


def test_creating_a_professor_updates_the_users_tab(client, mirrored):
    _, script = mirrored

    response = client.post(
        "/admin/professors",
        json={
            "name": "Carla Nova",
            "registration": "N-1",
            "active": True,
            "badge_uid": "DE000555",
            "email": "carla@escola.example",
        },
    )

    assert response.status_code == 201
    assert "N-1" in {u["registration"] for u in users_post(script)}
    assert "carla@escola.example" not in json.dumps(script.posts)


def test_setting_a_login_updates_the_users_tab(client, mirrored, db):
    _, script = mirrored
    ana = professor_id(db, "T-1")

    response = client.post(
        f"/admin/professors/{ana}/credentials", json={"username": "ana.nova", "password": PASSWORD}
    )

    assert response.status_code == 200
    mine = next(u for u in users_post(script) if u["registration"] == "T-1")
    assert mine["username"] == "ana.nova"
    assert PASSWORD not in json.dumps(script.posts)


def test_deleting_a_professor_removes_the_row_and_cancels_future_bookings(client, mirrored, db):
    svc, script = mirrored
    book(svc, db, who="T-2", quantity=1)
    bruno = professor_id(db, "T-2")

    response = client.post(f"/admin/professors/{bruno}/delete", json={"registration": "T-2"})

    assert response.status_code == 204
    assert "T-2" not in {u["registration"] for u in users_post(script)}
    last_agenda = [post["agenda"] for post in script.posts if "agenda" in post][-1]
    assert [(r["professor"], r["status"]) for r in last_agenda] == [
        ("Usuário removido", "Cancelado")
    ]


def test_deactivating_a_professor_updates_the_status(client, mirrored, db):
    _, script = mirrored
    ana = professor_id(db, "T-1")

    response = client.post(
        f"/admin/professors/{ana}/active",
        json={"active": False, "expected_active": True, "expected_pending_tablets": 0},
    )

    assert response.status_code == 200
    mine = next(u for u in users_post(script) if u["registration"] == "T-1")
    assert mine["status"] == "Inativo"
