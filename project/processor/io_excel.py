# Чтение исходного файла и запись итогового отчета report.xlsx
from __future__ import annotations

import logging
from typing import Dict, List

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from . import constants as C
from .report import MasterStats
from .validators import ErrorRow, NormalizedOrder

logger = logging.getLogger("orders_report")

FONT_NAME = "Arial"
HEADER_FILL = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
HEADER_FONT = Font(name=FONT_NAME, bold=True, color="FFFFFF")
BASE_FONT = Font(name=FONT_NAME)
ERROR_HEADER_FILL = PatternFill(start_color="C00000", end_color="C00000", fill_type="solid")


def read_orders_sheet(path: str) -> List[Dict[str, object]]:
    """Читает лист "Заказы_сырье", возвращает список словарей column -> value без нормализации."""
    wb = openpyxl.load_workbook(path, data_only=True)
    if C.SHEET_NAME not in wb.sheetnames:
        raise ValueError(f"В файле не найден лист «{C.SHEET_NAME}». Доступные листы: {wb.sheetnames}")
    ws = wb[C.SHEET_NAME]

    header_row = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    headers = [str(h).strip() if h is not None else "" for h in header_row]

    missing = [c for c in C.REQUIRED_COLUMNS if c not in headers]
    if missing:
        raise ValueError(f"В листе «{C.SHEET_NAME}» отсутствуют обязательные колонки: {missing}")

    rows: List[Dict[str, object]] = []
    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if all(v is None for v in row):
            continue  # пустая строка целиком - пропускаем без ошибки
        record = {headers[i]: row[i] for i in range(len(headers)) if headers[i]}
        record["_row_number"] = row_idx
        rows.append(record)

    logger.info("Прочитано строк данных с листа «%s»: %d", C.SHEET_NAME, len(rows))
    return rows


def _style_header(ws: Worksheet, ncols: int, fill: PatternFill = HEADER_FILL) -> None:
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.font = HEADER_FONT
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"


def _autofit(ws: Worksheet, widths: List[int]) -> None:
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width


def write_report(
    output_path: str,
    master_stats: List[MasterStats],
    error_rows: List[ErrorRow],
    total_rows: int,
    valid_rows: int,
) -> None:
    wb = openpyxl.Workbook()

    _write_summary_sheet(wb.active, master_stats, total_rows, valid_rows, len(error_rows))
    _write_masters_sheet(wb, master_stats)
    _write_errors_sheet(wb, error_rows)

    wb.save(output_path)
    logger.info("Отчет сохранен: %s", output_path)


def _write_summary_sheet(ws: Worksheet, master_stats: List[MasterStats],
                          total_rows: int, valid_rows: int, error_count: int) -> None:
    ws.title = "Сводка"
    ws["A1"] = "Сводка по обработке заказов"
    ws["A1"].font = Font(name=FONT_NAME, bold=True, size=14)

    rows = [
        ("Всего строк в исходном файле", total_rows),
        ("Успешно обработано (валидных заказов)", valid_rows),
        ("Строк с ошибками (лист «Ошибки»)", error_count),
        ("Доля ошибок", f"{(error_count / total_rows * 100):.1f}%" if total_rows else "0%"),
        ("Количество мастеров в отчете", len(master_stats)),
    ]
    r = 3
    for label, value in rows:
        ws.cell(row=r, column=1, value=label).font = BASE_FONT
        ws.cell(row=r, column=2, value=value).font = BASE_FONT
        r += 1

    _autofit(ws, [40, 20])


def _write_masters_sheet(wb, master_stats: List[MasterStats]) -> None:
    ws = wb.create_sheet("Отчет по мастерам")

    headers = [
        "Мастер",
        "Кол-во выполненных заказов",
        "Сумма выполненных заказов, ₽",
        "Кол-во рекламаций",
        "Процент рекламаций",
        "Кол-во заказов без фото",
        "Кол-во отмененных заказов",
        "Всего валидных заказов",
    ]
    ws.append(headers)
    _style_header(ws, len(headers))

    for s in master_stats:
        ws.append([
            s.master,
            s.done_orders,
            s.done_amount,
            s.reclamations,
            s.reclamation_rate,
            s.no_photo,
            s.cancelled_orders,
            s.total_orders,
        ])

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.font = BASE_FONT
        row[2].number_format = "#,##0.00"
        row[4].number_format = "0.0%"

    _autofit(ws, [22, 14, 20, 14, 14, 16, 16, 14])
    ws.freeze_panes = "A2"


def _write_errors_sheet(wb, error_rows: List[ErrorRow]) -> None:
    ws = wb.create_sheet("Ошибки")

    headers = ["Номер строки в файле", "ID заказа", "Причины"]
    # Показываем все исходные поля строки, чтобы был виден контекст ошибки
    raw_field_order = [
        C.COL_DATE, C.COL_CITY, C.COL_CONTRACTOR, C.COL_MASTER, C.COL_STATUS,
        C.COL_AMOUNT, C.COL_RECLAMATION, C.COL_PHOTO, C.COL_SERVICE_TYPE, C.COL_SOURCE,
    ]
    headers += raw_field_order
    ws.append(headers)
    _style_header(ws, len(headers), fill=ERROR_HEADER_FILL)

    for e in error_rows:
        row = [e.row_number, e.order_id, "; ".join(e.reasons)]
        for field_name in raw_field_order:
            value = e.raw.get(field_name)
            row.append("" if value is None else value)
        ws.append(row)

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.font = BASE_FONT
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    _autofit(ws, [10, 14, 60] + [16] * len(raw_field_order))
    ws.freeze_panes = "A2"
