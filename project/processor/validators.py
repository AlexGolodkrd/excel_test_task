# Построчная валидация: прогоняет нормализаторы по всем полям строки,
# собирает все ошибки сразу (а не останавливается на первой).
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import constants as C
from . import normalizers as N

logger = logging.getLogger("orders_report")


@dataclass
class NormalizedOrder:
    row_number: int  # номер строки в исходном файле, для трассировки
    order_id: str
    order_date: Any
    city: str
    contractor: str
    master: str
    status: str
    amount: float
    reclamation: bool
    photo: bool
    service_type: str
    source: str


@dataclass
class ErrorRow:
    row_number: int
    order_id: str
    reasons: List[str] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)


def validate_row(row_number: int, raw_row: Dict[str, Any]) -> "tuple[Optional[NormalizedOrder], Optional[ErrorRow]]":
    reasons: List[str] = []

    raw_id = raw_row.get(C.COL_ID)
    order_id = str(raw_id).strip() if raw_id is not None else ""
    if not order_id:
        reasons.append("ID заказа не заполнен")

    order_date, err = N.normalize_date(raw_row.get(C.COL_DATE))
    if err:
        reasons.append(err)

    city, err = N.normalize_city(raw_row.get(C.COL_CITY))
    if err:
        reasons.append(err)

    contractor_raw = raw_row.get(C.COL_CONTRACTOR)
    contractor = str(contractor_raw).strip() if contractor_raw is not None else ""
    if not contractor:
        reasons.append("Подрядчик не указан")

    master, err = N.normalize_master(raw_row.get(C.COL_MASTER))
    if err:
        reasons.append(err)

    status, err = N.normalize_status(raw_row.get(C.COL_STATUS))
    if err:
        reasons.append(err)

    amount, err = N.normalize_amount(raw_row.get(C.COL_AMOUNT))
    if err:
        reasons.append(err)

    reclamation, err = N.normalize_bool(raw_row.get(C.COL_RECLAMATION), C.COL_RECLAMATION)
    if err:
        reasons.append(err)

    photo, err = N.normalize_bool(raw_row.get(C.COL_PHOTO), C.COL_PHOTO)
    if err:
        reasons.append(err)

    service_type_raw = raw_row.get(C.COL_SERVICE_TYPE)
    service_type = str(service_type_raw).strip() if service_type_raw is not None else ""
    if not service_type:
        reasons.append("Тип услуги не указан")

    source_raw = raw_row.get(C.COL_SOURCE)
    source = str(source_raw).strip() if source_raw is not None else ""
    if not source:
        reasons.append("Источник не указан")

    if reasons:
        logger.debug("Строка %s (ID=%s) отклонена: %s", row_number, order_id or "<пусто>", "; ".join(reasons))
        return None, ErrorRow(row_number=row_number, order_id=order_id, reasons=reasons, raw=raw_row)

    order = NormalizedOrder(
        row_number=row_number,
        order_id=order_id,
        order_date=order_date,
        city=city,
        contractor=contractor,
        master=master,
        status=status,
        amount=amount,
        reclamation=reclamation,
        photo=photo,
        service_type=service_type,
        source=source,
    )
    return order, None
