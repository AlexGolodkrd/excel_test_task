# Агрегация нормализованных заказов в отчет по мастерам.
#
# Решения по метрикам (см. README, раздел "Спорные решения"):
# - "рекламации" и "заказы без фото" считаются по ВСЕМ валидным заказам
#   мастера, вне зависимости от статуса - в задании эти метрики явно
#   не привязаны к статусу "Выполнен";
# - "процент рекламаций" считается от общего числа валидных заказов
#   мастера, тот же знаменатель, что и в предыдущем пункте.
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from .validators import NormalizedOrder


@dataclass
class MasterStats:
    master: str
    total_orders: int = 0
    done_orders: int = 0
    done_amount: float = 0.0
    reclamations: int = 0
    no_photo: int = 0
    cancelled_orders: int = 0

    @property
    def reclamation_rate(self) -> float:
        if self.total_orders == 0:
            return 0.0
        return self.reclamations / self.total_orders


def build_master_report(orders: List[NormalizedOrder]) -> List[MasterStats]:
    stats: Dict[str, MasterStats] = {}

    for order in orders:
        s = stats.setdefault(order.master, MasterStats(master=order.master))
        s.total_orders += 1

        if order.status == "Выполнен":
            s.done_orders += 1
            s.done_amount += order.amount

        if order.reclamation:
            s.reclamations += 1

        if not order.photo:
            s.no_photo += 1

        if order.status in ("Отменен", "Отказ клиента"):
            s.cancelled_orders += 1

    return sorted(stats.values(), key=lambda s: s.master)
