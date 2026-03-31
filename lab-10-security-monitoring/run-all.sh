#!/usr/bin/env bash
# run-all.sh — Ejecución completa automatizada del Lab 10
#
# Flujo:
#   1. Levantar docker compose
#   2. Instalar reglas/decoders de Wazuh
#   3. Esperar a que todos los servicios estén listos
#   4. Ejecutar smoke tests
#   5. Ejecutar demo de eventos de seguridad
#   6. Guardar reporte en reports/
#   7. Bajar el stack y limpiar volúmenes
#
# Uso:
#   ./run-all.sh              → ciclo completo con limpieza final
#   ./run-all.sh --keep       → no baja el stack al terminar
#   ./run-all.sh --no-clean   → baja contenedores pero conserva volúmenes

set -euo pipefail
export MSYS_NO_PATHCONV=1

# ─────────────────────────────────────────────────────────────────
# Flags
# ─────────────────────────────────────────────────────────────────

KEEP_STACK=false
CLEAN_VOLUMES=true

for arg in "$@"; do
  case "$arg" in
    --keep)      KEEP_STACK=true ;;
    --no-clean)  CLEAN_VOLUMES=false ;;
    --help|-h)
      echo "Uso: $0 [--keep] [--no-clean]"
      echo "  --keep       No bajar el stack al finalizar"
      echo "  --no-clean   Bajar contenedores pero conservar volúmenes"
      exit 0
      ;;
    *)
      echo "Argumento desconocido: $arg"
      echo "Uso: $0 [--keep] [--no-clean]"
      exit 1
      ;;
  esac
done

# ─────────────────────────────────────────────────────────────────
# Constantes
# ─────────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPORTS_DIR="${SCRIPT_DIR}/reports"
TIMESTAMP=$(date '+%Y%m%d_%H%M%S')
REPORT_FILE="${REPORTS_DIR}/run_${TIMESTAMP}.log"

ZABBIX_URL="http://localhost:8090"
WAZUH_API="https://localhost:55000"
WAZUH_USER="wazuh"
WAZUH_PASS="wazuh"

# Timeouts
WAZUH_READY_TIMEOUT=180   # segundos máximos esperando wazuh-manager
ZABBIX_READY_TIMEOUT=120  # segundos máximos esperando zabbix-web
AGENT_READY_TIMEOUT=90    # segundos máximos esperando wazuh-agent activo

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'
BOLD='\033[1m'

# ─────────────────────────────────────────────────────────────────
# Helpers de output — escriben a terminal Y al reporte
# ─────────────────────────────────────────────────────────────────

mkdir -p "${REPORTS_DIR}"

# Redirige stdout/stderr al reporte conservando salida en terminal
exec > >(tee -a "${REPORT_FILE}") 2>&1

log()     { echo -e "${GREEN}[run]${NC} $*"; }
warn()    { echo -e "${YELLOW}[run]${NC} $*"; }
err()     { echo -e "${RED}[run]${NC} $*"; }
step()    { echo -e "\n${BLUE}${BOLD}══════════════════════════════════════${NC}"; \
            echo -e "${BLUE}${BOLD} $*${NC}"; \
            echo -e "${BLUE}${BOLD}══════════════════════════════════════${NC}"; }
ok()      { echo -e "  ${GREEN}OK${NC}   $*"; }
fail_msg(){ echo -e "  ${RED}FAIL${NC} $*"; }

# ─────────────────────────────────────────────────────────────────
# Limpieza al salir (trap)
# ─────────────────────────────────────────────────────────────────

CLEANUP_DONE=false

cleanup() {
  local exit_code=$?
  $CLEANUP_DONE && return
  CLEANUP_DONE=true

  if $KEEP_STACK; then
    echo ""
    warn "Stack conservado (--keep). Bajar manualmente con: docker compose down -v"
    echo ""
    return
  fi

  step "Limpieza — Bajando el stack"
  cd "${SCRIPT_DIR}"

  if $CLEAN_VOLUMES; then
    log "Ejecutando: docker compose down -v (contenedores + volúmenes)..."
    docker compose down -v 2>&1 || true
    log "Limpieza de imágenes de build (wazuh-agent)..."
    docker image rm "$(docker compose config --images 2>/dev/null | grep 'lab-10\|wazuh-agent' | head -1)" 2>/dev/null || true
  else
    log "Ejecutando: docker compose down (contenedores, sin volúmenes)..."
    docker compose down 2>&1 || true
  fi

  echo ""
  log "Reporte guardado en: ${REPORT_FILE}"

  if [[ $exit_code -ne 0 ]]; then
    err "El script terminó con errores (código $exit_code)."
  else
    log "Ejecución completada exitosamente."
  fi
}

trap cleanup EXIT

# ─────────────────────────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────────────────────────

echo ""
echo -e "${CYAN}${BOLD}╔══════════════════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}${BOLD}║  Lab 10 — Security Monitoring · Ejecución Automatizada   ║${NC}"
echo -e "${CYAN}${BOLD}╚══════════════════════════════════════════════════════════╝${NC}"
echo ""
log "Inicio: $(date '+%Y-%m-%d %H:%M:%S')"
log "Reporte: ${REPORT_FILE}"
$KEEP_STACK  && warn "Modo: --keep (stack no se bajará al finalizar)"
! $CLEAN_VOLUMES && warn "Modo: --no-clean (volúmenes conservados)"
echo ""

cd "${SCRIPT_DIR}"

# ─────────────────────────────────────────────────────────────────
# Paso 1 — Levantar el stack
# ─────────────────────────────────────────────────────────────────

step "Paso 1/5 — Levantar el stack Docker"

log "Construyendo imagen wazuh-agent si es necesario..."
docker compose build --quiet wazuh-agent

log "Iniciando servicios en background..."
docker compose up -d

log "Servicios solicitados:"
docker compose ps --format "table {{.Service}}\t{{.State}}\t{{.Status}}" 2>/dev/null || docker compose ps

# ─────────────────────────────────────────────────────────────────
# Paso 2 — Instalar reglas y decoders de Wazuh
# ─────────────────────────────────────────────────────────────────

step "Paso 2/5 — Instalar reglas y decoders de Wazuh"

install_wazuh_files() {
  local rules_src="${SCRIPT_DIR}/wazuh/rules/local_rules.xml"
  local decoder_src="${SCRIPT_DIR}/wazuh/decoders/local_decoder.xml"
  local rules_dst="/var/ossec/etc/rules/local_rules.xml"
  local decoder_dst="/var/ossec/etc/decoders/local_decoder.xml"

  # Esperar a que el contenedor wazuh-manager esté corriendo antes de copiar
  local waited=0
  until docker compose ps --format json 2>/dev/null \
      | python3 -c "
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
        d = json.loads(line)
        if 'wazuh-manager' in d.get('Service','') and d.get('State','') == 'running':
            print('ok'); break
    except: pass
" 2>/dev/null | grep -q "ok"; do
    if [[ $waited -ge 60 ]]; then
      err "wazuh-manager no arrancó en 60 s. Continuando de todos modos..."
      return 1
    fi
    printf "\r  Esperando que wazuh-manager inicie... %ds" "$waited"
    sleep 5
    waited=$((waited + 5))
  done
  echo ""

  # Usar pipe via stdin para evitar la conversión de paths de MSYS/Git Bash
  # que hace fallar a `docker compose cp` con rutas Unix absolutas en Windows.
  log "Copiando local_rules.xml..."
  docker compose exec -T wazuh-manager bash -c "cat > ${rules_dst}" \
    < "${rules_src}" 2>/dev/null \
    && ok "local_rules.xml instalado" \
    || { err "No se pudo instalar local_rules.xml — los escenarios custom fallarán"; return 1; }

  log "Copiando local_decoder.xml..."
  docker compose exec -T wazuh-manager bash -c "cat > ${decoder_dst}" \
    < "${decoder_src}" 2>/dev/null \
    && ok "local_decoder.xml instalado" \
    || { err "No se pudo instalar local_decoder.xml — los escenarios custom fallarán"; return 1; }

  log "Recargando reglas en wazuh-manager..."
  docker compose exec -T wazuh-manager bash -c \
    "/var/ossec/bin/wazuh-control reload" 2>/dev/null \
    && ok "Reglas recargadas (wazuh-control reload)" \
    || {
      # wazuh-control puede no existir en ciertas versiones; intentar ossec-control
      docker compose exec -T wazuh-manager bash -c \
        "/var/ossec/bin/ossec-control reload" 2>/dev/null \
        && ok "Reglas recargadas (ossec-control reload)" \
        || warn "Recarga devolvió error — puede ser normal si wazuh-manager aún está iniciando"
    }
}

install_wazuh_files || true

# ─────────────────────────────────────────────────────────────────
# Paso 3 — Esperar a que los servicios estén listos
# ─────────────────────────────────────────────────────────────────

step "Paso 3/5 — Esperar disponibilidad de servicios"

# Función genérica de espera con timeout
# Acepta cualquier código HTTP >= 1xx como "servicio disponible" (no usa -f).
# extra_curl_opts: flags adicionales, p.ej. "-k" para TLS sin verificar.
wait_for_http() {
  local name=$1
  local url=$2
  local timeout=$3
  local extra_curl_opts="${4:-}"
  local elapsed=0

  printf "  Esperando %s en %s" "$name" "$url"
  until [[ "$(curl -sk $extra_curl_opts -o /dev/null -w '%{http_code}' --max-time 5 "$url" 2>/dev/null)" =~ ^[1-9][0-9][0-9]$ ]]; do
    if [[ $elapsed -ge $timeout ]]; then
      echo ""
      fail_msg "$name no respondió en ${timeout}s"
      return 1
    fi
    printf "."
    sleep 5
    elapsed=$((elapsed + 5))
  done
  echo ""
  ok "$name disponible (${elapsed}s)"
}

# Wazuh Manager API — el endpoint raíz devuelve 401 sin auth; se usa el
# endpoint de login que devuelve 401 en GET (conexión establecida = listo).
wait_for_http "Wazuh Manager API" "${WAZUH_API}/security/user/authenticate" "$WAZUH_READY_TIMEOUT" "-k" || true

# Zabbix Web — seguir redirecciones para capturar el 200 final
wait_for_http "Zabbix Web" "${ZABBIX_URL}/" "$ZABBIX_READY_TIMEOUT" "-L" || true

# Zabbix API — esperar que la DB esté inicializada (nginx responde antes que la API)
log "Esperando que Zabbix API esté lista (DB init puede tardar ~60s extra)..."
zabbix_api_elapsed=0
zabbix_api_ok=false
while [[ $zabbix_api_elapsed -lt $ZABBIX_READY_TIMEOUT ]]; do
  ZBXTOKEN=$(curl -sf --max-time 8 -X POST "${ZABBIX_URL}/api_jsonrpc.php" \
    -H 'Content-Type: application/json' \
    -d '{"jsonrpc":"2.0","method":"user.login","params":{"username":"Admin","password":"zabbix"},"id":1}' \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('result',''))" 2>/dev/null || echo "")
  if [[ -n "$ZBXTOKEN" ]]; then
    printf "\r%-60s\n" " "   # limpiar línea del contador antes del ok
    ok "Zabbix API lista (${zabbix_api_elapsed}s)"
    zabbix_api_ok=true
    break
  fi
  printf "\r  Zabbix API aún no lista... %ds" "$zabbix_api_elapsed"
  sleep 5
  zabbix_api_elapsed=$((zabbix_api_elapsed + 5))
done
echo ""
$zabbix_api_ok || warn "Zabbix API no respondió en ${ZABBIX_READY_TIMEOUT}s — smoke test puede reportar fallo"

# Wazuh Agent — esperar registro activo
log "Esperando que wazuh-agent se registre como activo..."
WAZUH_TOKEN=$(curl -sf -k --max-time 15 \
  -u "${WAZUH_USER}:${WAZUH_PASS}" \
  -X POST "${WAZUH_API}/security/user/authenticate" \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['data']['token'])" 2>/dev/null || echo "")

agent_elapsed=0
agent_ok=false
while [[ $agent_elapsed -lt $AGENT_READY_TIMEOUT ]]; do
  if [[ -n "$WAZUH_TOKEN" ]]; then
    COUNT=$(curl -sf -k --max-time 10 \
      -H "Authorization: Bearer ${WAZUH_TOKEN}" \
      "${WAZUH_API}/agents?status=active" \
      | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d.get('data',{}).get('affected_items',[])))" \
      2>/dev/null || echo "0")
    if [[ "$COUNT" -gt 0 ]]; then
      printf "\r%-60s\n" " "
      ok "wazuh-agent activo (${agent_elapsed}s)"
      agent_ok=true
      break
    fi
  fi
  printf "\r  Agente aún no activo... %ds" "$agent_elapsed"
  sleep 5
  agent_elapsed=$((agent_elapsed + 5))
  # Renovar token si expiró
  WAZUH_TOKEN=$(curl -sf -k --max-time 15 \
    -u "${WAZUH_USER}:${WAZUH_PASS}" \
    -X POST "${WAZUH_API}/security/user/authenticate" \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['data']['token'])" 2>/dev/null || echo "")
done
echo ""
$agent_ok || warn "wazuh-agent no se registró en ${AGENT_READY_TIMEOUT}s — el demo puede funcionar igual"

# ─────────────────────────────────────────────────────────────────
# Paso 4 — Smoke tests + Demo
# ─────────────────────────────────────────────────────────────────

step "Paso 4/5 — Smoke tests"

SMOKE_EXIT=0
bash "${SCRIPT_DIR}/tests/smoke_test.sh" || SMOKE_EXIT=$?

if [[ $SMOKE_EXIT -ne 0 ]]; then
  warn "Smoke tests reportaron fallos — continuando con el demo de todas formas"
fi

step "Paso 4b/5 — Demo de eventos de seguridad"

DEMO_EXIT=0
bash "${SCRIPT_DIR}/demo.sh" all || DEMO_EXIT=$?

if [[ $DEMO_EXIT -ne 0 ]]; then
  warn "El demo terminó con código $DEMO_EXIT (puede ser normal si algún servicio tardó)"
fi

# ─────────────────────────────────────────────────────────────────
# Paso 5 — Reporte de resultados
# ─────────────────────────────────────────────────────────────────

step "Paso 5/5 — Resumen de resultados"

echo ""
echo -e "${BOLD}  Resultados:${NC}"
if [[ $SMOKE_EXIT -eq 0 ]]; then
  ok  "Smoke tests — PASS"
else
  fail_msg "Smoke tests — fallos detectados (ver log)"
fi

if [[ $DEMO_EXIT -eq 0 ]]; then
  ok  "Demo de eventos — completado"
else
  warn "Demo de eventos — terminó con advertencias (código $DEMO_EXIT)"
fi

echo ""
echo -e "${BOLD}  Accesos (mientras el stack esté corriendo):${NC}"
echo    "    Zabbix Web     → http://localhost:8090   (Admin / zabbix)"
echo    "    Wazuh API      → https://localhost:55000 (wazuh / wazuh)"
echo    "    Wazuh Dashboard→ https://localhost:5601  (perfil siem)"
echo ""
echo -e "${BOLD}  Reporte completo:${NC} ${REPORT_FILE}"
echo ""

# La limpieza la hace el trap EXIT
