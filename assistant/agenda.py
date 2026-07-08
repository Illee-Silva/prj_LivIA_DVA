from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook

from .config import AGENDA_CANDIDATES


DATE_HEADERS = {"data", "data evento", "dia", "data do evento"}
TIME_HEADERS = {"hora", "horario", "horário", "hora do evento"}
DESCRIPTION_HEADERS = {"descricao", "descrição", "evento", "compromisso", "atividade"}
RESPONSIBLE_HEADERS = {"responsavel", "responsável", "quem", "responsavel pelo evento"}
SHEET_NAME = "Agenda"


@dataclass
class AgendaEvent:
    description: str
    responsible: str
    event_date: date
    event_time: time


def find_agenda_file() -> Path | None:
    for candidate in AGENDA_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


def ensure_agenda_file() -> Path:
    existing = find_agenda_file()
    if existing is not None:
        return existing

    target = AGENDA_CANDIDATES[-1]
    target.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = SHEET_NAME
    sheet.append(["Data", "Hora", "Descrição", "Responsável"])
    workbook.save(target)
    return target


def _normalize_header(value: Any) -> str:
    return str(value or "").strip().lower()


def _parse_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S"):
            try:
                return datetime.strptime(cleaned, pattern).date()
            except ValueError:
                continue
    return None


def _parse_time(value: Any) -> time | None:
    if isinstance(value, datetime):
        return value.time().replace(microsecond=0)
    if isinstance(value, time):
        return value.replace(microsecond=0)
    if isinstance(value, str):
        cleaned = value.strip()
        for pattern in ("%H:%M", "%H:%M:%S"):
            try:
                return datetime.strptime(cleaned, pattern).time()
            except ValueError:
                continue
    return None


def _find_column(headers: list[str], candidates: set[str]) -> int | None:
    for index, header in enumerate(headers):
        if header in candidates:
            return index
    return None


def load_todays_events(reference_datetime: datetime | None = None) -> list[AgendaEvent]:
    reference_datetime = reference_datetime or datetime.now()
    today = reference_datetime.date()
    current_time = reference_datetime.time().replace(microsecond=0)
    events = [event for event in _collect_events() if event.event_date == today and event.event_time >= current_time]
    return sorted(events, key=lambda event: event.event_time)


def load_all_events() -> list[AgendaEvent]:
    return _collect_events()


def _collect_events() -> list[AgendaEvent]:
    agenda_file = find_agenda_file()
    if agenda_file is None:
        return []

    workbook = load_workbook(agenda_file, data_only=True)
    events: list[AgendaEvent] = []

    for sheet in workbook.worksheets:
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            continue

        headers = [_normalize_header(value) for value in rows[0]]
        date_index = _find_column(headers, DATE_HEADERS)
        time_index = _find_column(headers, TIME_HEADERS)
        description_index = _find_column(headers, DESCRIPTION_HEADERS)
        responsible_index = _find_column(headers, RESPONSIBLE_HEADERS)

        if date_index is None or time_index is None or description_index is None:
            continue

        for row in rows[1:]:
            if date_index >= len(row) or time_index >= len(row) or description_index >= len(row):
                continue

            event_date = _parse_date(row[date_index])
            event_time = _parse_time(row[time_index])
            description = str(row[description_index] or "").strip()
            responsible = ""
            if responsible_index is not None and responsible_index < len(row):
                responsible = str(row[responsible_index] or "").strip()

            if not event_date or not event_time or not description:
                continue

            events.append(
                AgendaEvent(
                    description=description,
                    responsible=responsible,
                    event_date=event_date,
                    event_time=event_time,
                )
            )

    return sorted(events, key=lambda event: (event.event_date, event.event_time))


def add_event(description: str, event_date: date, event_time: time, responsible: str = "") -> Path:
    agenda_file = ensure_agenda_file()
    workbook = load_workbook(agenda_file)
    sheet = workbook[SHEET_NAME] if SHEET_NAME in workbook.sheetnames else workbook.active

    if sheet.max_row == 0:
        sheet.append(["Data", "Hora", "Descrição", "Responsável"])

    sheet.append([
        event_date.strftime("%d/%m/%Y"),
        event_time.strftime("%H:%M"),
        description.strip(),
        responsible.strip(),
    ])
    workbook.save(agenda_file)
    return agenda_file