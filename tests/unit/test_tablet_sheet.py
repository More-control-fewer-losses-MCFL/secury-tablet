"""Planilha dos tablets: leitura, importação, status de volta e confirmação manual."""

import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from armario_tablets.api.deps import get_db, get_services
from armario_tablets.api.main import create_app
from armario_tablets.config import Settings, get_settings
from armario_tablets.exceptions import (
    TabletImportConflictError,
    TabletImportInvalidError,
    TabletSheetUnavailableError,
    TabletSheetUnconfiguredError,
)
from armario_tablets.integrations.google_tablet_sheet import (
    TabletSheetPublisher,
    TabletSnapshot,
    parse_tablets,
    read_tablets,
)
from armario_tablets.integrations.simulated_hardware import build_simulated_hardware
from armario_tablets.models import Tablet, TabletStatus
from armario_tablets.schemas.tablet_sync_schema import TabletImport
from armario_tablets.services.factory import build_services
from tests.factories import ACTIVE_BADGE, CABINET_CODE, seed_basic

WEBAPP_URL = "https://script.google.com/macros/s/FAKE-DEPLOYMENT-ID/exec"
SHEET_ID = "1" + "A" * 30
HEADER = ["Patrimônio", "Etiqueta RFID", "Status", "Atualizado em"]


def rows(count=3):
    return [HEADER] + [
        [f"TAB-{n:03d}", f"AA{n:06d}", "Disponível", ""] for n in range(1, count + 1)
    ]


# ---------- leitura da aba ----------


def test_parse_accepts_both_header_styles_and_skips_blank_rows():
    values = rows(2) + [["", "", "", ""]]
    assert [r.asset_code for r in parse_tablets(values, 10)] == ["TAB-001", "TAB-002"]
    legacy = [["asset_code", "rfid_tag_uid"], ["TAB-9", "ab cd ef 01"]]
    assert parse_tablets(legacy, 10)[0].rfid_tag_uid == "ABCDEF01"


def test_parse_allows_tablet_without_tag():
    record = parse_tablets([HEADER, ["TAB-001", "", "Disponível", ""]], 10)[0]
    assert record.rfid_tag_uid is None


@pytest.mark.parametrize(
    "values",
    [
        [],
        [["Nome", "Outra coisa"]],
        rows(2) + [["TAB-001", "AA999999", "", ""]],  # patrimônio repetido
        rows(2) + [["TAB-009", "AA000001", "", ""]],  # etiqueta repetida
        [HEADER, ["TAB 001", "AA000001", "", ""]],  # patrimônio inválido
        [HEADER, ["TAB-001", "ZZZZ", "", ""]],  # etiqueta inválida
    ],
)
def test_parse_rejects_bad_sheet_without_partial_result(values):
    with pytest.raises(TabletImportInvalidError):
        parse_tablets(values, 10)


def test_parse_enforces_row_limit():
    with pytest.raises(TabletImportInvalidError):
        parse_tablets(rows(5), 3)


def csv_transport(body, status=200, content_type="text/csv; charset=utf-8"):
    return httpx.MockTransport(
        lambda request: httpx.Response(status, text=body, headers={"content-type": content_type})
    )


def test_read_tablets_from_public_csv():
    settings = Settings(
        _env_file=None, database_url="sqlite://", rfid_sheets_spreadsheet_id=SHEET_ID
    )
    csv_body = "Patrimônio,Etiqueta RFID,Status,Atualizado em\nTAB-001,AA000001,Disponível,\n"
    records = read_tablets(settings, transport=csv_transport(csv_body))
    assert [(r.asset_code, r.rfid_tag_uid) for r in records] == [("TAB-001", "AA000001")]


def test_read_tablets_requires_configuration_and_shared_sheet():
    unconfigured = Settings(_env_file=None, database_url="sqlite://")
    with pytest.raises(TabletSheetUnconfiguredError):
        read_tablets(unconfigured)
    settings = Settings(
        _env_file=None, database_url="sqlite://", rfid_sheets_spreadsheet_id=SHEET_ID
    )
    with pytest.raises(TabletSheetUnavailableError):
        read_tablets(settings, transport=csv_transport("<html>login</html>", 302))
    with pytest.raises(TabletSheetUnavailableError):
        read_tablets(settings, transport=csv_transport("<html>x</html>", 200, "text/html"))


# ---------- importação para o MySQL ----------


def sync_services(db):
    seed_basic(db, tablets=0)
    hardware = build_simulated_hardware()
    settings = Settings(_env_file=None, database_url="sqlite://", cabinet_code=CABINET_CODE)
    return build_services(db, hardware, settings, poll_interval_seconds=0.01)


def test_sync_creates_updates_and_is_idempotent(db):
    services = sync_services(db)
    records = [TabletImport(asset_code=f"TAB-{n:03d}", rfid_tag_uid=f"AA{n:06d}") for n in (1, 2)]
    assert services.tablet_sync.sync(records).model_dump() == {
        "created": 2,
        "updated": 0,
        "unchanged": 0,
    }
    assert services.tablet_sync.sync(records).unchanged == 2
    records[0] = TabletImport(asset_code="TAB-001", rfid_tag_uid="BB000001")
    assert services.tablet_sync.sync(records).updated == 1
    tablet = db.scalar(select(Tablet).where(Tablet.asset_code == "TAB-001"))
    assert tablet.rfid_tag_uid == "BB000001"
    assert tablet.status == TabletStatus.AVAILABLE


def test_sync_never_overwrites_status_from_sheet(db):
    services = sync_services(db)
    services.tablet_sync.sync([TabletImport(asset_code="TAB-001", rfid_tag_uid="AA000001")])
    tablet = db.scalar(select(Tablet))
    tablet.status = TabletStatus.MAINTENANCE
    db.commit()
    services.tablet_sync.sync([TabletImport(asset_code="TAB-001", rfid_tag_uid="AA000001")])
    assert db.scalar(select(Tablet)).status == TabletStatus.MAINTENANCE


def test_sync_rejects_tag_of_another_tablet_atomically(db):
    services = sync_services(db)
    services.tablet_sync.sync([TabletImport(asset_code="TAB-001", rfid_tag_uid="AA000001")])
    with pytest.raises(TabletImportConflictError):
        services.tablet_sync.sync(
            [
                TabletImport(asset_code="TAB-002", rfid_tag_uid="AA000002"),
                TabletImport(asset_code="TAB-003", rfid_tag_uid="AA000001"),
            ]
        )
    assert [t.asset_code for t in db.scalars(select(Tablet))] == ["TAB-001"]


def test_sync_blocks_tag_change_of_checked_out_tablet(db):
    services = sync_services(db)
    services.tablet_sync.sync([TabletImport(asset_code="TAB-001", rfid_tag_uid="AA000001")])
    tablet = db.scalar(select(Tablet))
    tablet.status = TabletStatus.CHECKED_OUT
    db.commit()
    with pytest.raises(TabletImportConflictError):
        services.tablet_sync.sync([TabletImport(asset_code="TAB-001", rfid_tag_uid="BB000001")])


# ---------- envio do status para a planilha ----------


class FakeAppsScript:
    """Imita o doPost: responde 302 para o endereço do resultado, que devolve 'ok:'."""

    def __init__(self, fail=False):
        self.posts: list[dict] = []
        self.fail = fail

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            self.posts.append(json.loads(request.content))
            return httpx.Response(
                302, headers={"location": "https://script.googleusercontent.com/macros/echo?x=1"}
            )
        if self.fail:
            return httpx.Response(200, text="erro:Falha ao atualizar tablets")
        return httpx.Response(200, text="ok:atualizados=1:novos=0")


def publisher(script, **kwargs):
    return TabletSheetPublisher(
        WEBAPP_URL, transport=httpx.MockTransport(script), background=False, **kwargs
    )


def test_publish_sends_labels_and_follows_google_redirect():
    script = FakeAppsScript()
    snapshot = [
        TabletSnapshot("TAB-001", "AVAILABLE", "AA000001"),
        TabletSnapshot("TAB-002", "CHECKED_OUT", None),
        TabletSnapshot("TAB-003", "MAINTENANCE", "AA000003"),
    ]
    assert publisher(script).publish(snapshot) == 3
    assert [(t["asset_code"], t["status"]) for t in script.posts[0]["tablets"]] == [
        ("TAB-001", "Disponível"),
        ("TAB-002", "Retirado"),
        ("TAB-003", "Manutenção"),
    ]


def test_publish_splits_large_snapshots():
    script = FakeAppsScript()
    snapshot = [TabletSnapshot(f"TAB-{n:03d}", "AVAILABLE", None) for n in range(250)]
    publisher(script).publish(snapshot)
    assert [len(post["tablets"]) for post in script.posts] == [200, 50]


def test_publish_fails_without_leaking_url():
    script = FakeAppsScript(fail=True)
    with pytest.raises(TabletSheetUnavailableError) as error:
        publisher(script).publish([TabletSnapshot("TAB-001", "AVAILABLE", None)])
    assert "FAKE-DEPLOYMENT-ID" not in str(error.value)


def test_publish_refuses_redirect_to_other_host():
    def evil(request):
        return httpx.Response(302, headers={"location": "https://evil.example.com/x"})

    with pytest.raises(TabletSheetUnavailableError):
        publisher(evil).publish([TabletSnapshot("TAB-001", "AVAILABLE", None)])


def test_publisher_disabled_for_missing_or_foreign_url():
    assert not TabletSheetPublisher(None).enabled
    assert not TabletSheetPublisher("https://example.com/exec").enabled
    with pytest.raises(TabletSheetUnconfiguredError):
        TabletSheetPublisher(None).publish([TabletSnapshot("TAB-001", "AVAILABLE", None)])
    TabletSheetPublisher(None).publish_in_background([TabletSnapshot("TAB-001", "AVAILABLE", None)])


# ---------- fluxo completo: pede 5, tem 10, aprova, planilha fica com 5 ----------


@pytest.fixture
def flow(db):
    seed_basic(db, tablets=10)
    script = FakeAppsScript()
    settings = Settings(
        _env_file=None,
        database_url="sqlite://",
        cabinet_code=CABINET_CODE,
        lock_confirm_timeout_seconds=0.05,
        manual_confirmation_enabled=True,
    )
    services = build_services(
        db,
        build_simulated_hardware(),
        settings,
        poll_interval_seconds=0.01,
        tablet_publisher=publisher(script),
    )
    return SimpleNamespace(services=services, script=script, settings=settings)


def last_tablet_post(script):
    """Último envio de tablets (depois dele ainda saem a Agenda e os Usuários)."""
    return [post for post in script.posts if "tablets" in post][-1]["tablets"]


def last_statuses(script):
    return [t["status"] for t in last_tablet_post(script)]


def test_request_five_of_ten_then_confirm_leaves_five(flow):
    services = flow.services
    session = services.checkout.request_checkout(ACTIVE_BADGE, 5, "Aula", None, CABINET_CODE)
    assert session.status == "UNLOCKED"
    assert services.availability.snapshot().available == 10  # pedir só reserva a vez
    assert flow.script.posts == []

    done = services.checkout.simulate_withdrawal(session.session_id)

    assert done.status == "OPEN" and done.taken_quantity == 5
    assert services.availability.snapshot().available == 5
    statuses = last_statuses(flow.script)
    assert statuses.count("Retirado") == 5 and statuses.count("Disponível") == 5


def test_confirm_is_idempotent_and_return_restores_everything(flow):
    services = flow.services
    session = services.checkout.request_checkout(ACTIVE_BADGE, 3, "Aula", None, CABINET_CODE)
    services.checkout.simulate_withdrawal(session.session_id)
    again = services.checkout.simulate_withdrawal(session.session_id)
    assert again.duplicate_event and services.availability.snapshot().available == 7

    back = services.returns.simulate_return(session.session_id)

    assert back.status == "COMPLETED"
    assert services.availability.snapshot().available == 10
    assert set(last_statuses(flow.script)) == {"Disponível"}


def test_sheet_failure_never_undoes_the_withdrawal(db):
    seed_basic(db, tablets=4)
    settings = Settings(
        _env_file=None,
        database_url="sqlite://",
        cabinet_code=CABINET_CODE,
        lock_confirm_timeout_seconds=0.05,
    )
    services = build_services(
        db,
        build_simulated_hardware(),
        settings,
        poll_interval_seconds=0.01,
        tablet_publisher=publisher(FakeAppsScript(fail=True)),
    )
    session = services.checkout.request_checkout(ACTIVE_BADGE, 2, "Aula", None, CABINET_CODE)
    done = services.checkout.simulate_withdrawal(session.session_id)
    assert done.taken_quantity == 2
    assert services.availability.snapshot().available == 2


# ---------- rotas ----------


@pytest.fixture
def client(db, flow):
    settings = flow.settings
    settings.admin_password = SecretStr("default-test-admin-password")
    settings.admin_token_secret = SecretStr("s" * 32)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_services] = lambda: flow.services
    client = TestClient(app)
    token = client.post(
        "/admin/login", json={"username": "admin", "password": "default-test-admin-password"}
    ).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_api_confirm_simulated_flow(client, flow):
    created = client.post(
        "/checkout-requests",
        json={
            "badge_uid": ACTIVE_BADGE,
            "quantity": 5,
            "purpose": "Aula de campo",
            "class_name": "Turma A",
        },
    )
    assert created.status_code == 201
    assert created.json()["manual_confirmation_available"] is True
    session_id = created.json()["session_id"]

    confirmed = client.post(f"/checkout-requests/{session_id}/confirm-simulated")
    assert confirmed.status_code == 200 and confirmed.json()["taken_quantity"] == 5
    assert client.get("/tablets/available").json()["available"] == 5

    returned = client.post(
        "/returns/reconcile", json={"session_id": session_id, "event_id": "return-demo-0001"}
    )
    assert returned.status_code == 200 and returned.json()["status"] == "COMPLETED"
    assert client.get("/tablets/available").json()["available"] == 10


def test_api_manual_confirmation_is_off_by_default(client, flow):
    flow.settings.manual_confirmation_enabled = False
    created = client.post(
        "/checkout-requests",
        json={
            "badge_uid": ACTIVE_BADGE,
            "quantity": 2,
            "purpose": "Aula de campo",
            "class_name": "Turma A",
        },
    ).json()
    assert created["manual_confirmation_available"] is False
    assert (
        client.post(f"/checkout-requests/{created['session_id']}/confirm-simulated").status_code
        == 403
    )
    # Sem a chave ligada, a devolução continua lendo o leitor (vazio): nada volta.
    pending = client.post(
        "/returns/reconcile",
        json={"session_id": created["session_id"], "event_id": "return-demo-0002"},
    )
    assert pending.status_code == 409  # sessão ainda não foi retirada


def test_api_import_reads_sheet_and_publishes(client, flow, monkeypatch):
    monkeypatch.setattr(
        "armario_tablets.api.routes.tablet_sync.read_tablets",
        lambda settings: [TabletImport(asset_code="TAB-011", rfid_tag_uid="AA000011")],
    )
    response = client.post("/admin/tablets/importar")
    assert response.status_code == 200 and response.json()["created"] == 1
    assert len(last_tablet_post(flow.script)) == 11


def test_api_publish_reports_sent_and_unconfigured(client, flow):
    assert client.post("/admin/tablets/publicar").json() == {"sent": 10}
    flow.services.tablet_publisher = TabletSheetPublisher(None)
    assert client.post("/admin/tablets/publicar").status_code == 503


def test_api_tablet_admin_routes_require_admin(client):
    anonymous = TestClient(client.app)
    assert anonymous.post("/admin/tablets/importar").status_code in (401, 403)
    assert anonymous.post("/admin/tablets/publicar").status_code in (401, 403)
