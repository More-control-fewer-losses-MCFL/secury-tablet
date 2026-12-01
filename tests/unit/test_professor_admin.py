import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.main import create_app
from armario_tablets.config import get_settings
from armario_tablets.models import Professor
from tests.factories import ACTIVE_BADGE, INACTIVE_BADGE

BASE = "/admin/professors"


@pytest.fixture
def admin_client(db, services, settings):
    settings.admin_password = SecretStr("professor-admin-test-password")
    settings.admin_token_secret = SecretStr("a" * 32)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_services] = lambda: services
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as client:
        login = client.post(
            "/admin/login",
            json={"username": "admin", "password": settings.admin_password.get_secret_value()},
        )
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        yield client


def test_professor_writes_require_admin(admin_client):
    assert admin_client.post("/terminal/authorize").status_code == 200
    login = admin_client.post("/auth/rfid", json={"badge_uid": ACTIVE_BADGE})
    assert login.status_code == 200
    teacher = {"Authorization": "Bearer " + login.json()["access_token"]}
    for path in (BASE, BASE + "/1", BASE + "/lookup"):
        assert admin_client.post(path, json={}, headers=teacher).status_code == 403
    admin_client.headers.pop("Authorization")
    for path in (BASE, BASE + "/1", BASE + "/lookup"):
        assert admin_client.post(path, json={}).status_code == 401


def test_admin_manages_professors_without_sheets(admin_client, db):
    body = {
        "name": "  Docente de teste  ",
        "registration": "  TESTE-0090 ",
        "badge_uid": "00:ab:1234",
        "active": True,
    }
    created = admin_client.post(BASE, json=body)
    assert created.status_code == 201
    professor = created.json()
    assert professor["name"] == "Docente de teste"
    assert professor["registration"] == "TESTE-0090"
    assert "badge_uid" not in professor
    assert admin_client.post(BASE, json={**body, "badge_uid": "BB112233"}).status_code == 409
    assert admin_client.post(BASE, json={**body, "registration": "TESTE-0091"}).status_code == 409

    endpoint = f"{BASE}/{professor['id']}"
    details = {"name": "Docente editado", "registration": "TESTE-0093", "active": False}
    assert (
        admin_client.post(endpoint, json={**details, "badge_uid": ACTIVE_BADGE}).status_code == 409
    )
    original = admin_client.post(BASE + "/lookup", json={"badge_uid": "00AB1234"}).json()
    assert {key: original[key] for key in ("id", "name", "registration", "active")} == {
        key: professor[key] for key in ("id", "name", "registration", "active")
    }

    edited = admin_client.post(endpoint, json=details)
    assert edited.status_code == 200
    assert edited.json() == {**original, **details}
    assert db.get(Professor, professor["id"]).badge_uid == "00AB1234"
    lookup = admin_client.post(BASE + "/lookup", json={"badge_uid": "00AB1234"})
    assert lookup.json() == edited.json()
    assert admin_client.get("/professors/by-badge/00AB1234").status_code == 403

    moved = admin_client.post(endpoint, json={**details, "active": True, "badge_uid": "11AA2233"})
    assert moved.status_code == 200
    assert admin_client.post(BASE + "/lookup", json={"badge_uid": "00AB1234"}).status_code == 404
    assert admin_client.get("/professors/by-badge/11AA2233").json()["id"] == professor["id"]
    assert (
        admin_client.post(BASE + "/lookup", json={"badge_uid": INACTIVE_BADGE}).json()["active"]
        is False
    )
