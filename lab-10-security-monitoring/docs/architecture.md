# Arquitectura — Lab 10: Security & Monitoring (Zabbix · Wazuh)

## Visión General

El lab-10 despliega dos sistemas complementarios de seguridad y monitoreo sobre el stack de transporte público:

- **Zabbix** — monitoreo de disponibilidad e infraestructura: estado de contenedores, CPU, memoria, triggers de alerta.
- **Wazuh** — detección de intrusiones y SIEM: recolección de eventos del sistema, correlación con reglas, alertas de seguridad.
- **run-all.sh** — pipeline de ejecución automatizada: build, espera de servicios, smoke tests, demo de eventos y teardown completo.

Ambos sistemas corren en Docker y se pueden operar de forma independiente.

---

## Diagrama de Componentes

```
┌──────────────────────────────────────────────────────────────────┐
│                       STACK ZABBIX                               │
│                                                                  │
│  Browser → http://localhost:8090                                 │
│               │                                                  │
│        ┌──────▼──────────────────────────────────────┐           │
│        │  zabbix-web  (nginx + PHP)                  │           │
│        │  UI de configuración y dashboards           │           │
│        └──────┬──────────────────────────────────────┘           │
│               │                                                  │
│        ┌──────▼──────────────────────────────────────┐           │
│        │  zabbix-server                              │           │
│        │  Motor de recolección y evaluación          │           │
│        │  Lee métricas del agente                    │           │
│        │  Evalúa triggers → genera alertas           │           │
│        └──────┬──────────────────┬───────────────────┘           │
│               │                  │                               │
│        ┌──────▼───────┐   ┌──────▼───────────────────────────┐   │
│        │  postgres    │   │  zabbix-agent2                   │   │
│        │  (Zabbix DB) │   │  Recolecta métricas del host     │   │
│        └──────────────┘   │  /var/run/docker.sock (ro)       │   │
│                           │    → containers.running          │   │
│                           │    → container_info[NAME,State]  │   │
│                           │    → container_stats[NAME,cpu]   │   │
│                           └──────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│                       STACK WAZUH                                │
│                                                                  │
│  Browser → https://localhost:5601 (perfil: siem)                 │
│               │                                                  │
│        ┌──────▼──────────────────────────────────────┐           │
│        │  wazuh-dashboard  (OpenSearch Dashboards)   │           │
│        │  Security Events · Threat Intelligence      │           │
│        └──────┬──────────────────────────────────────┘           │
│               │                                                  │
│        ┌──────▼──────────────────────────────────────┐           │
│        │  wazuh-indexer  (OpenSearch)                │           │
│        │  Indexado y búsqueda de eventos             │           │
│        │  ~1 GB heap · puerto 9200                   │           │
│        └──────┬──────────────────────────────────────┘           │
│               │                                                  │
│        ┌──────▼──────────────────────────────────────┐           │
│        │  wazuh-manager                              │           │
│        │  Recibe eventos (UDP 1514)                  │           │
│        │  Registra agentes (TCP 1515)                │           │
│        │  Aplica ruleset (predefinidas + custom)     │           │
│        │  REST API (TCP 55000)                       │           │
│        │                                             │           │
│        │  local_rules.xml:                           │           │
│        │    100001 → brute force SSH                 │           │
│        │    100002/3 → escalada de privilegio        │           │
│        │    100010/11/13 → eventos Docker            │           │
│        │    100020 → acceso a .env                   │           │
│        └──────┬──────────────────────────────────────┘           │
│               │  eventos                                         │
│        ┌──────▼──────────────────────────────────────┐           │
│        │  wazuh-agent                                │           │
│        │  (Ubuntu 22.04 + wazuh-agent 4.9.2)         │           │
│        │  Recolecta: syslog · auth.log · syscheck    │           │
│        │  Se registra automáticamente en el manager  │           │
│        └─────────────────────────────────────────────┘           │
└──────────────────────────────────────────────────────────────────┘
```

---

## Pipeline de Ejecución Automatizada (`run-all.sh`)

```
run-all.sh
  │
  ├── Paso 1: docker compose build + up -d
  │     └── construye imagen wazuh-agent si cambió el Dockerfile
  │
  ├── Paso 2: Instalar reglas y decoders de Wazuh
  │     ├── cat local_rules.xml   | docker compose exec -T wazuh-manager bash -c "cat > /var/ossec/etc/rules/..."
  │     ├── cat local_decoder.xml | docker compose exec -T wazuh-manager bash -c "cat > /var/ossec/etc/decoders/..."
  │     └── wazuh-control reload
  │           ↳ evita docker compose cp: falla silenciosamente en Git Bash/MSYS
  │             con paths Unix absolutos aunque MSYS_NO_PATHCONV=1 esté activo
  │
  ├── Paso 3: Esperar disponibilidad de servicios
  │     ├── wait_for_http: GET /security/user/authenticate → cualquier código HTTP ≥ 100
  │     ├── wait_for_http: GET http://localhost:8090/ con -L (sigue redirects)
  │     ├── loop: POST Zabbix API user.login hasta obtener token (DB init)
  │     └── loop: GET /agents?status=active hasta COUNT > 0
  │
  ├── Paso 4: bash tests/smoke_test.sh
  │     └── 14 checks: Docker services + Zabbix Web/API + Wazuh API/agents
  │
  ├── Paso 4b: bash demo.sh all
  │     ├── Escenario 1: Brute Force SSH → regla 5710/100001
  │     ├── Escenario 2: Escalada de privilegios → reglas 5302/100002/100003
  │     ├── Escenario 3: Acceso a .env → regla 100020
  │     ├── Escenario 5: Docker events → reglas 100010/100011/100013
  │     └── Escenario 4: Container stop/start → trigger Zabbix
  │
  ├── Paso 5: Resumen + reports/run_YYYYMMDD_HHMMSS.log
  │
  └── trap EXIT: docker compose down [-v] + docker image rm wazuh-agent
```

---

## Flujo de Datos

### Zabbix — Métricas de infraestructura

```
zabbix-agent2
  └── /var/run/docker.sock (read-only)
        ├── docker.containers.running          → ¿cuántos contenedores activos?
        ├── docker.containers.discovery        → lista de contenedores
        │     └── por cada {#NAME}:
        │           ├── State.Status           → "running" | "exited" | "paused"
        │           ├── cpu_percent            → % CPU
        │           └── memory_usage / limit   → bytes
        │
        └── [zabbix-server evalúa triggers]
              ├── State != "running" → alerta AVERAGE
              ├── CPU > 80%         → alerta WARNING
              └── running == 0      → alerta HIGH

zabbix-server → almacena en postgres → zabbix-web (UI)
```

### Wazuh — Eventos de seguridad

```
wazuh-agent (Ubuntu container)
  └── recolecta logs del sistema:
        ├── /var/log/auth.log   → intentos SSH, sudo, su
        ├── /var/log/syslog     → eventos generales y Docker
        └── syscheck            → cambios en archivos

  └── envía eventos al manager (UDP 1514)
        └── wazuh-manager aplica reglas:
              ├── ruleset predefinido (SSH, sudo, Docker…)
              └── local_rules.xml + local_decoder.xml (IDs 100001–100030)
                    ├── brute force SSH        → nivel 10
                    ├── escalada privilegios   → nivel 7–9
                    ├── eventos Docker         → nivel 3–5
                    └── acceso a .env          → nivel 10

  └── alertas escritas en /var/ossec/logs/alerts/alerts.json
        └── (perfil siem) indexadas en wazuh-indexer (OpenSearch)
              └── visualizadas en wazuh-dashboard
```

---

## Redes Docker

```
zabbix-net
  ├── postgres
  ├── zabbix-server
  ├── zabbix-agent
  └── zabbix-web

wazuh-net
  ├── wazuh-manager
  ├── wazuh-agent
  ├── wazuh-indexer   (perfil: siem)
  └── wazuh-dashboard (perfil: siem)
```

Los dos stacks están en redes separadas. No hay comunicación entre ellos por diseño — cada uno monitorea el entorno de forma independiente.

---

## Perfiles de Despliegue

| Perfil | Comando | Servicios | RAM estimada |
|--------|---------|-----------|--------------|
| Base | `docker compose up -d` | Zabbix completo + Wazuh Manager + Agent | ~2 GB |
| SIEM completo | `docker compose --profile siem up -d` | Base + Wazuh Indexer + Dashboard | ~6 GB |
| Automatizado | `bash run-all.sh` | Base (ciclo completo con teardown) | ~2 GB |

---

## Decisiones de Diseño

| Decisión | Alternativa | Motivo |
|----------|-------------|--------|
| Zabbix Agent 2 en lugar de Agent 1 | Agent 1 clásico | Agent 2 soporta el plugin nativo de Docker sin scripts externos |
| Docker socket montado read-only | API REST de Docker | El socket ro es el método estándar de Zabbix Agent 2 para métricas Docker |
| Wazuh Indexer/Dashboard como perfil `siem` | Siempre activos | Wazuh Indexer requiere ~1-2 GB heap; hacerlos opcionales permite correr el lab en equipos con menos RAM |
| `DISABLE_SECURITY_PLUGIN: true` en Indexer | TLS/certs completos | Para un lab de desarrollo evita la complejidad de generación de certificados; en producción se debe activar TLS |
| Instalación de reglas via stdin pipe | `docker compose cp` | `docker compose cp` falla silenciosamente en Git Bash/MSYS con paths Unix absolutos; el pipe vía stdin es independiente del sistema operativo |
| `wazuh-control reload` con fallback a `ossec-control` | Solo `ossec-control` | Wazuh 4.x renombró el binario; el fallback garantiza compatibilidad con variantes de imagen |
| IDs de reglas custom ≥ 100000 | Cualquier ID | Convención oficial de Wazuh; IDs < 100000 son del ruleset predefinido |
| Template Zabbix en YAML | XML | Zabbix 7.x soporta YAML nativo; más legible y fácil de mantener en Git |
| Contenedor `wazuh-agent` basado en Ubuntu 22.04 | Imagen oficial inexistente | Wazuh no publica imagen oficial del agente; Ubuntu LTS es la base recomendada en su documentación |
| `wait_for_http` acepta cualquier código HTTP ≥ 1xx | Solo 2xx (`curl -f`) | Wazuh API devuelve 401 en GET sin auth; Zabbix puede redirigir (302); `-f` provocaba falsos timeouts |
| Reporte en `reports/run_YYYYMMDD_HHMMSS.log` | Solo stdout | Permite auditar ejecuciones pasadas sin perder la salida del terminal |

---

## Puertos

| Servicio | Puerto (host) | Protocolo | Descripción |
|----------|---------------|-----------|-------------|
| `zabbix-web` | 8090 | HTTP | UI Zabbix — `Admin` / `zabbix` |
| `wazuh-dashboard` | 5601 | HTTPS | UI Wazuh — `admin` / `SecurePassword1!` |
| `wazuh-manager` | 1514 | UDP | Recepción de eventos de agentes |
| `wazuh-manager` | 1515 | TCP | Registro de agentes |
| `wazuh-manager` | 55000 | TCP | REST API |
