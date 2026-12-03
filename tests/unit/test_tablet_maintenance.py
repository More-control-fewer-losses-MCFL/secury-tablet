"""Manutenção de tablets: o admin tira o tablet de circulação e informa o motivo."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.main import create_app
from armario_tablets.config import get_settings
from armario_tablets.exceptions import InsufficientAvailabilityError
from armario_tablets.repositories.tablet_repository import TabletRepository
from armario_tablets.services.factory import build_services
from armario_tablets.services.tablet_maintenance_service import TabletMaintenanceService
from armario_tablets.utils.datetime_utils import LOCAL_TZ
from tests.factories import ACTIVE_BADGE, CABINET_CODE, seed_basic


@pytest.fixture
def client(services, db, hardware, settings):
    settings.admin_password = SecretStr("default-test-admin-password")
    settings.admin_token_secret = SecretStr("s" * 32)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_services] = lambda: build_services(
        db, hardware, settings, poll_interval_seconds=0.01
    )
    anonymous = TestClient(app)
    token = anonymous.post(
        "/admin/login", json={"username": "admin", "password": "default-test-admin-password"}
    ).json()["access_token"]
    anonymous.headers["Authorization"] = f"Bearer {token}"
    return anonymous


def tablet_by_id(client, tablet_id):
    return next(t for t in client.get("/tablets").json() if t["id"] == tablet_id)


def today():
    return datetime.now(LOCAL_TZ).date()


def payload(reason="Tela trincada", starts_on=None, return_on=None, **extra):
    """Corpo completo da manutenção: motivo, saída e devolução prevista."""
    return {
        "reason": reason,
        "starts_on": (starts_on or today()).isoformat(),
        "return_on": (return_on or today() + timedelta(days=7)).isoformat(),
        **extra,
    }


def test_start_maintenance_removes_tablet_from_availability(client):
    before = client.get("/tablets/available").json()["available"]

    response = client.post("/tablets/1/maintenance", json=payload(reason="  Tela   trincada "))

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "MAINTENANCE"
    assert body["maintenance_reason"] == "Tela trincada"
    assert body["maintenance_starts_on"] == today().isoformat()
    assert body["maintenance_return_on"] == (today() + timedelta(days=7)).isoformat()
    assert client.get("/tablets/available").json()["available"] == before - 1
    assert tablet_by_id(client, 1)["maintenance_reason"] == "Tela trincada"


def test_updating_a_tablet_already_in_maintenance_changes_reason_and_dates(client):
    client.post("/tablets/1/maintenance", json=payload(reason="Bateria"))
    later = today() + timedelta(days=20)

    second = client.post(
        "/tablets/1/maintenance",
        json=payload(
            reason="Bateria e carregador", starts_on=today() - timedelta(days=2), return_on=later
        ),
    ).json()

    assert second["maintenance_reason"] == "Bateria e carregador"
    assert second["maintenance_starts_on"] == (today() - timedelta(days=2)).isoformat()
    assert second["maintenance_return_on"] == later.isoformat()


@pytest.mark.parametrize("missing", ["reason", "starts_on", "return_on"])
def test_every_field_is_required(client, missing):
    body = payload()
    del body[missing]
    assert client.post("/tablets/1/maintenance", json=body).status_code == 422
    assert tablet_by_id(client, 1)["status"] == "AVAILABLE"


@pytest.mark.parametrize(
    "field,value", [("reason", "  "), ("reason", "ab"), ("starts_on", ""), ("return_on", None)]
)
def test_blank_values_are_rejected(client, field, value):
    body = {**payload(), field: value}
    assert client.post("/tablets/1/maintenance", json=body).status_code == 422
    assert tablet_by_id(client, 1)["status"] == "AVAILABLE"


def test_start_cannot_be_in_the_future(client):
    response = client.post(
        "/tablets/1/maintenance", json=payload(starts_on=today() + timedelta(days=1))
    )
    assert response.status_code == 422
    assert tablet_by_id(client, 1)["status"] == "AVAILABLE"


def test_return_cannot_be_before_start_or_in_the_past(client):
    before_start = payload(starts_on=today(), return_on=today() - timedelta(days=1))
    assert client.post("/tablets/1/maintenance", json=before_start).status_code == 422
    past = payload(starts_on=today() - timedelta(days=5), return_on=today() - timedelta(days=1))
    assert client.post("/tablets/1/maintenance", json=past).status_code == 422
    too_far = payload(return_on=today() + timedelta(days=400))
    assert client.post("/tablets/1/maintenance", json=too_far).status_code == 422
    assert tablet_by_id(client, 1)["status"] == "AVAILABLE"


def test_start_may_be_in_the_past_and_return_today(client):
    response = client.post(
        "/tablets/1/maintenance",
        json=payload(starts_on=today() - timedelta(days=3), return_on=today()),
    )
    assert response.status_code == 200


def test_end_maintenance_returns_tablet_to_stock(client):
    before = client.get("/tablets/available").json()["available"]
    client.post("/tablets/1/maintenance", json=payload())

    response = client.post("/tablets/1/maintenance/end")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "AVAILABLE"
    assert body["maintenance_reason"] is None
    assert body["maintenance_starts_on"] is None and body["maintenance_return_on"] is None
    assert client.get("/tablets/available").json()["available"] == before


def test_end_without_maintenance_is_conflict(client):
    assert client.post("/tablets/1/maintenance/end").status_code == 409


def test_unknown_tablet_is_404(client):
    assert client.post("/tablets/9999/maintenance", json=payload()).status_code == 404
    assert client.post("/tablets/9999/maintenance/end").status_code == 404


def test_checked_out_tablet_cannot_enter_maintenance(client, services):
    session = services.checkout.request_checkout(ACTIVE_BADGE, 5, "Aula", "Turma A", CABINET_CODE)
    services.checkout.simulate_withdrawal(session.session_id)

    response = client.post("/tablets/1/maintenance", json=payload())

    assert response.status_code == 409
    assert tablet_by_id(client, 1)["status"] == "CHECKED_OUT"


def test_only_admin_can_change_maintenance(client):
    anonymous = TestClient(client.app)
    assert anonymous.post("/tablets/1/maintenance", json=payload()).status_code in (401, 403)
    assert anonymous.post("/tablets/1/maintenance/end").status_code in (401, 403)


def test_maintenance_tablet_is_not_withdrawn(client, services, db):
    total = client.get("/tablets/available").json()["available"]
    client.post("/tablets/1/maintenance", json=payload())

    with pytest.raises(InsufficientAvailabilityError):
        services.checkout.request_checkout(ACTIVE_BADGE, total, "Aula", "Turma A", CABINET_CODE)
    session = services.checkout.request_checkout(
        ACTIVE_BADGE, total - 1, "Aula", "Turma A", CABINET_CODE
    )
    done = services.checkout.simulate_withdrawal(session.session_id)
    assert done.taken_quantity == total - 1
    assert "TAB-001" not in [item.asset_code for item in done.items]


def start(service, tablet_id=1):
    return service.start(
        tablet_id,
        "Tela trincada",
        starts_on=today(),
        return_on=today() + timedelta(days=3),
    )


def test_sheet_is_notified_after_each_change(db):
    seed_basic(db, tablets=2)
    calls = []
    service = TabletMaintenanceService(db, TabletRepository(db), lambda: calls.append(1))

    start(service)
    service.finish(1)

    assert len(calls) == 2


def test_failure_to_notify_sheet_never_undoes_maintenance(db):
    seed_basic(db, tablets=2)

    def boom():
        raise RuntimeError("planilha fora do ar")

    service = TabletMaintenanceService(db, TabletRepository(db), boom)

    assert start(service).status == "MAINTENANCE"
