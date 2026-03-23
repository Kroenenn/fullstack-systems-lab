# Lab 02 — Django REST API + DRF + PostGIS

## Qué se construye

API REST para paradas y rutas de transporte público con soporte geoespacial. Este laboratorio introduce el patrón completo de desarrollo backend con Django: modelos relacionales, migraciones, serialización de datos, endpoints REST y consultas espaciales sobre geometrías reales con PostGIS.

Es la base sobre la que se construyen los laboratorios posteriores: el Lab 03 agrega WebSockets sobre esta misma API, el Lab 05 la expone mediante GraphQL, y el Lab 07 la instrumenta con OpenTelemetry.

### Tecnologías nuevas respecto al Lab 01

| Tecnología | Rol en el laboratorio |
|---|---|
| Django 5 | Framework web: ORM, migraciones, panel de administración, ciclo request/response |
| Django REST Framework | Serializers, ViewSets, autenticación por token, paginación, filtros |
| GeoDjango + PostGIS | Tipos de geometría en modelos, consultas espaciales (distancia, proximidad, intersección) |
| `postgis/postgis` | Imagen Docker con PostgreSQL y la extensión PostGIS preinstalada |

---

## Tecnologías

| Tecnología | Versión | Rol |
|---|---|---|
| Python | 3.12 | Lenguaje principal |
| Django | 5.x | Framework web |
| Django REST Framework | 3.x | Capa REST |
| GeoDjango | (incluido en Django) | Soporte geoespacial |
| PostgreSQL + PostGIS | 16 / 3.x | Base de datos relacional con extensión espacial |
| psycopg2 | 2.9+ | Driver Python → PostgreSQL |
| uv | latest | Gestión de dependencias |
| Docker / Compose | latest | Contenedores e infraestructura local |

---

## Estructura

```
lab-02-django-api/
├── docker-compose.yml         # PostGIS + contenedor Django
├── Dockerfile                 # Imagen Python con uv, GDAL y dependencias
├── pyproject.toml             # Dependencias del proyecto
├── manage.py                  # Punto de entrada de Django
├── config/                    # Configuración del proyecto Django
│   ├── __init__.py
│   ├── settings/
│   │   ├── base.py            # Settings comunes a todos los entornos
│   │   ├── local.py           # Overrides para desarrollo (DEBUG=True)
│   │   └── test.py            # Overrides para tests (hashing rápido)
│   ├── urls.py                # URLs raíz
│   └── wsgi.py
├── apps/
│   └── routes/                # App principal: paradas y rutas de transporte
│       ├── __init__.py
│       ├── models.py          # Modelos Stop y Route con geometría PostGIS
│       ├── serializers.py     # Serializers DRF con campos geoespaciales
│       ├── views.py           # ViewSets para la API REST
│       ├── urls.py            # Router DRF
│       ├── admin.py           # Registro en el panel de administración
│       ├── permissions.py     # Permisos personalizados DRF
│       ├── geospatial.py      # Consultas espaciales: proximidad, radio, intersección
│       └── tests/
│           ├── factories.py   # Factories con factory-boy para datos de test
│           ├── test_api.py    # Tests de endpoints con APIClient
│           └── test_models.py # Tests de modelos y consultas espaciales
├── docs/
│   └── architecture.md      # Arquitectura, flujo de datos y decisiones de diseño
└── README.md
```

---

## Variables de entorno

Crear un archivo `.env` en esta carpeta:

```env
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=lab02
POSTGRES_USER=lab02_user
POSTGRES_PASSWORD=lab02_pass
DJANGO_SECRET_KEY=cambiar-en-produccion-usar-valor-aleatorio-largo
DJANGO_DEBUG=True
```

---

## Ejecución

### 1. Levantar el entorno

Desde la raíz del repositorio, iniciar Docker Desktop:

```bash
python docker_ctl.py
# Opción 1 → Iniciar entorno
```

Desde esta carpeta:

```bash
docker compose up -d
```

### 2. Aplicar migraciones

```bash
docker compose exec app python manage.py migrate
```

### 3. Crear superusuario (opcional, para el panel de administración)

```bash
docker compose exec app python manage.py createsuperuser
```

### 4. Cargar datos de ejemplo

```bash
docker compose exec app python manage.py loaddata fixtures/stops.json
```

### 5. Verificar la API

Con el entorno levantado, la API está disponible en `http://localhost:8000/api/`.

```bash
# Listar paradas
curl http://localhost:8000/api/stops/

# Paradas en un radio de 1km desde un punto (lat, lon)
curl "http://localhost:8000/api/stops/nearby/?lat=9.9347&lon=-84.0875&radius=1000"
```

El panel de administración está disponible en `http://localhost:8000/admin/`.

### 6. Ejecutar los tests

```bash
docker compose exec app pytest tests/ -v
```

### 7. Detener el entorno

```bash
docker compose down
```

---

## Decisiones de diseño

### `PointField` en lugar de latitud/longitud separados

Una parada de transporte tiene una ubicación geográfica. La opción más intuitiva sería guardar dos campos `float`: `latitude` y `longitude`. Sin embargo, este laboratorio usa `PointField` de GeoDjango, que almacena el punto como un tipo geométrico nativo de PostGIS.

La diferencia es práctica:

| Enfoque | Consulta "paradas a menos de 500m" |
|---|---|
| `lat` + `lon` como floats | Calcular la fórmula de Haversine en Python, iterar todos los registros |
| `PointField` + PostGIS | `Stop.objects.filter(location__distance_lte=(punto, D(m=500)))` |

Con `PointField`, el cálculo de distancia lo ejecuta PostgreSQL directamente en SQL, con índices espaciales (`GIST`) que evitan recorrer toda la tabla. Para miles de paradas la diferencia de rendimiento es de órdenes de magnitud.

### Settings divididos por entorno

En lugar de un único `settings.py`, la configuración se divide en `base.py`, `local.py` y `test.py`. `base.py` contiene todo lo que no cambia entre entornos. Los archivos de entorno específico solo sobreescriben lo necesario. Esto evita condicionales `if DEBUG:` dentro del settings y hace más explícito qué cambia entre desarrollo, tests y producción.

---

## Conceptos que cubre este laboratorio

- Estructura de un proyecto Django con separación `config/` + `apps/`
- Definición de modelos con el ORM de Django y tipos geométricos de GeoDjango
- Migraciones: generación, aplicación y reversión
- Serializers de DRF: validación, representación y campos personalizados
- ViewSets y Router: endpoints CRUD automáticos con una sola clase
- Consultas espaciales con PostGIS: `ST_DWithin`, `ST_Distance`, `ST_Intersects`
- Panel de administración de Django con soporte de mapas geoespaciales
- Testing con `APIClient` de DRF: assertions sobre status codes, estructura y datos
