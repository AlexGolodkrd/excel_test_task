# Точка входа в бизнес-логику пайплайна, используется и из CLI (main.py),
# и из веб-интерфейса (webapp.py), чтобы не дублировать оркестрацию шагов.
from __future__ import annotations

import logging
from pathlib import Path
from typing import TypedDict

from .dedup import resolve_duplicate_ids
from .io_excel import read_orders_sheet, write_report
from .notifier import send_telegram_notification
from .report import build_master_report
from .validators import validate_row

logger = logging.getLogger("orders_report")


class ProcessSummary(TypedDict):
    total_rows: int
    valid_rows: int
    error_rows: int
    masters_count: int
    error_share_pct: float
    output_path: str


def process_file(input_path: str, output_path: str, notify: bool = False) -> ProcessSummary:
    """Прогоняет входной файл через весь пайплайн: чтение -> валидация ->
    дедупликация -> агрегация по мастерам -> запись report.xlsx.
    Если notify=True и заданы переменные окружения Telegram, отправляет уведомление.
    """
    logger.info("Входной файл: %s", input_path)

    raw_rows = read_orders_sheet(input_path)
    total_rows = len(raw_rows)

    orders = []
    error_rows = []
    for record in raw_rows:
        row_number = record.pop("_row_number")
        order, error = validate_row(row_number, record)
        if order is not None:
            orders.append(order)
        else:
            error_rows.append(error)

    logger.info("Первичная валидация: валидных строк %d, ошибок %d", len(orders), len(error_rows))

    orders, dup_errors = resolve_duplicate_ids(orders)
    error_rows.extend(dup_errors)
    error_rows.sort(key=lambda e: e.row_number)

    logger.info(
        "После обработки дубликатов ID: валидных заказов %d, всего ошибок %d",
        len(orders), len(error_rows),
    )

    master_stats = build_master_report(orders)
    logger.info("Сформирован отчет по %d мастерам", len(master_stats))

    write_report(
        output_path=output_path,
        master_stats=master_stats,
        error_rows=error_rows,
        total_rows=total_rows,
        valid_rows=len(orders),
    )

    error_share = (len(error_rows) / total_rows * 100) if total_rows else 0.0
    logger.info(
        "=== Готово. Обработано строк: %d, валидных: %d, с ошибками: %d (%.1f%%) ===",
        total_rows, len(orders), len(error_rows), error_share,
    )

    summary: ProcessSummary = {
        "total_rows": total_rows,
        "valid_rows": len(orders),
        "error_rows": len(error_rows),
        "masters_count": len(master_stats),
        "error_share_pct": round(error_share, 1),
        "output_path": output_path,
    }

    if notify:
        message = (
            "\u2705 <b>Отчет по заказам сформирован</b>\n"
            f"Файл: {Path(input_path).name}\n"
            f"Всего строк: {summary['total_rows']}\n"
            f"Валидных заказов: {summary['valid_rows']}\n"
            f"С ошибками: {summary['error_rows']} ({summary['error_share_pct']}%)\n"
            f"Мастеров в отчете: {summary['masters_count']}"
        )
        send_telegram_notification(message)

    return summary
