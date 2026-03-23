# Lab 05 — Arquitectura y Funcionamiento

Este documento explica el esquema GraphQL, la estrategia de caching con Redis y la solución al problema N+1 con DataLoaders.

---

## Visión General

```
┌────────────────────────────────────────────────────────────────┐
│                        Docker Network                          │
│                                                                │
│  Cliente GraphQL                                               │
│       │  POST /graphql/                                        │
│       ▼                                                        │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                  Django + Strawberry                     │  │
│  │                                                          │  │
│  │   Query/Mutation ──▶ Resolver ──▶ Cache (Redis)?        │  │
│  │                          │           │                   │  │
│  │                          │     HIT  ◀─┘                  │  │
│  │                          │ MISS                          │  │
│  │                          ▼                               │  │
│  │               DataLoader (batch)                         │  │
│  │                          │                               │  │
│  │                          ▼                               │  │
│  └──────────────────────────┬───────────────────────────────┘  │
│                             │ ORM queries                      │
│                             ▼                                  │
│                    ┌─────────────────┐                         │
│                    │   PostgreSQL    │                         │
│                    │ Route/Stop/     │                         │
│                    │ Schedule        │                         │
│                    └─────────────────┘                         │
│                                                                │
│  ┌─────────────────┐                                           │
│  │     Redis       │ ← cache de queries GraphQL                │
│  └─────────────────┘                                           │
└────────────────────────────────────────────────────────────────┘
```

---

## Esquema GraphQL

```graphql
type Route {
    id: ID!
    name: String!
    origin: String!
    destination: String!
    active: Boolean!
    stops: [Stop!]!          # resuelto por DataLoader
}

type Stop {
    id: ID!
    name: String!
    lat: Float!
    lon: Float!
    schedules: [Schedule!]!  # resuelto por DataLoader
}

type Query {
    routes(activeOnly: Boolean): [Route!]!
    route(id: ID!): Route
    stopsNearby(lat: Float!, lon: Float!, radiusKm: Float!): [Stop!]!
}

type Mutation {
    createRoute(...): Route!
    updateRoute(...): Route!
    deleteRoute(id: ID!): Boolean!
}
```

---

## El Problema N+1 y DataLoaders

### Sin DataLoaders

Una query que pide 10 rutas con sus paradas genera:
```
1 query → SELECT * FROM routes          (10 rutas)
10 queries → SELECT * FROM stops WHERE route_id = ?   (una por ruta)
= 11 queries totales
```

Con 100 rutas serían 101 queries. Con relaciones anidadas (stops → schedules), se multiplica exponencialmente.

### Con DataLoaders

`StopsByRouteLoader` acumula todos los `route_id` solicitados durante la resolución de un request y los resuelve en **una sola query**:

```python
class StopsByRouteLoader(DataLoader):
    async def batch_load_fn(self, route_ids):
        stops = await Stop.objects.filter(route_id__in=route_ids)
        # agrupa por route_id y devuelve en el mismo orden
        ...
```

```
1 query → SELECT * FROM routes WHERE id IN (...)
1 query → SELECT * FROM stops WHERE route_id IN (...)
1 query → SELECT * FROM schedules WHERE stop_id IN (...)
= 3 queries totales, independientemente del número de rutas
```

---

## Caching con Redis

El decorator de cache envuelve los resolvers de lectura:

```python
def cached(key_fn, ttl=300):
    def resolver(...):
        key = f"gql:{key_fn(...)}"
        if result := cache.get(key):
            return result
        result = db_query(...)
        cache.set(key, result, ttl)
        return result
```

Las mutations invalidan las claves afectadas con `cache.delete_pattern("gql:routes:*")`.

**TTL de 5 minutos (300s):** Balance entre frescura de datos (rutas no cambian frecuentemente) y reducción de carga a la DB.

---

## Playground GraphQL

Strawberry incluye una UI interactiva en `http://localhost:8005/graphql/`. El renderer HTML requiere que `REST_FRAMEWORK` tenga `DEFAULT_RENDERER_CLASSES` configurado con `JSONRenderer` únicamente — de lo contrario Django busca templates de DRF que no existen.

---

## Decisiones de Diseño

| Decisión | Alternativa | Razón |
|---|---|---|
| Strawberry | graphene-django | Strawberry usa type annotations nativas de Python; graphene requiere clases heredadas con sintaxis propia |
| DataLoaders async | prefetch_related de Django | DataLoaders son agnósticos al ORM y funcionan en contexto async (ASGI) |
| Redis para cache | Memcached / locmem | Redis persiste ante reinicios, soporta `delete_pattern`, y ya está en el stack |
| Haversine en Python | PostGIS / extensión pg_sphere | Sin PostGIS en este lab, Haversine en Python es suficiente para radio de búsqueda de paradas |
| TTL 5 min | TTL más largo / sin TTL | Las rutas cambian poco pero el sistema debe reflejar cambios sin reinicio |
