import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime

import httpx

from armario_tablets.config import Settings
from armario_tablets.exceptions import (
    RfidImportInvalidError,
    RfidSourceUnavailableError,
    RfidSourceUnconfiguredError,
)
from armario_tablets.integrations.google_professor_sheet import read_public_sheet_csv
from armario_tablets.schemas.rfid_schema import ImportedReading
from armario_tablets.utils.datetime_utils import LOCAL_TZ, ensure_utc

HEADERS = {
    ("data/hora", "uid", "terminal", "status"),
    ("data/hora", "uid", "terminal", "status", "event_id"),
    ("event_id", "data_hora", "uid", "terminal"),
}


def _timestamp(raw: str) -> datetime:
    try:
        stamp = datetime.strptime(raw, "%d/%m/%Y %H:%M:%S")
    except ValueError:
        if "T" not in raw:
            raise
        stamp = datetime.fromisoformat(raw)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=LOCAL_TZ)
    return ensure_utc(stamp)


def parse_readings(
    rows: list[list[str]], source: str, maximum: int
) -> tuple[list[ImportedReading], int]:
    header = tuple(cell.strip().casefold() for cell in rows[0]) if rows else ()
    if header not in HEADERS:
        raise RfidImportInvalidError("Cabeçalho da aba de leituras RFID incompatível.")
    if len(rows) > maximum + 1:
        raise RfidImportInvalidError("A aba excedeu o limite de importação RFID.")
    readings = []
    rejected = 0
    occurrences: Counter[tuple[str, str, str]] = Counter()
    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        fields = dict(zip(header, (cell.strip() for cell in row), strict=False))
        uid = fields.get("uid", "").upper()
        terminal = fields.get("terminal", "")
        event_id = fields.get("event_id", "")
        try:
            timestamp = _timestamp(fields.get("data_hora", fields.get("data/hora", "")))
            if (
                not re.fullmatch(r"[0-9A-F]{1,32}", uid)
                or not 1 <= len(terminal) <= 120
                or (event_id and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", event_id))
                or ("status" not in header and not event_id)
                or len(row) > len(header)
            ):
                raise ValueError
        except ValueError:
            rejected += 1
            continue
        if event_id:
            identity = ["event", source.split(":", 1)[0], event_id]
        else:
            legacy = (timestamp.isoformat(), uid, terminal)
            occurrences[legacy] += 1
            identity = ["legacy", source, *legacy, occurrences[legacy]]
        key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        readings.append(ImportedReading(key, event_id or None, uid, terminal, timestamp))
    return readings, rejected


def read_rfid_sheets(settings: Settings) -> tuple[list[ImportedReading], int]:
    spreadsheet = settings.rfid_sheets_spreadsheet_id
    gids = [item.strip() for item in settings.rfid_sheets_gids.split(",")]
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{20,200}", spreadsheet)
        or len(gids) > 5
        or not all(re.fullmatch(r"[0-9]{1,12}", gid) for gid in gids)
        or len(gids) != len(set(gids))
    ):
        raise RfidSourceUnconfiguredError(
            "Configure a planilha e os IDs das abas RFID no servidor."
        )
    readings = []
    rejected = 0
    maximum = settings.rfid_sheets_max_rows
    try:
        with httpx.Client(timeout=10, follow_redirects=False) as client:
            for gid in gids:
                rows = read_public_sheet_csv(
                    client, spreadsheet, f"gid={gid}&range=A1:E{maximum + 2}"
                )
                records, invalid = parse_readings(rows, f"{spreadsheet}:{gid}", maximum)
                readings.extend(records)
                rejected += invalid
    except (httpx.HTTPError, ValueError, csv.Error):
        raise RfidSourceUnavailableError("Não foi possível consultar o Google Sheets.") from None
    return readings, rejected
