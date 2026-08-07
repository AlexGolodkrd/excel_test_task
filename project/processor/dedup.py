# Обработка дублей ID заказа среди уже нормализованных строк.
#
# Логика (см. README, раздел "Спорные решения"):
# - если все строки с одним ID полностью совпадают по содержимому - это
#   техническое задвоение при выгрузке. Оставляем первую по номеру строки,
#   остальные тихо отбрасываем;
# - если строки с одним ID отличаются хотя бы одним полем - это
#   конфликтующие данные, автоматически понять, какая версия верна,
#   нельзя. Все такие строки уходят в лист "Ошибки".
from __future__ import annotations

import logging
from collections import defaultdict
from typing import List, Tuple

from .validators import ErrorRow, NormalizedOrder

logger = logging.getLogger("orders_report")


def _content_key(order: NormalizedOrder) -> tuple:
    """Все поля заказа кроме номера строки - для сравнения дублей по содержимому."""
    return (
        order.order_date,
        order.city,
        order.contractor,
        order.master,
        order.status,
        order.amount,
        order.reclamation,
        order.photo,
        order.service_type,
        order.source,
    )


def resolve_duplicate_ids(orders: List[NormalizedOrder]) -> Tuple[List[NormalizedOrder], List[ErrorRow]]:
    by_id: "defaultdict[str, List[NormalizedOrder]]" = defaultdict(list)
    for order in orders:
        by_id[order.order_id].append(order)

    resolved: List[NormalizedOrder] = []
    new_errors: List[ErrorRow] = []

    for order_id, group in by_id.items():
        if len(group) == 1:
            resolved.append(group[0])
            continue

        distinct_contents = {_content_key(o) for o in group}
        if len(distinct_contents) == 1:
            group_sorted = sorted(group, key=lambda o: o.row_number)
            kept, dropped = group_sorted[0], group_sorted[1:]
            resolved.append(kept)
            logger.info(
                "ID %s: найдено %d идентичных дублей (строки %s), оставлена строка %s",
                order_id, len(group), [o.row_number for o in group_sorted], kept.row_number,
            )
            for d in dropped:
                logger.debug("ID %s: строка %s отброшена как дубликат строки %s", order_id, d.row_number, kept.row_number)
        else:
            rows = sorted(o.row_number for o in group)
            logger.warning(
                "ID %s: найдено %d конфликтующих дублей (строки %s) - все исключены из отчета",
                order_id, len(group), rows,
            )
            for o in group:
                new_errors.append(
                    ErrorRow(
                        row_number=o.row_number,
                        order_id=order_id,
                        reasons=[
                            f"Конфликтующий дубликат ID заказа (строки {rows}) - "
                            "содержимое строк расходится, автоматически определить верную версию невозможно"
                        ],
                        raw={
                            "Дата": o.order_date,
                            "Город": o.city,
                            "Подрядчик": o.contractor,
                            "Мастер": o.master,
                            "Статус заказа": o.status,
                            "Сумма": o.amount,
                            "Рекламация": o.reclamation,
                            "Фото загружено": o.photo,
                            "Тип услуги": o.service_type,
                            "Источник": o.source,
                        },
                    )
                )

    resolved.sort(key=lambda o: o.row_number)
    return resolved, new_errors
