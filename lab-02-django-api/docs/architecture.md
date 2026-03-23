# Lab 02 — Arquitectura y Funcionamiento

Este documento explica la arquitectura de la API REST, el modelo de datos geoespacial y las decisiones de diseño.

---

## Visión General

```
┌────────────────────────────────────────────────────────────────┐
│                        Docker Network                          │
│                                                                │
│  Cliente HTTP                                                  │
│      │                                                         │
│      ▼                                                         │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                    Django (DRF)                          │  │
│  │                                                          │  │
│  │  JWT Auth ──▶ Permissions ──▶ ViewSets ──▶ Serializers │  │
│  │                                  │                       │  │
│  │                              Querysets                   │  │
│  └──────────────────────────────────┬───────────────────────┘  │
│                                     │ psycopg2                 │
│                                     ▼                          │
│                          ┌─────────────────┐                   │
│                          │  PostgreSQL      │                  │
│                          │  + PostGIS       │                  │
│                          │  (geometrías)    │                  │
│                          └─────────────────┘                   │
└────────────────────────────────────────────────────────────────┘
```

---

## Modelo de Datos

```
Stop (parada)
├── code: CharField (unique)
├── name: CharField
├── location: PointField (PostGIS)     ← coordenada GPS
├── zone: CharField (choices)
├── total_routes: IntegerField
└── is_active: BooleanField

Route (ruta)
├── code: CharField (unique)
├── name: CharField
├── origin: CharField
├── destination: CharField
├── path: LineStringField (PostGIS)    ← trazado geográfico (opcional)
├── stops: ManyToManyField → Stop
└── is_active: BooleanField

Schedule (horario)
├── route: ForeignKey → Route
├── stop: ForeignKey → Stop
├── departure_time: TimeField
└── stop_order: IntegerField
```

---

## Capas de la Aplicación

### Autenticación — JWT

`djangorestframework-simplejwt` emite tokens firmados con HMAC-SHA256. El flujo es:

```
POST /api/auth/token/        → { access, refresh }
POST /api/auth/token/refresh/ → { access }          (renueva con refresh)
```

Cada request a endpoints protegidos incluye `Authorization: Bearer <access_token>`. DRF valida la firma y extrae el usuario del payload sin consultar la base de datos.

### Permisos — `permissions.py`

Se implementa `IsOwnerOrReadOnly`: un permiso custom de DRF que permite lectura a cualquier usuario autenticado, pero escritura (`PUT`, `PATCH`, `DELETE`) solo al creador del objeto. Hereda de `BasePermission` y sobreescribe `has_object_permission()`.

### ViewSets

Se usa `ModelViewSet` de DRF que genera automáticamente los 5 endpoints REST:

| Método | URL | Acción |
|---|---|---|
| GET | `/api/routes/` | list |
| POST | `/api/routes/` | create |
| GET | `/api/routes/{id}/` | retrieve |
| PUT/PATCH | `/api/routes/{id}/` | update |
| DELETE | `/api/routes/{id}/` | destroy |

Además hay acciones custom (`@action`) para consultas geoespaciales.

### Consultas Geoespaciales — PostGIS

`geospatial.py` centraliza las queries geoespaciales:

```python
# Paradas dentro de un radio dado
Stop.objects.filter(
    location__distance_lte=(point, D(m=radius_m))
).order_by('location')
```

PostGIS convierte coordenadas GPS en objetos geométricos indexados con GiST. Las queries de distancia usan ese índice — sin PostGIS habría que calcular distancias en Python para cada fila de la tabla.

---

## Testing — pytest-django + factory_boy

### Factories

`factory_boy` genera objetos de modelo con datos realistas sin definirlos manualmente en cada test:

```python
class StopFactory(DjangoModelFactory):
    name = factory.Faker("street_name")
    location = factory.LazyFunction(lambda: Point(-84.08, 9.93))
    ...
```

### Fixtures de pytest-django

`@pytest.fixture` con `django_db` habilita acceso a la base de datos. Cada test corre en una transacción que se revierte al finalizar — aislamiento total sin necesidad de limpiar datos manualmente.

---

## Decisiones de Diseño

| Decisión | Alternativa | Razón |
|---|---|---|
| DRF ModelViewSet | APIView manual | Reduce boilerplate; el CRUD estándar se genera automáticamente |
| JWT (simplejwt) | Session auth / OAuth2 | Stateless, ideal para APIs consumidas por frontend desacoplado |
| PostGIS | Calcular distancias en Python | Índice GiST en DB hace queries geoespaciales O(log n) en lugar de O(n) |
| factory_boy | Fixtures estáticas / setUp | Factories son composables y generan datos únicos; evita colisiones entre tests |
| pytest-django | unittest.TestCase | Fixtures de pytest son más ergonómicas y componibles que setUp/tearDown |
| Separar `geospatial.py` | Queries inline en views | Centraliza la lógica de dominio geoespacial, testeable de forma independiente |
