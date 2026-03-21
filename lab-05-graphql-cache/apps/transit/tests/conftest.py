import pytest

from apps.transit.dataloaders import make_loaders
from apps.transit.models import Route, Schedule, Stop
from apps.transit.schema import schema


@pytest.fixture(autouse=True)
def locmem_cache(settings):
    """Sustituye Redis por cache en memoria para tests (no requiere contenedor Redis)."""
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
    from django.core.cache import cache
    cache.clear()


async def gql(query: str, variables: dict | None = None):
    """Ejecuta una query GraphQL con contexto de DataLoaders."""
    return await schema.execute(
        query,
        variable_values=variables or {},
        context_value={"loaders": make_loaders(), "request": None},
    )


@pytest.fixture
async def route():
    return await Route.objects.acreate(
        name="Ruta 1",
        origin="San José",
        destination="Escazú",
        active=True,
    )


@pytest.fixture
async def inactive_route():
    return await Route.objects.acreate(
        name="Ruta 2",
        origin="Desamparados",
        destination="Centro",
        active=False,
    )


@pytest.fixture
async def stops(route):
    s1 = await Stop.objects.acreate(
        name="Parada Central", lat=9.9337, lon=-84.0800, route=route
    )
    s2 = await Stop.objects.acreate(
        name="Parada Sabana", lat=9.9320, lon=-84.0950, route=route
    )
    return [s1, s2]


@pytest.fixture
async def schedules(route, stops):
    await Schedule.objects.acreate(
        route=route, stop=stops[0], departure_time="07:00:00", stop_order=1
    )
    await Schedule.objects.acreate(
        route=route, stop=stops[1], departure_time="07:15:00", stop_order=2
    )
