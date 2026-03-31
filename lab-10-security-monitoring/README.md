# Lab 10 — Security & Monitoring: Zabbix + Wazuh

Monitoreo de infraestructura y detección de intrusiones para el stack de transporte público. Zabbix observa la salud de los contenedores Docker; Wazuh detecta eventos de seguridad en tiempo real.

---

## Stack

| Componente | Tecnología |
|---|---|
| **Monitoreo de infraestructura** | Zabbix 7.0 |
| **Agente de monitoreo** | Zabbix Agent 2 |
| **UI Zabbix** | Zabbix Web (nginx) |
| **DB Zabbix** | PostgreSQL 16 |
| **SIEM / IDS** | Wazuh 4.9 |
| **Indexador de eventos** | Wazuh Indexer (OpenSearch) — perfil `siem` |
| **UI Wazuh** | Wazuh Dashboard — perfil `siem` |
| **Infraestructura** | Docker · Docker Compose |

---

## Conceptos Demostrados

### Zabbix — Monitoreo de infraestructura
Zabbix Server recolecta métricas del host y de los contenedores Docker a través del Zabbix Agent 2. El agente se conecta al socket Docker (`/var/run/docker.sock`) para reportar estado, CPU y memoria de cada contenedor. Los templates definen qué métricas recolectar y qué triggers generan alertas.

### Wazuh — Detección de intrusiones (SIEM/IDS)
Wazuh Manager recibe eventos del Wazuh Agent que corre en un contenedor. El manager aplica reglas (predefinidas + custom) para detectar patrones: intentos de autenticación fallidos, escalada de privilegios, cambios en archivos críticos, y eventos del demonio Docker. Los eventos se indexan en Wazuh Indexer (OpenSearch) y se visualizan en el Dashboard.

### Reglas custom
`wazuh/rules/local_rules.xml` añade detección específica para el entorno del lab:
- Brute force SSH (≥5 intentos fallidos en 60 s)
- Eventos del demonio Docker (container start/stop/kill)
- Intentos de escalada de privilegios (sudo/su)
- Acceso a archivos `.env` (detección de posible exfiltración de secrets)

### Template Zabbix para Docker
`zabbix/templates/docker-monitoring.yaml` es un template importable que provee:
- Items globales: contenedores running, total, versión Docker, imágenes
- Discovery rule: escanea contenedores y crea items automáticamente por cada uno
- Trigger prototypes: alerta WARNING cuando un contenedor sale del estado `running` o CPU > 80%

---

## Estructura

```
lab-10-security-monitoring/
├── docker-compose.yml
├── Dockerfile.agent             # Ubuntu 22.04 + wazuh-agent 4.9.2
├── docker-entrypoint-agent.sh   # Registro automático del agente en el manager
├── run-all.sh                   # Ejecución completa automatizada (up → test → demo → down)
├── demo.sh                      # Genera eventos de prueba (brute force, .env, container stop…)
├── reports/                     # Logs de cada ejecución de run-all.sh (run_YYYYMMDD_HHMMSS.log)
├── zabbix/
│   └── templates/
│       └── docker-monitoring.yaml   # Template Zabbix 7.x importable
├── wazuh/
│   ├── rules/
│   │   └── local_rules.xml          # Reglas custom IDs 100001–100030
│   └── decoders/
│       └── local_decoder.xml        # Decoders custom para eventos Docker y audit
├── tests/
│   └── smoke_test.sh            # Verifica stack via Zabbix API + Wazuh API
├── docs/
│   └── architecture.md
└── README.md
```

---

## Requisitos del Host

> **Importante:** Este lab es el más demandante en recursos del repositorio.

| Recurso | Base (Zabbix + Wazuh Manager) | SIEM completo (`--profile siem`) |
|---|---|---|
| RAM disponible | ~2 GB | ~6 GB |
| CPU | 2 cores | 2 cores |
| Disco | 2 GB libres | 4 GB libres |

---

## Ejecución Automatizada

`run-all.sh` ejecuta el ciclo completo sin intervención manual: levanta el stack, instala las reglas de Wazuh, espera a que todos los servicios estén listos, ejecuta los smoke tests, corre el demo de eventos de seguridad, guarda el reporte y baja el stack con limpieza de volúmenes.

```bash
cd lab-10-security-monitoring
bash run-all.sh
```

Opciones disponibles:

| Flag | Comportamiento |
|---|---|
| *(sin flags)* | Ciclo completo con limpieza final (`docker compose down -v`) |
| `--keep` | No baja el stack al finalizar (útil para inspeccionar la UI) |
| `--no-clean` | Baja contenedores pero conserva los volúmenes |

El reporte completo de cada ejecución se guarda en `reports/run_YYYYMMDD_HHMMSS.log`.

> **Nota Zabbix (escenario 4):** el trigger de container stop/start requiere que Zabbix haya establecido baseline con el agente. En un stack recién iniciado puede no disparar; en ejecuciones subsiguientes con `--keep` o con el stack ya caliente el trigger se activa correctamente.

---

## Inicio Rápido (Manual)

Si se prefiere controlar cada paso manualmente:

### 1. Levantar el stack base

```bash
cd lab-10-security-monitoring
docker compose up -d
```

> **Windows:** todos los comandos bash ejecutar desde **Git Bash** o **WSL**.

### 2. Esperar que Wazuh Manager esté completamente listo

El manager tarda **3-5 minutos** en inicializar todos sus servicios internos. Verificar el progreso:

```bash
docker compose logs -f wazuh-manager 2>&1 | grep -i "started\|listening\|vulnerability"
```

Cuando aparezca `vulnerability-scanner: INFO: Vulnerability scanner module started`, el manager está listo.

### 3. Verificar servicios

```bash
docker compose ps
```

Todos los servicios deben aparecer con estado `running` o `healthy`.

### 4. Acceder a las interfaces web

| Servicio | URL | Credenciales |
|---|---|---|
| **Zabbix Web** | http://localhost:8090 | `Admin` / `zabbix` |
| **Wazuh REST API** | https://localhost:55000 | `wazuh` / `wazuh` |
| **Wazuh Dashboard** | https://localhost:5601 | `admin` / `SecurePassword1!` |

> Wazuh Dashboard requiere `--profile siem` (ver sección [SIEM completo](#siem-completo-perfil-siem)).

---

## Zabbix — Configuración

### Importar el template de Docker

1. Abrir Zabbix Web en http://localhost:8090 (`Admin` / `zabbix`)
2. Ir a **Data collection → Templates**
3. Click en **Import** (esquina superior derecha)
4. Seleccionar `zabbix/templates/docker-monitoring.yaml`
5. Dejar los checkboxes por defecto y click **Import**

### Crear el host del agente Docker

El agente no se registra automáticamente — hay que crear el host manualmente.

> **Importante:** el campo **Host name** debe coincidir exactamente con el hostname que reporta el agente (`zabbix-agent`). Los items son de tipo ACTIVE — el agente se conecta al servidor y se identifica por ese nombre. Si no coincide, los datos no llegan y el ZBX queda gris.

1. Ir a **Data collection → Hosts → Create host**
2. En la pestaña **Host**:
   - **Host name:** `zabbix-agent` ← debe ser exactamente este valor
   - **Visible name:** `docker-host` ← nombre visible en la UI (opcional)
   - **Groups:** `Linux servers`
   - **Interfaces → Add → Agent:**
     - Seleccionar **DNS** (no IP)
     - DNS name: `zabbix-agent`
     - Port: `10050`
3. En la pestaña **Templates:**
   - Click **Select** → buscar `Docker monitoring` → seleccionar → **Select**
4. Click **Add**

Tras ~60 segundos el host aparece con estado **ZBX** verde y las métricas de contenedores empiezan a llegar.

### Ver métricas

- **Monitoring → Latest data** → filtrar por host `docker-host` — métricas en tiempo real
- **Monitoring → Problems** — alertas activas
- **Monitoring → Dashboard** — vista general

---

## Wazuh — Configuración

### Cargar las reglas custom (manual)

> `run-all.sh` realiza este paso automáticamente. Solo es necesario en ejecución manual.

Las reglas se instalan via stdin para evitar problemas de conversión de paths en Git Bash/MSYS:

```bash
# Instalar reglas
docker compose exec -T wazuh-manager bash -c \
  "cat > /var/ossec/etc/rules/local_rules.xml" \
  < wazuh/rules/local_rules.xml

# Instalar decoders
docker compose exec -T wazuh-manager bash -c \
  "cat > /var/ossec/etc/decoders/local_decoder.xml" \
  < wazuh/decoders/local_decoder.xml

# Recargar
docker compose exec -T wazuh-manager /var/ossec/bin/wazuh-control reload
```

> **Nota:** `docker compose cp` falla silenciosamente en Git Bash con paths Unix absolutos aunque `MSYS_NO_PATHCONV=1` esté activo; el método de pipe vía stdin evita este problema.

### Verificar que el agente está conectado

```bash
MSYS_NO_PATHCONV=1 docker compose exec wazuh-manager /var/ossec/bin/agent_control -l
```

Debe mostrar el agente `docker-agent` con estado `Active`.

### Probar reglas con wazuh-logtest

`wazuh-logtest` permite verificar que un evento activa la regla esperada sin necesidad de generar tráfico real:

```bash
MSYS_NO_PATHCONV=1 docker compose exec wazuh-manager /var/ossec/bin/wazuh-logtest
```

Pegar este evento cuando pida input:

```
Dec 10 01:00:01 server sshd[1234]: Failed password for invalid user root from 10.0.0.1 port 22 ssh2
```

Respuesta esperada: `Rule: 5710 (level 5) -> 'sshd: Attempt to login using a non-existent user'`. Con 5+ eventos seguidos del mismo IP dispararía la regla 5760 y luego la custom 100001 (nivel 10).

### Ver alertas sin UI (sin perfil siem)

```bash
MSYS_NO_PATHCONV=1 docker compose exec wazuh-manager tail -f /var/ossec/logs/alerts/alerts.json
```

Salida legible (una línea por alerta):

```bash
MSYS_NO_PATHCONV=1 docker compose exec wazuh-manager tail -f /var/ossec/logs/alerts/alerts.json \
  | python3 -c "
import sys, json
for line in sys.stdin:
    if not line.strip(): continue
    try:
        a = json.loads(line)
        lvl = a['rule']['level']
        desc = a['rule']['description']
        print(f'[Nivel {lvl:>2}] {desc}')
    except: pass
"
```

---

## SIEM completo (perfil siem)

Para activar Wazuh Indexer + Dashboard (requiere ~4 GB RAM adicionales):

```bash
docker compose --profile siem up -d
```

Acceder al Dashboard en https://localhost:5601 (`admin` / `SecurePassword1!`).

---

## Solo Zabbix

Si el host no tiene recursos suficientes para Wazuh:

```bash
docker compose up -d postgres zabbix-server zabbix-agent zabbix-web
```

Requiere ~512 MB de RAM.

---

## Tests y Demo

### Ejecución completa automatizada

```bash
bash run-all.sh              # up → install rules → wait → smoke → demo → down -v
bash run-all.sh --keep       # igual pero no baja el stack al finalizar
bash run-all.sh --no-clean   # baja contenedores, conserva volúmenes
```

### Smoke test — verificar que el stack está operativo

```bash
bash tests/smoke_test.sh
```

Verifica via API: Docker containers, Zabbix Web (HTTP + API login + hosts + problemas), Wazuh Manager API (token JWT + agentes conectados + versión), y opcionalmente Wazuh Indexer + Dashboard.

Salida esperada (stack base sin perfil siem):

```
── Docker services ──────────────────────────────────
  PASS  postgres → running
  PASS  zabbix-server → running
  PASS  zabbix-agent → running
  PASS  zabbix-web → running
  PASS  wazuh-manager → running
  PASS  wazuh-agent → running

── Zabbix Web (HTTP) ────────────────────────────────
  PASS  Zabbix Web responde en http://localhost:8090 (HTTP 200)

── Zabbix API ───────────────────────────────────────
  PASS  Zabbix API login exitoso (token obtenido)
  PASS  Zabbix tiene 1 host(s) activo(s) configurado(s)
  PASS  Zabbix sin problemas críticos activos

── Wazuh Manager API ────────────────────────────────
  PASS  Wazuh Manager API responde en https://localhost:55000 (token JWT obtenido)
  PASS  Wazuh tiene 1 agente(s) activo(s)
  PASS  Wazuh Manager versión: 4.9.2

────────────────────────────────────────
  Resultado: 14 passed · 0 failed · 14 checks
  Stack operativo.
```

### Demo — generar eventos de seguridad

```bash
bash demo.sh              # todos los escenarios
bash demo.sh zabbix       # solo escenarios Zabbix (container stop/start)
bash demo.sh wazuh        # solo escenarios Wazuh (brute force, sudo, .env)
bash demo.sh brute        # solo brute force SSH
bash demo.sh dotenv       # solo acceso a archivo .env
bash demo.sh container    # solo stop/start de contenedor
```

| Escenario | Regla activada | Severidad | Dónde verlo |
|---|---|---|---|
| Brute force SSH | 100001 | nivel 10 | `alerts.json` · Wazuh Dashboard → Security Events |
| Escalada de privilegios | 100002/100003 | nivel 7–9 | `alerts.json` · Wazuh Dashboard → Security Events |
| Acceso a `.env` | 100020 | nivel 10 | `alerts.json` · Wazuh Dashboard → Security Events |
| Eventos Docker | 100010/100011/100013 | nivel 3–5 | `alerts.json` · Wazuh Dashboard → Security Events |
| Container stop | trigger Zabbix | AVERAGE | Zabbix → Monitoring → Problems |

---

## Puertos

| Servicio | Puerto (host) | Descripción |
|---|---|---|
| `zabbix-web` | 8090 | Zabbix UI (HTTP) |
| `wazuh-manager` | 1514 | Recepción de eventos de agentes (UDP) |
| `wazuh-manager` | 1515 | Registro de agentes (TCP) |
| `wazuh-manager` | 55000 | Wazuh REST API (HTTPS) |
| `wazuh-dashboard` | 5601 | Wazuh Dashboard (HTTPS) — perfil `siem` |

---

## Qué Demuestra Este Laboratorio

- **Zabbix** como solución de monitoreo de infraestructura: templates, items, discovery rules, triggers, y alertas
- **Zabbix Agent 2** con acceso al socket Docker para métricas de contenedores
- **Wazuh** como SIEM/IDS: recolección de eventos, correlación con reglas, y visualización
- **Reglas custom Wazuh** con IDs 100001–100030 y mapeo MITRE ATT&CK
- **OpenSearch** como backend de indexado de eventos de seguridad
- **Automatización de ciclo completo** (`run-all.sh`): build, health-wait, test, demo, teardown
- Separación de responsabilidades: Zabbix para disponibilidad/rendimiento, Wazuh para seguridad
- Instalación de configuración via stdin pipe para compatibilidad con Git Bash en Windows
