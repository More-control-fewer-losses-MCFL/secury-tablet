import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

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
        "email": "docente@escola.example",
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


def test_directory_masks_badges_and_filters_by_name_registration_and_status(admin_client):
    created = admin_client.post(
        BASE,
        json={
            "name": "Docente Diretório",
            "registration": "0017-T",
            "badge_uid": "BCED0123",
            "email": "diretorio@escola.example",
            "active": False,
        },
    ).json()
    for term in ("diretório", "0017", "bc:ed:01:23"):
        found = admin_client.post(BASE + "/search", json={"query": term, "active": False}).json()
        assert [row["id"] for row in found["items"]] == [created["id"]]
        assert found["items"][0]["masked_badge"] == "***0123"
        assert "badge_uid" not in found["items"][0]
    assert found["matched_badge_id"] == created["id"]
    assert (
        admin_client.post(BASE + "/search", json={"query": "0017", "active": True}).json()["items"]
        == []
    )
    detail = admin_client.get(f"{BASE}/{created['id']}").json()
    assert detail["pending_tablets"] == 0
    assert detail["username"] is None
    assert "badge_uid" not in detail


def test_changing_badge_revokes_existing_rfid_session(admin_client):
    assert admin_client.post("/terminal/authorize").status_code == 200
    login = admin_client.post("/auth/rfid", json={"badge_uid": ACTIVE_BADGE}).json()
    teacher = {"Authorization": "Bearer " + login["access_token"]}
    assert admin_client.get("/auth/professor/session", headers=teacher).status_code == 200
    path = f"{BASE}/{login['professor']['id']}"
    revision = admin_client.get(path).json()["badge_revision"]

    change = admin_client.post(
        path + "/badge", json={"badge_uid": "AB3300CC", "badge_revision": revision}
    )
    assert change.status_code == 200
    assert change.json()["id"] == login["professor"]["id"]
    assert admin_client.get("/auth/professor/session", headers=teacher).status_code == 401
    assert admin_client.post("/auth/rfid", json={"badge_uid": "AB3300CC"}).status_code == 200
    assert (
        admin_client.post(
            path + "/badge", json={"badge_uid": ACTIVE_BADGE, "badge_revision": revision}
        ).status_code
        == 409
    )


def test_csv_review_and_atomic_apply_require_fresh_confirmation(admin_client, db):
    original = admin_client.post(BASE + "/lookup", json={"badge_uid": ACTIVE_BADGE}).json()
    csv = (
        "registration,name,badge_uid,active\n"
        f"{original['registration']},Nome revisado,00AB0315,FALSE\n"
        '00005,"Docente, CSV",00AB0316,TRUE\n'
    )
    payload = {"csv_text": csv}
    path = f"{BASE}/{original['id']}"
    review = admin_client.post(BASE + "/csv/preview", json=payload).json()
    assert (review["created"], review["updated"], review["errors"]) == (1, 1, 0)
    assert review["rows"][0]["requires_confirmation"] is True
    assert review["rows"][0]["after"]["masked_badge"] == "***0315"
    assert admin_client.get(path).json()["name"] == original["name"]
    imported = select(Professor).where(Professor.registration == "00005")
    assert db.scalar(imported) is None
    apply = {**payload, "preview_token": review["preview_token"]}
    assert admin_client.post(BASE + "/csv/apply", json=apply).status_code == 422

    assert (
        admin_client.post(
            path + "/details",
            json={"name": "Editado após a revisão", "registration": original["registration"]},
        ).status_code
        == 200
    )
    apply["confirm_sensitive"] = True
    assert admin_client.post(BASE + "/csv/apply", json=apply).status_code == 409
    assert db.scalar(imported) is None

    current = admin_client.post(BASE + "/csv/preview", json=payload).json()
    apply["preview_token"] = current["preview_token"]
    assert admin_client.post(BASE + "/csv/apply", json=apply).json() == {
        "created": 1,
        "updated": 1,
        "unchanged": 0,
    }
    assert db.get(Professor, original["id"]).active is False
    assert db.scalar(imported).name == "Docente, CSV"
    inactive = admin_client.post(BASE + "/lookup", json={"badge_uid": INACTIVE_BADGE})
    assert inactive.status_code == 200


def test_csv_reports_all_invalid_rows_and_duplicates(admin_client):
    response = admin_client.post(
        BASE + "/csv/preview",
        json={
            "csv_text": (
                "\ufeffregistration;name;badge_uid;active\r\n"
                "0082;Pessoa A;0F011ABC;TRUE\r\n"
                "0082;Pessoa B;0F012ABC;TRUE\r\n"
                "0083;;0F013ABC;TRUE\r\n"
                "0084;Pessoa D;0F014ABC;YES\r\n"
            )
        },
    )
    assert response.status_code == 200
    assert response.json()["preview_token"] is None
    assert [row["line"] for row in response.json()["rows"]] == [2, 3, 4, 5]
    assert {row["action"] for row in response.json()["rows"]} == {"error"}
    assert "0F011ABC" not in response.text
