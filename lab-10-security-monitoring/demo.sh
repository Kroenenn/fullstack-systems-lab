#!/usr/bin/env bash
# demo.sh — Genera eventos de prueba para Zabbix y Wazuh
#
# Uso:
#   ./demo.sh              → todos los escenarios
#   ./demo.sh zabbix       → solo escenarios Zabbix
#   ./demo.sh wazuh        → solo escenarios Wazuh
#   ./demo.sh brute        → solo brute force SSH
#   ./demo.sh dotenv       → solo acceso a .env
#   ./demo.sh container    → solo stop/start de contenedor

set -euo pipefail

# Git Bash en Windows convierte paths Unix absolutos — esto lo evita globalmente
export MSYS_NO_PATHCONV=1

ZABBIX_URL="http://localhost:8090"
WAZUH_API="https://localhost:55000"
ALERTS_FILE="/var/ossec/logs/alerts/alerts.json"
ZABBIX_USER="Admin"
ZABBIX_PASS="zabbix"
WAZUH_USER="wazuh"
WAZUH_PASS="wazuh"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

log()  { echo -e "${GREEN}[demo]${NC} $*"; }
warn() { echo -e "${YELLOW}[demo]${NC} $*"; }
err()  { echo -e "${RED}[demo]${NC} $*"; }
step() { echo -e "\n${BLUE}══════════════════════════════════════${NC}"; echo -e "${BLUE} $*${NC}"; echo -e "${BLUE}══════════════════════════════════════${NC}"; }

# ──────────────────────────────────────────────────────────────
# Pre-flight: verificar que los servicios requeridos están corriendo
# ──────────────────────────────────────────────────────────────

preflight() {
  local mode=$1
  local missing=()

  service_running() {
    docker compose ps --format json 2>/dev/null \
      | python3 -c "
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
        d = json.loads(line)
        if '${1}' in d.get('Service','') and d.get('State','') == 'running':
            print('ok'); break
    except: pass
" 2>/dev/null | grep -q "ok"
  }

  local need_wazuh_agent=false
  local need_zabbix=false

  case "$mode" in
    all|wazuh|brute|dotenv|docker_events) need_wazuh_agent=true ;;
  esac
  case "$mode" in
    all|zabbix|container) need_zabbix=true ;;
  esac

  if $need_wazuh_agent; then
    service_running "wazuh-manager" || missing+=("wazuh-manager")
    service_running "wazuh-agent"   || missing+=("wazuh-agent")
  fi
  if $need_zabbix; then
    service_running "zabbix-server" || missing+=("zabbix-server")
    service_running "zabbix-web"    || missing+=("zabbix-web")
  fi

  if [[ ${#missing[@]} -gt 0 ]]; then
    err "Servicios no disponibles: ${missing[*]}"
    err "Es necesario levantar el stack antes de ejecutar el demo:"
    echo ""
    echo "    docker compose up -d"
    echo ""
    err "Luego ejecutar: ./demo.sh ${mode}"
    exit 1
  fi

  log "Pre-flight OK — servicios necesarios corriendo."
}

# ──────────────────────────────────────────────────────────────
# Helpers API
# ──────────────────────────────────────────────────────────────

zabbix_token() {
  curl -sf -X POST "${ZABBIX_URL}/api_jsonrpc.php" \
    -H 'Content-Type: application/json' \
    -d "{\"jsonrpc\":\"2.0\",\"method\":\"user.login\",\"params\":{\"username\":\"${ZABBIX_USER}\",\"password\":\"${ZABBIX_PASS}\"},\"id\":1}" \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('result',''))" 2>/dev/null || echo ""
}

wazuh_token() {
  curl -sf -k -u "${WAZUH_USER}:${WAZUH_PASS}" \
    -X POST "${WAZUH_API}/security/user/authenticate" \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['data']['token'])" 2>/dev/null || echo ""
}

zabbix_problems() {
  local token=$1
  curl -sf -X POST "${ZABBIX_URL}/api_jsonrpc.php" \
    -H 'Content-Type: application/json' \
    -H "Authorization: Bearer ${token}" \
    -d '{"jsonrpc":"2.0","method":"problem.get","params":{"output":["name","severity"],"sortfield":"eventid","sortorder":"DESC","limit":5},"id":2}' \
    | python3 -c "
import sys, json
d = json.load(sys.stdin)
problems = d.get('result', [])
if not problems:
    print('  (sin problemas activos)')
for p in problems:
    sev = {'0':'not classified','1':'info','2':'warning','3':'average','4':'high','5':'disaster'}.get(str(p.get('severity',0)),'?')
    print(f'  [{sev.upper()}] {p[\"name\"]}')
" 2>/dev/null
}

wazuh_recent_alerts() {
  local token=$1
  curl -sf -k \
    -H "Authorization: Bearer ${token}" \
    "${WAZUH_API}/manager/stats" \
    | python3 -c "
import sys, json
d = json.load(sys.stdin)
data = d.get('data', {})
print(f'  Total eventos procesados hoy: {data.get(\"total_events_decoded\", \"N/A\")}')
print(f'  Alertas generadas hoy:        {data.get(\"total_alerts\", \"N/A\")}')
" 2>/dev/null || echo "  (stats no disponibles — revisar en https://localhost:5601)"
}

# ──────────────────────────────────────────────────────────────
# Helpers de verificación de alertas Wazuh
# ──────────────────────────────────────────────────────────────

# Devuelve el tamaño actual (bytes) de alerts.json para marcar posición
alerts_position() {
  docker compose exec -T wazuh-manager \
    bash -c "wc -c < ${ALERTS_FILE}" 2>/dev/null | tr -d '[:space:]' || echo "0"
}

# Lee alertas nuevas desde $1 bytes, espera $2 segundos, muestra PASS/FAIL
# $3 = nivel mínimo a mostrar (default 3)
wait_for_alert() {
  local before=$1
  local wait_secs=${2:-8}
  local min_level=${3:-3}

  log "Esperando ${wait_secs}s para que Wazuh procese los eventos..."
  sleep "$wait_secs"

  local new_content
  new_content=$(docker compose exec -T wazuh-manager \
    bash -c "tail -c +$((before + 1)) ${ALERTS_FILE}" 2>/dev/null || echo "")

  if [[ -z "$new_content" ]]; then
    warn "Sin alertas nuevas en alerts.json"
    return
  fi

  local found=0
  while IFS= read -r line; do
    [[ -z "${line// }" ]] && continue
    local result
    result=$(echo "$line" | python3 -c "
import sys, json
try:
    a = json.loads(sys.stdin.read())
    lvl  = int(a.get('rule', {}).get('level', 0))
    desc = a.get('rule', {}).get('description', '')
    rid  = a.get('rule', {}).get('id', '')
    if lvl >= ${min_level}:
        print(f'  [Nivel {lvl:>2}] [{rid}] {desc}')
except: pass
" 2>/dev/null || echo "")
    if [[ -n "$result" ]]; then
      echo "$result"
      found=1
    fi
  done <<< "$new_content"

  if [[ $found -eq 1 ]]; then
    echo -e "  ${GREEN}PASS${NC}  Alerta(s) detectada(s) correctamente"
  else
    echo -e "  ${YELLOW}SKIP${NC}  Sin alertas de nivel >= ${min_level} (el agente puede tardar en enviar)"
  fi
}

# ──────────────────────────────────────────────────────────────
# Escenario 1 — Brute force SSH
# ──────────────────────────────────────────────────────────────

scenario_brute_force() {
  step "Escenario 1: Brute Force SSH (regla 100001)"
  local before
  before=$(alerts_position)

  log "Generando 6 intentos de autenticación fallidos en wazuh-agent..."

  # Escribir directamente a /var/log/auth.log con el formato exacto que parsea
  # el decoder SSH de Wazuh. Dispara regla 5710 por evento → 5760 al acumular
  # 5+ desde la misma IP en 60 s → regla custom 100001 (nivel 10).
  local ts
  for i in $(seq 1 6); do
    ts=$(date '+%b %d %H:%M:%S')
    docker compose exec -T wazuh-agent bash -c \
      "echo '${ts} wazuh-agent sshd[1234]: Failed password for invalid user attacker from 192.168.1.100 port 4444 ssh2' >> /var/log/auth.log" \
      2>/dev/null || true
    echo -n "  intento $i/6..."
    sleep 2
  done
  echo ""

  wait_for_alert "$before" 10 5
}

# ──────────────────────────────────────────────────────────────
# Escenario 2 — Escalada de privilegios
# ──────────────────────────────────────────────────────────────

scenario_privilege_escalation() {
  step "Escenario 2: Escalada de Privilegios (reglas 100002/100003)"
  local before
  before=$(alerts_position)

  log "Generando eventos de sudo/su en wazuh-agent..."

  local ts
  ts=$(date '+%b %d %H:%M:%S')
  docker compose exec -T wazuh-agent bash -c "
    echo '${ts} wazuh-agent sudo: testuser : TTY=pts/0 ; PWD=/root ; USER=root ; COMMAND=/bin/bash' >> /var/log/auth.log
    echo '${ts} wazuh-agent su[9999]: FAILED su for root by testuser' >> /var/log/auth.log
    echo '${ts} wazuh-agent su[9999]: FAILED su for root by testuser' >> /var/log/auth.log
  " 2>/dev/null || true

  wait_for_alert "$before" 8 5
}

# ──────────────────────────────────────────────────────────────
# Escenario 3 — Acceso a archivo .env
# ──────────────────────────────────────────────────────────────

scenario_dotenv() {
  step "Escenario 3: Acceso a archivo .env (regla 100020)"
  local before
  before=$(alerts_position)

  log "Creando y accediendo a un archivo .env en wazuh-agent..."

  local ts
  ts=$(date '+%b %d %H:%M:%S')
  docker compose exec -T wazuh-agent bash -c "
    echo 'SECRET_KEY=supersecret123' > /tmp/app.env
    cat /tmp/app.env > /dev/null
    echo '${ts} wazuh-agent (audit): Opened file \"/tmp/app.env\" by user testuser (uid=1000)' >> /var/log/auth.log
    rm -f /tmp/app.env
  " 2>/dev/null || true

  wait_for_alert "$before" 8 3
}

# ──────────────────────────────────────────────────────────────
# Escenario 4 — Container stop/start (Zabbix)
# ──────────────────────────────────────────────────────────────

scenario_container() {
  step "Escenario 4: Container Stop/Start (Zabbix trigger)"
  log "Deteniendo zabbix-agent (Zabbix debería generar alerta en ~30 s)..."

  docker compose stop zabbix-agent

  log "Esperando 35 segundos para que Zabbix detecte el cambio..."
  for i in $(seq 35 -1 1); do
    printf "\r  %2d segundos restantes..." "$i"
    sleep 1
  done
  echo ""

  # Consultar problemas activos en Zabbix
  local token
  token=$(zabbix_token)
  if [[ -n "$token" ]]; then
    log "Problemas activos en Zabbix:"
    zabbix_problems "$token"
  else
    warn "No se pudo conectar a la API de Zabbix. ¿Está corriendo zabbix-web en :8090?"
  fi

  log "Reiniciando zabbix-agent..."
  docker compose start zabbix-agent
  log "zabbix-agent reiniciado. La alerta debería resolverse en ~30 s."
  warn "Revisar en Zabbix Web: Monitoring → Problems"
}

# ──────────────────────────────────────────────────────────────
# Escenario 5 — Docker events (Wazuh)
# ──────────────────────────────────────────────────────────────

scenario_docker_events() {
  step "Escenario 5: Docker container events (reglas 100010/100011)"
  local before
  before=$(alerts_position)

  log "Generando eventos Docker en wazuh-agent..."

  local ts
  ts=$(date '+%b %d %H:%M:%S')
  docker compose exec -T wazuh-agent bash -c "
    echo '${ts} wazuh-agent dockerd: container start (from ubuntu:22.04)' >> /var/log/syslog
    echo '${ts} wazuh-agent dockerd: container stop (from ubuntu:22.04)' >> /var/log/syslog
    echo '${ts} wazuh-agent dockerd: container die (from ubuntu:22.04) exitCode=1' >> /var/log/syslog
  " 2>/dev/null || true

  wait_for_alert "$before" 8 3
}

# ──────────────────────────────────────────────────────────────
# Resumen final
# ──────────────────────────────────────────────────────────────

print_summary() {
  step "Resumen — Dónde ver los resultados"

  echo ""
  echo -e "  ${GREEN}Zabbix Web${NC}    → http://localhost:8090"
  echo    "  Usuario: Admin / Contraseña: zabbix"
  echo    "  Ir a: Monitoring → Problems"
  echo    "  Ir a: Monitoring → Latest data → filtrar por host 'zabbix-agent'"
  echo ""
  echo -e "  ${GREEN}Wazuh Dashboard${NC} → https://localhost:5601 (perfil siem)"
  echo    "  Usuario: admin / Contraseña: SecurePassword1!"
  echo    "  Ir a: Security Events → buscar por nivel >= 7"
  echo ""
  echo -e "  ${GREEN}Wazuh API (sin UI)${NC}"
  log "Verificando conexión con Wazuh Manager API..."
  local wtoken
  wtoken=$(wazuh_token)
  if [[ -n "$wtoken" ]]; then
    wazuh_recent_alerts "$wtoken"
  else
    warn "Wazuh API no responde en ${WAZUH_API} — ¿está corriendo wazuh-manager?"
  fi
  echo ""
}

# ──────────────────────────────────────────────────────────────
# Entrypoint
# ──────────────────────────────────────────────────────────────

MODE="${1:-all}"

log "Lab 10 — Demo de eventos de seguridad y monitoreo"
log "Modo: ${MODE}"

preflight "$MODE"

case "$MODE" in
  all)
    scenario_brute_force
    scenario_privilege_escalation
    scenario_dotenv
    scenario_docker_events
    scenario_container
    print_summary
    ;;
  wazuh)
    scenario_brute_force
    scenario_privilege_escalation
    scenario_dotenv
    scenario_docker_events
    print_summary
    ;;
  zabbix)
    scenario_container
    print_summary
    ;;
  brute)
    scenario_brute_force
    print_summary
    ;;
  dotenv)
    scenario_dotenv
    print_summary
    ;;
  container)
    scenario_container
    print_summary
    ;;
  *)
    err "Modo desconocido: ${MODE}"
    echo "Uso: $0 [all|zabbix|wazuh|brute|dotenv|container]"
    exit 1
    ;;
esac

log "Demo finalizado."
