from datetime import UTC, datetime

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select

from armario_tablets.api.deps import get_db
from armario_tablets.api.main import create_app
from armario_tablets.api.routes import rfid
from armario_tablets.config import Settings, get_settings
from armario_tablets.exceptions import RfidSourceUnavailableError
from armario_tablets.integrations.google_rfid_sheet import parse_readings, read_rfid_sheets
from armario_tablets.models import Event, RfidReading

LEGACY = ["Data/Hora", "UID", "Terminal", "Status"]
ROW = ["19/11/2026 16:40:17", "0012aabb", "Carrinho", "RECEBIDO"]
IMPORT = "/admin/rfid/importar"
READ = "/admin/rfid/leituras"


def test_csv_import_uses_tab_ids_and_supports_mixed_headers(monkeypatch):
    def respond(request):
        assert request.url.host == "docs.google.com"
        gid = request.url.params["gid"]
        assert request.url.params["range"] == "A1:E5002"
        header = LEGACY if gid == "42" else [*LEGACY, "event_id"]
        data = ROW if gid == "42" else [*ROW, "id-novo"]
        payload = "\n".join(",".join(row) for row in [header, data])
        return httpx.Response(200, text=payload, headers={"content-type": "text/csv"})

    client = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(
        "armario_tablets.integrations.google_rfid_sheet.httpx.Client", lambda **_: client
    )
    readings, rejected = read_rfid_sheets(
        Settings(_env_file=None, rfid_sheets_spreadsheet_id="x" * 30, rfid_sheets_gids="42,43")
    )
    assert rejected == 0
    assert [item.event_id for item in readings] == [None, "id-novo"]
    assert all(item.uid == "0012AABB" for item in readings)
    assert readings[0].occurred_at == datetime(2026, 11, 19, 19, 40, 17, tzinfo=UTC)


def test_legacy_identical_rows_have_stable_separate_keys():
    first, _ = parse_readings([LEGACY, ROW, ROW], "test:42", 10)
    shifted, rejected = parse_readings([LEGACY, [], ROW, ROW], "test:42", 10)
    assert rejected == 0
    assert first == shifted
    assert first[0].import_key != first[1].import_key


def test_rfid_import_is_idempotent_and_history_survives_google_failure(db, monkeypatch):
    app = create_app()
    settings = Settings(
        _env_file=None,
        admin_password=SecretStr("rfid-import-test-password"),
        admin_token_secret=SecretStr("t" * 32),
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = lambda: db
    rows = [
        ["event_id", "data_hora", "uid", "terminal"],
        ["tag-1", "2026-11-19T19:40:17Z", "0012aabb", "Carrinho"],
        ["tag-1", "2026-11-19T19:40:18Z", "0012aabb", "Carrinho"],
        ["tag-2", "2026-11-19T19:40:19Z", "0012aabb", "Carrinho"],
        ["tag-2", "2026-11-19T19:40:19Z", "BBEE", "Carrinho"],
        ["invalid", "not-a-timestamp", "0012aabb", "Carrinho"],
    ]
    monkeypatch.setattr(rfid, "read_rfid_sheets", lambda _: parse_readings(rows, "test:43", 10))
    with TestClient(app) as client:
        assert client.post(IMPORT).status_code == 401
        assert client.get(READ).status_code == 401
        login = client.post(
            "/admin/login", json={"username": "admin", "password": "rfid-import-test-password"}
        )
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        assert client.post(IMPORT, headers=headers).json() == {
            "imported": 2,
            "duplicate": 1,
            "rejected": 2,
        }
        assert client.post(IMPORT, headers=headers).json() == {
            "imported": 0,
            "duplicate": 3,
            "rejected": 2,
        }

        def unavailable(_):
            raise RfidSourceUnavailableError("Teste sem acesso ao Google.")

        monkeypatch.setattr(rfid, "read_rfid_sheets", unavailable)
        assert client.post(IMPORT, headers=headers).status_code == 502
        history = client.get(READ, headers=headers)
        assert history.headers["cache-control"] == "no-store"
        assert [row["event_id"] for row in history.json()["leituras"]] == ["tag-2", "tag-1"]
        assert db.scalar(select(func.count(RfidReading.id))) == 2
        assert db.scalar(select(func.count(Event.id))) == 0
