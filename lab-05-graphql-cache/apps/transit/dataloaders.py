"""DataLoaders para resolver el problema N+1 en queries GraphQL.

Sin DataLoaders, resolver `routes { stops { schedules } }` dispara:
  - 1 query para todas las rutas
  - N queries (una por ruta) para sus paradas
  - M queries (una por parada) para sus horarios

Con DataLoaders, cada nivel se agrupa en una sola query SQL (batching).
"""
from collections import defaultdict
from typing import List

from strawberry.dataloader import DataLoader

from apps.transit.models import Schedule, Stop


async def _batch_stops_by_route(route_ids: List[int]) -> List[List[Stop]]:
    mapping: dict[int, list[Stop]] = defaultdict(list)
    async for stop in Stop.objects.filter(route_id__in=route_ids).order_by("name"):
        mapping[stop.route_id].append(stop)
    return [mapping[rid] for rid in route_ids]


async def _batch_schedules_by_stop(stop_ids: List[int]) -> List[List[Schedule]]:
    mapping: dict[int, list[Schedule]] = defaultdict(list)
    async for sched in (
        Schedule.objects.filter(stop_id__in=stop_ids).order_by("stop_order", "departure_time")
    ):
        mapping[sched.stop_id].append(sched)
    return [mapping[sid] for sid in stop_ids]


def make_loaders() -> dict:
    """Crea instancias frescas por request (el estado del DataLoader es por-request)."""
    return {
        "stops_by_route": DataLoader(load_fn=_batch_stops_by_route),
        "schedules_by_stop": DataLoader(load_fn=_batch_schedules_by_stop),
    }
