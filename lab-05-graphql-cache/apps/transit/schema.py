import math
from typing import List, Optional

import strawberry
from django.core.cache import cache
from strawberry.types import Info

from apps.transit.models import Route, Stop, Schedule

CACHE_TTL = 300  # 5 minutos


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia entre dos coordenadas geográficas (fórmula de Haversine)."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.asin(math.sqrt(a))


def _invalidate_routes_cache() -> None:
    """Invalida todas las claves de cache de la query `routes`."""
    try:
        cache.delete_pattern("gql:routes:*")  # type: ignore[attr-defined]
    except AttributeError:
        # Fallback para backends que no implementan delete_pattern (ej. locmem en tests)
        cache.delete("gql:routes:False")
        cache.delete("gql:routes:True")


# ---------------------------------------------------------------------------
# Strawberry types
# ---------------------------------------------------------------------------

@strawberry.type
class ScheduleType:
    _obj: strawberry.Private[Schedule]

    @classmethod
    def from_model(cls, obj: Schedule) -> "ScheduleType":
        return cls(_obj=obj)

    @strawberry.field
    def id(self) -> strawberry.ID:
        return strawberry.ID(str(self._obj.pk))

    @strawberry.field
    def departure_time(self) -> str:
        return str(self._obj.departure_time)

    @strawberry.field
    def stop_order(self) -> int:
        return self._obj.stop_order


@strawberry.type
class StopType:
    _obj: strawberry.Private[Stop]

    @classmethod
    def from_model(cls, obj: Stop) -> "StopType":
        return cls(_obj=obj)

    @strawberry.field
    def id(self) -> strawberry.ID:
        return strawberry.ID(str(self._obj.pk))

    @strawberry.field
    def name(self) -> str:
        return self._obj.name

    @strawberry.field
    def lat(self) -> float:
        return self._obj.lat

    @strawberry.field
    def lon(self) -> float:
        return self._obj.lon

    @strawberry.field
    async def schedules(self, info: Info) -> List[ScheduleType]:
        loader = info.context["loaders"]["schedules_by_stop"]
        objs = await loader.load(self._obj.pk)
        return [ScheduleType.from_model(s) for s in objs]


@strawberry.type
class RouteType:
    _obj: strawberry.Private[Route]

    @classmethod
    def from_model(cls, obj: Route) -> "RouteType":
        return cls(_obj=obj)

    @strawberry.field
    def id(self) -> strawberry.ID:
        return strawberry.ID(str(self._obj.pk))

    @strawberry.field
    def name(self) -> str:
        return self._obj.name

    @strawberry.field
    def origin(self) -> str:
        return self._obj.origin

    @strawberry.field
    def destination(self) -> str:
        return self._obj.destination

    @strawberry.field
    def active(self) -> bool:
        return self._obj.active

    @strawberry.field
    async def stops(self, info: Info) -> List[StopType]:
        loader = info.context["loaders"]["stops_by_route"]
        objs = await loader.load(self._obj.pk)
        return [StopType.from_model(s) for s in objs]


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------

@strawberry.type
class Query:
    @strawberry.field
    async def routes(self, active_only: bool = False) -> List[RouteType]:
        """Lista de rutas. Resultado cacheado en Redis por 5 minutos."""
        cache_key = f"gql:routes:{active_only}"
        cached = cache.get(cache_key)
        if cached is not None:
            return [RouteType.from_model(Route(**d)) for d in cached]

        qs = Route.objects.all()
        if active_only:
            qs = qs.filter(active=True)

        routes = [r async for r in qs]
        cache.set(
            cache_key,
            [
                {
                    "id": r.pk,
                    "name": r.name,
                    "origin": r.origin,
                    "destination": r.destination,
                    "active": r.active,
                }
                for r in routes
            ],
            CACHE_TTL,
        )
        return [RouteType.from_model(r) for r in routes]

    @strawberry.field
    async def route(self, id: strawberry.ID) -> Optional[RouteType]:
        """Ruta por ID. Resultado cacheado en Redis por 5 minutos."""
        cache_key = f"gql:route:{id}"
        cached = cache.get(cache_key)
        if cached is not None:
            return RouteType.from_model(Route(**cached))

        try:
            r = await Route.objects.aget(pk=int(id))
        except Route.DoesNotExist:
            return None

        cache.set(
            cache_key,
            {
                "id": r.pk,
                "name": r.name,
                "origin": r.origin,
                "destination": r.destination,
                "active": r.active,
            },
            CACHE_TTL,
        )
        return RouteType.from_model(r)

    @strawberry.field
    async def stops_nearby(
        self, lat: float, lon: float, radius_km: float = 1.0
    ) -> List[StopType]:
        """Paradas dentro de un radio dado (Haversine, sin PostGIS)."""
        nearby = []
        async for stop in Stop.objects.all():
            if _haversine_km(lat, lon, stop.lat, stop.lon) <= radius_km:
                nearby.append(StopType.from_model(stop))
        return nearby


# ---------------------------------------------------------------------------
# Mutation
# ---------------------------------------------------------------------------

@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_route(
        self,
        name: str,
        origin: str,
        destination: str,
    ) -> RouteType:
        route = await Route.objects.acreate(
            name=name,
            origin=origin,
            destination=destination,
        )
        _invalidate_routes_cache()
        return RouteType.from_model(route)


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

schema = strawberry.Schema(query=Query, mutation=Mutation)
