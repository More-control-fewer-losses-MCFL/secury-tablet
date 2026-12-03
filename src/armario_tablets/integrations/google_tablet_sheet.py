"""Aba "Tablets" da planilha oficial: lê a lista e devolve o status de cada tablet.

Leitura: pelo link público (CSV gviz), igual às leituras RFID e aos professores.
Escrita: por um app da Web do Apps Script (doPost). A planilha é só um espelho: o
MySQL continua sendo a fonte principal e uma falha aqui nunca desfaz uma retirada.
"""

import csv
import logging
import re
import threading
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from urllib.parse import quote, urlsplit

import httpx
from pydantic import ValidationError

from armario_tablets.config import Settings
from armario_tablets.exceptions import (
    InvalidUidError,
    TabletImportInvalidError,
    TabletSheetUnavailableError,
    TabletSheetUnconfiguredError,
)
from armario_tablets.integrations.google_professor_sheet import read_public_sheet_csv
from armario_tablets.models import Tablet, TabletStatus
from armario_tablets.schemas.tablet_sync_schema import TabletImport

logger = logging.getLogger(__name__)

STATUS_LABELS = {
    TabletStatus.AVAILABLE: "Disponível",
    TabletStatus.CHECKED_OUT: "Retirado",
    TabletStatus.MAINTENANCE: "Manutenção",
}
ACCEPTED_HEADERS = (("patrimonio", "etiqueta rfid"), ("asset_code", "rfid_tag_uid"))
WEBAPP_PREFIX = "https://script.google.com/macros/s/"
BATCH_SIZE = 200  # o doPost do Apps Script aceita até 200 tablets por envio
AGENDA_MAX_ROWS = 1000  # linhas da aba Agenda (as mais recentes); o resto fica só no MySQL
USERS_MAX_ROWS = 500


def _fold(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in plain if not unicodedata.combining(c)).strip().lower()


def parse_tablets(values: list[list[str]], maximum: int) -> list[TabletImport]:
    header = tuple(_fold(cell) for cell in (values[0][:2] if values else ()))
    if header not in ACCEPTED_HEADERS:
        raise TabletImportInvalidError(
            "Cabeçalho esperado na aba Tablets: Patrimônio, Etiqueta RFID."
        )
    if len(values) > maximum + 1:
        raise TabletImportInvalidError("Limite de linhas excedido; nada foi importado.")
    records: list[TabletImport] = []
    assets: set[str] = set()
    tags: set[str] = set()
    for number, row in enumerate(values[1:], start=2):
        cells = [cell.strip() for cell in row[:2]] + [""] * (2 - len(row[:2]))
        if not cells[0] and not cells[1]:
            continue
        try:
            record = TabletImport(asset_code=cells[0], rfid_tag_uid=cells[1])
        except (ValidationError, InvalidUidError):
            raise TabletImportInvalidError(f"Linha {number}: dados inválidos.") from None
        if record.asset_code.casefold() in assets or (
            record.rfid_tag_uid is not None and record.rfid_tag_uid in tags
        ):
            raise TabletImportInvalidError(f"Linha {number}: patrimônio ou etiqueta repetidos.")
        assets.add(record.asset_code.casefold())
        if record.rfid_tag_uid is not None:
            tags.add(record.rfid_tag_uid)
        records.append(record)
    return records


def read_tablets(settings: Settings, *, transport=None) -> list[TabletImport]:
    spreadsheet_id = settings.rfid_sheets_spreadsheet_id
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,200}", spreadsheet_id):
        raise TabletSheetUnconfiguredError(
            "Planilha dos tablets não configurada (RFID_SHEETS_SPREADSHEET_ID)."
        )
    maximum = settings.tablets_sheets_max_rows
    query = f"sheet={quote(settings.tablets_sheets_tab, safe='')}&range=A1:D{maximum + 2}"
    try:
        with httpx.Client(timeout=10, follow_redirects=False, transport=transport) as client:
            values = read_public_sheet_csv(client, spreadsheet_id, query)
    except (httpx.HTTPError, OSError, ValueError, csv.Error):
        raise TabletSheetUnavailableError(
            "Não foi possível ler a aba Tablets pelo link público; confirme o "
            "compartilhamento por link e o nome da aba."
        ) from None
    return parse_tablets(values, maximum)


@dataclass(frozen=True)
class TabletSnapshot:
    asset_code: str
    status: str
    rfid_tag_uid: str | None
    maintenance_reason: str | None = None
    maintenance_starts_on: date | None = None
    maintenance_return_on: date | None = None


@dataclass(frozen=True)
class AgendaRow:
    """Uma linha da aba Agenda: uma reserva ou uma retirada sem reserva.

    `day` e as datas/horas (ISO 8601 com fuso) seguem para o Apps Script, que grava como
    data de verdade. `windows` são as partes do dia reservadas (início, fim): as fórmulas
    do Resumo usam essas colunas para contar "Reservados agora".
    """

    day: date
    when: str
    professor: str
    registration: str
    class_name: str
    purpose: str
    quantity: int
    status: str
    withdrawn_at: str = ""
    returned_at: str = ""
    note: str = ""
    windows: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class UserRow:
    """Uma linha da aba Usuários. Sem senha, sem hash, sem crachá e sem e-mail."""

    name: str
    registration: str
    username: str
    status: str
    created_on: str


@dataclass(frozen=True)
class SheetSnapshot:
    """Retrato do que vai para a planilha. `agenda`/`users` None = não enviar essa aba."""

    tablets: tuple[TabletSnapshot, ...] = ()
    agenda: tuple[AgendaRow, ...] | None = None
    users: tuple[UserRow, ...] | None = None

    def is_empty(self) -> bool:
        return not self.tablets and self.agenda is None and self.users is None


def snapshot_of(tablets: Iterable[Tablet]) -> list[TabletSnapshot]:
    return [
        TabletSnapshot(
            t.asset_code,
            str(t.status),
            t.rfid_tag_uid,
            t.maintenance_reason,
            t.maintenance_starts_on,
            t.maintenance_return_on,
        )
        for t in tablets
    ]


def _as_sheet_snapshot(snapshot: "Sequence[TabletSnapshot] | SheetSnapshot") -> SheetSnapshot:
    if isinstance(snapshot, SheetSnapshot):
        return snapshot
    return SheetSnapshot(tablets=tuple(snapshot))


# Só um envio por vez; se chegar um envio mais novo, o mais antigo nem sai (cada envio
# leva o retrato completo, então o mais novo já contém tudo).
_send_lock = threading.Lock()
_ticket_lock = threading.Lock()
_latest_ticket = [0]


class TabletSheetPublisher:
    def __init__(
        self,
        url: str | None,
        *,
        transport=None,
        background: bool = True,
        timeout: float = 15.0,
    ) -> None:
        self._url = url if url and url.startswith(WEBAPP_PREFIX) else None
        self._transport = transport
        self._background = background
        self._timeout = timeout

    @classmethod
    def from_settings(cls, settings: Settings, **kwargs) -> "TabletSheetPublisher":
        secret = settings.tablets_sheets_webapp_url
        return cls(secret.get_secret_value() if secret else None, **kwargs)

    @property
    def enabled(self) -> bool:
        return self._url is not None

    def publish_in_background(self, snapshot: Sequence[TabletSnapshot] | SheetSnapshot) -> None:
        """Melhor esforço: nunca levanta erro e nunca atrasa a retirada."""
        snapshot = _as_sheet_snapshot(snapshot)
        if not self.enabled or snapshot.is_empty():
            return
        with _ticket_lock:
            _latest_ticket[0] += 1
            ticket = _latest_ticket[0]
        if self._background:
            threading.Thread(target=self._run, args=(snapshot, ticket), daemon=True).start()
        else:
            self._run(snapshot, ticket)

    def _run(self, snapshot: SheetSnapshot, ticket: int) -> None:
        with _send_lock:
            if ticket != _latest_ticket[0]:
                return
            try:
                self.publish(snapshot)
            except (TabletSheetUnavailableError, TabletSheetUnconfiguredError):
                logger.warning("Planilha dos tablets não foi atualizada.")

    def publish(self, snapshot: Sequence[TabletSnapshot] | SheetSnapshot) -> int:
        """Envia o retrato à planilha. Levanta erro se ela não confirmar.

        Devolve quantos tablets foram enviados. A ordem é: tablets, depois Agenda, depois
        Usuários; se um envio falhar, os seguintes não saem (o próximo envio refaz tudo).
        """
        if self._url is None:
            raise TabletSheetUnconfiguredError(
                "Atualização da planilha não configurada (TABLETS_SHEETS_WEBAPP_URL)."
            )
        snapshot = _as_sheet_snapshot(snapshot)
        rows = [
            {
                "asset_code": item.asset_code,
                "status": STATUS_LABELS.get(item.status, STATUS_LABELS[TabletStatus.AVAILABLE]),
                "rfid_tag_uid": item.rfid_tag_uid or "",
                "maintenance_reason": item.maintenance_reason or "",
                "maintenance_starts_on": _iso(item.maintenance_starts_on),
                "maintenance_return_on": _iso(item.maintenance_return_on),
            }
            for item in snapshot.tablets
        ]
        try:
            with httpx.Client(
                timeout=self._timeout, follow_redirects=False, transport=self._transport
            ) as client:
                for start in range(0, len(rows), BATCH_SIZE):
                    self._post(client, rows[start : start + BATCH_SIZE])
                if snapshot.agenda is not None:
                    agenda = snapshot.agenda[-AGENDA_MAX_ROWS:]
                    post_to_webapp(client, self._url, {"agenda": [_agenda_json(r) for r in agenda]})
                if snapshot.users is not None:
                    users = snapshot.users[:USERS_MAX_ROWS]
                    post_to_webapp(client, self._url, {"usuarios": [_user_json(u) for u in users]})
        except (httpx.HTTPError, OSError, ValueError):
            # Sem detalhes: a mensagem original pode conter a URL secreta.
            raise TabletSheetUnavailableError(
                "A planilha dos tablets não confirmou a atualização."
            ) from None
        return len(rows)

    def _post(self, client: httpx.Client, rows: list[dict]) -> None:
        post_to_webapp(client, self._url, {"tablets": rows})


def _iso(value: date | None) -> str:
    return value.isoformat() if value else ""


def _agenda_json(row: AgendaRow) -> dict:
    return {
        "date": row.day.isoformat(),
        "when": row.when,
        "professor": row.professor,
        "registration": row.registration,
        "class_name": row.class_name,
        "purpose": row.purpose,
        "quantity": row.quantity,
        "status": row.status,
        "withdrawn_at": row.withdrawn_at,
        "returned_at": row.returned_at,
        "note": row.note,
        "windows": [list(window) for window in row.windows],
    }


def _user_json(user: UserRow) -> dict:
    return {
        "name": user.name,
        "registration": user.registration,
        "username": user.username,
        "status": user.status,
        "created_on": user.created_on,
    }


def post_to_webapp(client: httpx.Client, url: str, payload: dict) -> None:
    """Envia um JSON ao app da Web do Apps Script e confere a resposta ("ok:...").

    O Apps Script responde com um redirecionamento: só seguimos se for para o Google.
    Levanta ValueError se algo vier diferente do esperado.
    """
    response = client.post(url, json=payload)
    if response.status_code in (302, 303):
        location = response.headers.get("location", "")
        parts = urlsplit(location)
        host = parts.hostname or ""
        if parts.scheme != "https" or not (
            host.endswith(".googleusercontent.com") or host == "script.google.com"
        ):
            raise ValueError("Redirecionamento inesperado")
        response = client.get(location)
    if response.status_code != 200 or not response.text.startswith("ok:"):
        raise ValueError("Resposta inesperada")
