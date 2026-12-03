"""E-mail de contato do professor e exclusão de cadastro (dados pessoais somem, histórico fica)."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.main import create_app
from armario_tablets.config import get_settings
from armario_tablets.models import Professor, ProfessorCredential
from tests.factories import ACTIVE_BADGE, CABINET_CODE, OTHER_ACTIVE_BADGE, all_tags, tag_for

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


def new_professor(**overrides):
    body = {
        "name": "Docente Novo",
        "registration": "NOVO-1",
        "badge_uid": "AA11BB22",
        "email": "novo@escola.example",
        "active": True,
    }
    return {**body, **overrides}


def professor_of(db, badge):
    return db.scalar(select(Professor).where(Professor.badge_uid == badge))


# ---------- e-mail de contato ----------


def test_creating_a_professor_requires_a_contact_email(admin_client):
    body = new_professor()
    del body["email"]
    assert admin_client.post(BASE, json=body).status_code == 422
    assert admin_client.post(BASE, json={**body, "email": "   "}).status_code == 422
    assert admin_client.post(BASE, json=new_professor(email="sem-arroba")).status_code == 422
    assert admin_client.post(BASE, json=new_professor(email="a@b")).status_code == 422


def test_email_is_normalized_stored_and_shown_to_admin_only(admin_client, db):
    created = admin_client.post(BASE, json=new_professor(email="  Novo.Docente@Escola.EXAMPLE "))
    assert created.status_code == 201
    assert "email" not in created.json()  # a consulta pública por crachá não expõe e-mail

    detail = admin_client.get(f"{BASE}/{created.json()['id']}").json()
    assert detail["email"] == "novo.docente@escola.example"
    found = admin_client.post(BASE + "/search", json={"query": "Docente Novo"}).json()
    assert found["items"][0]["email"] == "novo.docente@escola.example"
    assert professor_of(db, "AA11BB22").email == "novo.docente@escola.example"


def test_editing_the_profile_changes_the_email_and_omitting_it_keeps_it(admin_client):
    professor_id = admin_client.post(BASE, json=new_professor()).json()["id"]
    path = f"{BASE}/{professor_id}/details"

    kept = admin_client.post(path, json={"name": "Docente Novo", "registration": "NOVO-1"})
    assert kept.status_code == 200 and kept.json()["email"] == "novo@escola.example"

    changed = admin_client.post(
        path,
        json={"name": "Docente Novo", "registration": "NOVO-1", "email": "outro@escola.example"},
    )
    assert changed.json()["email"] == "outro@escola.example"

    invalid = admin_client.post(
        path, json={"name": "Docente Novo", "registration": "NOVO-1", "email": "ruim"}
    )
    assert invalid.status_code == 422


# ---------- exclusão ----------


def add_login(db, professor, username="docente.login"):
    db.add(
        ProfessorCredential(
            professor_id=professor.id, username=username, password_hash="x", revision="r1"
        )
    )
    db.commit()


def delete(client, professor, registration=None):
    return client.post(
        f"{BASE}/{professor.id}/delete",
        json={"registration": registration or professor.registration},
    )


def test_delete_erases_personal_data_login_and_access(admin_client, db):
    professor = professor_of(db, OTHER_ACTIVE_BADGE)
    professor.email = "bruno@escola.example"
    add_login(db, professor)
    professor_id = professor.id

    response = delete(admin_client, professor)

    assert response.status_code == 204
    db.expire_all()
    removed = db.get(Professor, professor_id)
    assert removed.name == "Usuário removido"
    assert removed.registration == f"removido-{professor_id}"
    assert removed.badge_uid != OTHER_ACTIVE_BADGE
    assert removed.email is None and removed.active is False and removed.deleted_at is not None
    assert db.get(ProfessorCredential, professor_id) is None
    # Some das listas, da busca e da ficha; o crachá antigo não identifica mais ninguém.
    assert admin_client.get(f"{BASE}/{professor_id}").status_code == 404
    names = [
        row["name"]
        for row in admin_client.post(BASE + "/search", json={"query": ""}).json()["items"]
    ]
    assert "Usuário removido" not in names and "Bruno Teste" not in names
    assert (
        admin_client.post(BASE + "/lookup", json={"badge_uid": OTHER_ACTIVE_BADGE}).status_code
        == 404
    )
    assert (
        admin_client.post(f"{BASE}/{professor_id}/delete", json={"registration": "x"}).status_code
        == 404
    )


def test_delete_requires_the_typed_registration(admin_client, db):
    professor = professor_of(db, OTHER_ACTIVE_BADGE)
    assert delete(admin_client, professor, registration="OUTRA").status_code == 409
    assert db.get(Professor, professor.id).deleted_at is None
    assert (
        delete(admin_client, professor, registration=professor.registration.lower()).status_code
        == 204
    )


def test_delete_is_blocked_while_the_professor_holds_tablets(admin_client, db, services):
    professor = professor_of(db, ACTIVE_BADGE)
    session = services.checkout.request_checkout(ACTIVE_BADGE, 2, "Aula", "9A", CABINET_CODE)
    present = all_tags() - {tag_for(1), tag_for(2)}
    services.checkout.confirm_checkout(session.session_id, "evt-del-0001", present)

    response = delete(admin_client, professor)

    assert response.status_code == 409
    assert "2 tablet" in response.json()["detail"]
    assert db.get(Professor, professor.id).deleted_at is None


def test_delete_is_blocked_during_an_open_checkout(admin_client, db, services):
    professor = professor_of(db, ACTIVE_BADGE)
    services.checkout.request_checkout(ACTIVE_BADGE, 1, "Aula", "9A", CABINET_CODE)

    response = delete(admin_client, professor)

    assert response.status_code == 409
    assert "andamento" in response.json()["detail"]


def test_history_keeps_the_movement_as_removed_user(admin_client, db, services):
    professor = professor_of(db, ACTIVE_BADGE)
    session = services.checkout.request_checkout(ACTIVE_BADGE, 1, "Aula", "9A", CABINET_CODE)
    services.checkout.confirm_checkout(
        session.session_id, "evt-del-0002", all_tags() - {tag_for(1)}
    )
    services.returns.reconcile(session.session_id, "evt-del-ret01", all_tags())
    assert delete(admin_client, professor).status_code == 204

    rows = admin_client.get("/history").json()["rows"]
    assert [row["professor_name"] for row in rows] == ["Usuário removido"]
    assert rows[0]["registration"] == f"removido-{professor.id}"


def test_registration_of_a_deleted_professor_can_be_reused(admin_client, db):
    professor = professor_of(db, OTHER_ACTIVE_BADGE)
    registration, badge = professor.registration, professor.badge_uid
    assert delete(admin_client, professor).status_code == 204

    again = admin_client.post(
        BASE, json=new_professor(registration=registration, badge_uid=badge, name="Bruno de volta")
    )
    assert again.status_code == 201


def test_only_the_admin_can_delete(admin_client, db):
    professor = professor_of(db, OTHER_ACTIVE_BADGE)
    assert admin_client.post("/terminal/authorize").status_code == 200
    login = admin_client.post("/auth/rfid", json={"badge_uid": ACTIVE_BADGE}).json()
    teacher = {"Authorization": "Bearer " + login["access_token"]}
    path = f"{BASE}/{professor.id}/delete"
    body = {"registration": professor.registration}
    assert admin_client.post(path, json=body, headers=teacher).status_code == 403
    admin_client.headers.pop("Authorization")
    assert admin_client.post(path, json=body).status_code == 401
    assert db.get(Professor, professor.id).deleted_at is None
