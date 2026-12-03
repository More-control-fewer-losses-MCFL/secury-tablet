"""Manutenção de tablets: o admin tira o tablet de circulação e informa o motivo."""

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


def test_start_maintenance_removes_tablet_from_availability(client):
    before = client.get("/tablets/available").json()["available"]

    response = client.post("/tablets/1/maintenance", json={"reason": "  Tela   trincada "})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "MAINTENANCE"
    assert body["maintenance_reason"] == "Tela trincada"
    assert body["maintenance_since"] is not None
    assert client.get("/tablets/available").json()["available"] == before - 1
    assert tablet_by_id(client, 1)["maintenance_reason"] == "Tela trincada"


def test_updating_reason_keeps_original_start(client):
    first = client.post("/tablets/1/maintenance", json={"reason": "Bateria"}).json()
    second = client.post("/tablets/1/maintenance", json={"reason": "Bateria e carregador"}).json()

    assert second["maintenance_reason"] == "Bateria e carregador"
    # O SQLite devolve a data sem o "Z"; o instante é o mesmo.
    assert second["maintenance_since"].rstrip("Z") == first["maintenance_since"].rstrip("Z")


def test_reason_is_required(client):
    assert client.post("/tablets/1/maintenance", json={"reason": "  "}).status_code == 422
    assert client.post("/tablets/1/maintenance", json={"reason": "ab"}).status_code == 422
    assert client.post("/tablets/1/maintenance", json={}).status_code == 422
    assert tablet_by_id(client, 1)["status"] == "AVAILABLE"


def test_end_maintenance_returns_tablet_to_stock(client):
    before = client.get("/tablets/available").json()["available"]
    client.post("/tablets/1/maintenance", json={"reason": "Tela trincada"})

    response = client.post("/tablets/1/maintenance/end")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "AVAILABLE"
    assert body["maintenance_reason"] is None and body["maintenance_since"] is None
    assert client.get("/tablets/available").json()["available"] == before


def test_end_without_maintenance_is_conflict(client):
    assert client.post("/tablets/1/maintenance/end").status_code == 409


def test_unknown_tablet_is_404(client):
    assert client.post("/tablets/9999/maintenance", json={"reason": "Teste"}).status_code == 404
    assert client.post("/tablets/9999/maintenance/end").status_code == 404


def test_checked_out_tablet_cannot_enter_maintenance(client, services):
    session = services.checkout.request_checkout(ACTIVE_BADGE, 5, "Aula", "Turma A", CABINET_CODE)
    services.checkout.simulate_withdrawal(session.session_id)

    response = client.post("/tablets/1/maintenance", json={"reason": "Tela trincada"})

    assert response.status_code == 409
    assert tablet_by_id(client, 1)["status"] == "CHECKED_OUT"


def test_only_admin_can_change_maintenance(client):
    anonymous = TestClient(client.app)
    assert anonymous.post("/tablets/1/maintenance", json={"reason": "Teste"}).status_code in (
        401,
        403,
    )
    assert anonymous.post("/tablets/1/maintenance/end").status_code in (401, 403)


def test_maintenance_tablet_is_not_withdrawn(client, services, db):
    total = client.get("/tablets/available").json()["available"]
    client.post("/tablets/1/maintenance", json={"reason": "Tela trincada"})

    with pytest.raises(InsufficientAvailabilityError):
        services.checkout.request_checkout(ACTIVE_BADGE, total, "Aula", "Turma A", CABINET_CODE)
    session = services.checkout.request_checkout(
        ACTIVE_BADGE, total - 1, "Aula", "Turma A", CABINET_CODE
    )
    done = services.checkout.simulate_withdrawal(session.session_id)
    assert done.taken_quantity == total - 1
    assert "TAB-001" not in [item.asset_code for item in done.items]


def test_sheet_is_notified_after_each_change(db):
    seed_basic(db, tablets=2)
    calls = []
    service = TabletMaintenanceService(db, TabletRepository(db), lambda: calls.append(1))

    service.start(1, "Tela trincada")
    service.finish(1)

    assert len(calls) == 2


def test_failure_to_notify_sheet_never_undoes_maintenance(db):
    seed_basic(db, tablets=2)

    def boom():
        raise RuntimeError("planilha fora do ar")

    service = TabletMaintenanceService(db, TabletRepository(db), boom)

    assert service.start(1, "Tela trincada").status == "MAINTENANCE"
