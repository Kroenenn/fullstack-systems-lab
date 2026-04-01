#!/usr/bin/env bash
# demo.sh — Ciclo completo: up → espera → muestra Redis → down
#
# Uso:
#   ./demo.sh              → ciclo completo (baja el stack al terminar)
#   ./demo.sh --keep       → no baja el stack al terminar
#
# Requiere: Docker, bash, python3

set -euo pipefail

KEEP=false
[[ "${1:-}" == "--keep" ]] && KEEP=true

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'; BOLD='\033[1m'

log()     { echo -e "${GREEN}[demo]${NC} $*"; }
warn()    { echo -e "${YELLOW}[demo]${NC} $*"; }
section() { echo -e "\n${CYAN}${BOLD}══ $* ══${NC}"; }

cleanup() {
  if $KEEP; then
    warn "Stack conservado (--keep). Bajar con: docker compose down -v"
    return
  fi
  log "Bajando el stack..."
  docker compose down -v 2>&1 || true
}
trap cleanup EXIT

# ── Paso 1: Build + Up ───────────────────────────────────────────────────────

section "Paso 1 — Build + Up"

log "Construyendo imágenes (primera vez puede tardar varios minutos por la compilación Rust)..."
docker compose build --quiet

log "Iniciando servicios..."
docker compose up -d

# ── Paso 2: Esperar servicios ────────────────────────────────────────────────

section "Paso 2 — Esperando disponibilidad de servicios"

wait_redis() {
  local elapsed=0
  printf "  Esperando Redis"
  until docker compose exec -T redis redis-cli ping 2>/dev/null | grep -q PONG; do
    [[ $elapsed -ge 30 ]] && { echo ""; warn "Redis no respondió en 30s"; return 1; }
    printf "."; sleep 2; elapsed=$((elapsed + 2))
  done
  echo ""; log "Redis listo (${elapsed}s)"
}

wait_ingestor() {
  local elapsed=0
  printf "  Esperando ingestor"
  until docker compose ps --format json 2>/dev/null \
      | python3 -c "
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
        d = json.loads(line)
        if 'ingestor' in d.get('Service','') and d.get('State','') == 'running':
            print('ok'); break
    except: pass
" 2>/dev/null | grep -q ok; do
    [[ $elapsed -ge 60 ]] && { echo ""; warn "ingestor no arrancó en 60s"; return 1; }
    printf "."; sleep 3; elapsed=$((elapsed + 3))
  done
  echo ""; log "ingestor corriendo (${elapsed}s)"
}

wait_redis
wait_ingestor

# ── Paso 3: Observar 15 segundos ────────────────────────────────────────────

section "Paso 3 — Observando 15 segundos de telemetría"

log "Publicando posiciones GPS (publisher → NanoMQ → ingestor → Redis)..."
log "Logs del ingestor:"
echo ""
docker compose logs --tail=5 ingestor 2>/dev/null || true
sleep 15

# ── Paso 4: Consultar Redis ──────────────────────────────────────────────────

section "Paso 4 — Estado de Redis"

log "Claves transit:vehicle:*:latest:"
docker compose exec -T redis redis-cli --scan --pattern "transit:vehicle:*:latest" \
  | while read -r key; do
      val=$(docker compose exec -T redis redis-cli GET "$key" 2>/dev/null || echo "")
      if [[ -n "$val" ]]; then
        echo "$val" | python3 -c "
import sys, json
d = json.load(sys.stdin)
print(f'  {d[\"vehicle_id\"]:10s}  route={d[\"route_id\"]}  lat={d[\"lat\"]}  lon={d[\"lon\"]}  speed={d[\"speed_kmh\"]} km/h')
" 2>/dev/null || echo "  $key → $val"
      fi
    done

echo ""
STREAM_LEN=$(docker compose exec -T redis redis-cli XLEN transit:positions 2>/dev/null | tr -d '[:space:]' || echo "0")
log "Stream transit:positions: ${STREAM_LEN} entradas"

# ── Resultado ────────────────────────────────────────────────────────────────

echo ""
echo -e "${BOLD}────────────────────────────────────────${NC}"
if [[ "${STREAM_LEN}" -gt 0 ]]; then
  echo -e "  ${GREEN}OK${NC}   Pipeline operativo: MQTT → Redis"
else
  echo -e "  ${YELLOW}WARN${NC} Stream vacío — ¿están corriendo publisher e ingestor?"
fi
echo ""
echo "  NanoMQ MQTT  → localhost:1883"
echo "  Redis        → localhost:6379"
echo ""
echo "  Logs en tiempo real:"
echo "    docker compose logs -f ingestor"
echo "    docker compose logs -f publisher"
echo -e "${BOLD}────────────────────────────────────────${NC}"
