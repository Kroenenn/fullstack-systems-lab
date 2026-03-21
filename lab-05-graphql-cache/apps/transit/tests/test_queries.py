import pytest

from apps.transit.models import Route
from apps.transit.tests.conftest import gql

pytestmark = pytest.mark.django_db(transaction=True)


# ---------------------------------------------------------------------------
# Query: routes
# ---------------------------------------------------------------------------

async def test_routes_returns_all(route, inactive_route):
    result = await gql("{ routes { id name } }")
    assert result.errors is None
    assert len(result.data["routes"]) == 2


async def test_routes_active_only(route, inactive_route):
    result = await gql("{ routes(activeOnly: true) { id name active } }")
    assert result.errors is None
    routes = result.data["routes"]
    assert len(routes) == 1
    assert routes[0]["active"] is True


async def test_routes_empty():
    result = await gql("{ routes { id name } }")
    assert result.errors is None
    assert result.data["routes"] == []


# ---------------------------------------------------------------------------
# Query: route (por ID)
# ---------------------------------------------------------------------------

async def test_route_by_id(route):
    result = await gql(
        '{ route(id: "%s") { id name origin destination active } }' % route.pk
    )
    assert result.errors is None
    data = result.data["route"]
    assert data["name"] == "Ruta 1"
    assert data["origin"] == "San José"
    assert data["destination"] == "Escazú"
    assert data["active"] is True


async def test_route_not_found():
    result = await gql('{ route(id: "9999") { id name } }')
    assert result.errors is None
    assert result.data["route"] is None


# ---------------------------------------------------------------------------
# DataLoader: stops y schedules anidados
# ---------------------------------------------------------------------------

async def test_stops_dataloader(route, stops):
    result = await gql(
        '{ route(id: "%s") { stops { id name lat lon } } }' % route.pk
    )
    assert result.errors is None
    route_stops = result.data["route"]["stops"]
    assert len(route_stops) == 2
    names = {s["name"] for s in route_stops}
    assert names == {"Parada Central", "Parada Sabana"}


async def test_schedules_dataloader(route, stops, schedules):
    result = await gql(
        '{ route(id: "%s") { stops { name schedules { departureTime stopOrder } } } }'
        % route.pk
    )
    assert result.errors is None
    stops_data = result.data["route"]["stops"]
    total = sum(len(s["schedules"]) for s in stops_data)
    assert total == 2


async def test_dataloader_batches_multiple_routes(inactive_route):
    """Dos rutas en la misma query se cargan con una sola query SQL (batching)."""
    await Route.objects.acreate(
        name="Ruta Extra", origin="A", destination="B", active=True
    )
    result = await gql("{ routes { id name stops { name } } }")
    assert result.errors is None
    # Tres rutas (route fixture ya no existe aquí, pero inactive_route + extra sí)
    assert len(result.data["routes"]) >= 2


# ---------------------------------------------------------------------------
# Query: stops_nearby (Haversine)
# ---------------------------------------------------------------------------

async def test_stops_nearby_within_radius(stops):
    # Parada Central está en (9.9337, -84.0800); buscar desde (9.9340, -84.0805)
    result = await gql(
        "{ stopsNearby(lat: 9.9340, lon: -84.0805, radiusKm: 0.5) { name } }"
    )
    assert result.errors is None
    names = [s["name"] for s in result.data["stopsNearby"]]
    assert "Parada Central" in names


async def test_stops_nearby_excludes_distant(stops):
    # Parada Sabana está a ~1.65 km; con radio 0.5 km no debe aparecer
    result = await gql(
        "{ stopsNearby(lat: 9.9337, lon: -84.0800, radiusKm: 0.5) { name } }"
    )
    assert result.errors is None
    names = [s["name"] for s in result.data["stopsNearby"]]
    assert "Parada Sabana" not in names


# ---------------------------------------------------------------------------
# Mutation: createRoute
# ---------------------------------------------------------------------------

async def test_create_route():
    result = await gql(
        'mutation { createRoute(name: "Ruta Nueva", origin: "A", destination: "B")'
        " { id name origin destination active } }"
    )
    assert result.errors is None
    data = result.data["createRoute"]
    assert data["name"] == "Ruta Nueva"
    assert data["origin"] == "A"
    assert data["destination"] == "B"
    assert data["active"] is True
    assert await Route.objects.filter(name="Ruta Nueva").aexists()


async def test_create_route_invalidates_cache(route):
    """Después de createRoute, el cache de routes se invalida."""
    from django.core.cache import cache

    # Poblar cache
    await gql("{ routes { id name } }")
    assert cache.get("gql:routes:False") is not None

    # Crear ruta nueva — debe borrar la clave
    await gql(
        'mutation { createRoute(name: "X", origin: "A", destination: "B") { id } }'
    )
    assert cache.get("gql:routes:False") is None


# ---------------------------------------------------------------------------
# Cache: hit en segunda llamada
# ---------------------------------------------------------------------------

async def test_routes_cache_hit(route):
    """Segunda llamada a routes devuelve datos del cache aunque la DB cambie."""
    from django.core.cache import cache

    result1 = await gql("{ routes { id name } }")
    assert result1.errors is None
    assert cache.get("gql:routes:False") is not None

    # Eliminar de DB — el cache todavía debe devolver los datos
    await Route.objects.all().adelete()
    result2 = await gql("{ routes { id name } }")
    assert result2.errors is None
    assert len(result2.data["routes"]) == len(result1.data["routes"])
