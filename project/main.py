# Точка входа CLI: обрабатывает лист "Заказы_сырье" из входного Excel-файла
# и формирует отчет по мастерам report.xlsx.
#
# Запуск:
#   python main.py <входной_файл.xlsx> [--output report.xlsx] [--log app.log] [--notify]
#
# Пример:
#   python main.py "Тестовое_задание.xlsx"
#   python main.py "Тестовое_задание.xlsx" --notify   # + Telegram-уведомление
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv не обязателен: переменные окружения можно задать и вручную

from processor.pipeline import process_file


def setup_logging(log_path: str) -> None:
    logger = logging.getLogger("orders_report")
    logger.setLevel(logging.DEBUG)  # для менее подробного лога поставьте INFO или WARNING
    logger.handlers.clear()

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )

    file_handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)


def run(input_path: str, output_path: str, log_path: str, notify: bool) -> None:
    setup_logging(log_path)
    logger = logging.getLogger("orders_report")
    logger.info("=== Запуск обработки заказов ===")

    if not Path(input_path).exists():
        logger.error("Входной файл не найден: %s", input_path)
        raise SystemExit(1)

    process_file(input_path, output_path, notify=notify)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Обработка заказов и формирование отчета по мастерам")
    parser.add_argument("input", help="Путь к входному Excel-файлу с листом «Заказы_сырье»")
    parser.add_argument("--output", default="report.xlsx", help="Путь для сохранения отчета (по умолчанию report.xlsx)")
    parser.add_argument("--log", default="app.log", help="Путь для файла логов (по умолчанию app.log)")
    parser.add_argument("--notify", action="store_true", help="Отправить Telegram-уведомление после формирования отчета")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run(args.input, args.output, args.log, args.notify)
