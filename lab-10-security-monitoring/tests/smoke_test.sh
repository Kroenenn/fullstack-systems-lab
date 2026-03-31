#!/usr/bin/env bash
# tests/smoke_test.sh — Verifica que el stack de lab-10 está operativo
#
# Uso:
#   ./tests/smoke_test.sh
#
# Salida: PASS / FAIL por cada check.
# Código de salida: 0 si todos pasan, 1 si alguno falla.

set -uo pipefail

ZABBIX_URL="http://localhost:8090"
WAZUH_API="https://localhost:55000"
ZABBIX_USER="Admin"
ZABBIX_PASS="zabbix"
WAZUH_USER="wazuh"
WAZUH_PASS="wazuh"

PASS=0
FAIL=0

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

pass() { echo -e "  ${GREEN}PASS${NC}  $*"; ((PASS++)); }
fail() { echo -e "  ${RED}FAIL${NC}  $*"; ((FAIL++)); }
warn() { echo -e "  ${YELLOW}SKIP${NC}  $*"; }
section() { echo -e "\n── $* ──────────────────────────────────"; }

# ──────────────────────────────────────────────────────────────
# 1. Docker services
# ──────────────────────────────────────────────────────────────

section "Docker services"

check_service() {
  local name=$1
  local state
  state=$(docker compose ps --format json 2>/dev/null \
    | python3 -c "
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
        d = json.loads(line)
        if '${name}' in d.get('Name','') or '${name}' in d.get('Service',''):
            print(d.get('State','unknown'))
            break
    except: pass
" 2>/dev/null || echo "not found")

  if [[ "$state" == "running" ]]; then
    pass "$name → running"
  elif [[ "$state" == "not found" ]]; then
    fail "$name → no encontrado (¿está en docker-compose.yml?)"
  else
    fail "$name → estado: $state"
  fi
}

check_service "postgres"
check_service "zabbix-server"
check_service "zabbix-agent"
check_service "zabbix-web"
check_service "wazuh-manager"
check_service "wazuh-agent"

# ──────────────────────────────────────────────────────────────
# 2. Zabbix Web — HTTP
# ──────────────────────────────────────────────────────────────

section "Zabbix Web (HTTP)"

HTTP_CODE=$(curl -sL -o /dev/null -w "%{http_code}" --max-time 10 "${ZABBIX_URL}/" 2>/dev/null)
if [[ "$HTTP_CODE" == "200" || "$HTTP_CODE" == "302" ]]; then
  pass "Zabbix Web responde en ${ZABBIX_URL} (HTTP ${HTTP_CODE})"
else
  fail "Zabbix Web no responde en ${ZABBIX_URL} (HTTP ${HTTP_CODE})"
fi

# ──────────────────────────────────────────────────────────────
# 3. Zabbix API — autenticación
# ──────────────────────────────────────────────────────────────

section "Zabbix API"

ZABBIX_TOKEN=$(curl -sf --max-time 10 -X POST "${ZABBIX_URL}/api_jsonrpc.php" \
  -H 'Content-Type: application/json' \
  -d "{\"jsonrpc\":\"2.0\",\"method\":\"user.login\",\"params\":{\"username\":\"${ZABBIX_USER}\",\"password\":\"${ZABBIX_PASS}\"},\"id\":1}" \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('result',''))" 2>/dev/null || echo "")

if [[ -n "$ZABBIX_TOKEN" ]]; then
  pass "Zabbix API login exitoso (token obtenido)"
else
  fail "Zabbix API login fallido — ¿está zabbix-web arriba?"
  ZABBIX_TOKEN=""
fi

# ──────────────────────────────────────────────────────────────
# 4. Zabbix — hosts conectados
# ──────────────────────────────────────────────────────────────

if [[ -n "$ZABBIX_TOKEN" ]]; then
  HOSTS=$(curl -sf --max-time 10 -X POST "${ZABBIX_URL}/api_jsonrpc.php" \
    -H 'Content-Type: application/json' \
    -H "Authorization: Bearer ${ZABBIX_TOKEN}" \
    -d '{"jsonrpc":"2.0","method":"host.get","params":{"output":["host","status"],"filter":{"status":"0"}},"id":3}' \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d.get('result',[])))" 2>/dev/null || echo "0")

  if [[ "$HOSTS" -gt 0 ]]; then
    pass "Zabbix tiene ${HOSTS} host(s) activo(s) configurado(s)"
  else
    warn "Zabbix no tiene hosts configurados aún — importar template y agregar host"
  fi

  # Verificar que no hay problemas críticos activos
  CRITICAL=$(curl -sf --max-time 10 -X POST "${ZABBIX_URL}/api_jsonrpc.php" \
    -H 'Content-Type: application/json' \
    -H "Authorization: Bearer ${ZABBIX_TOKEN}" \
    -d '{"jsonrpc":"2.0","method":"problem.get","params":{"output":"count","severities":["4","5"]},"id":4}' \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d.get('result',[])))" 2>/dev/null || echo "0")

  if [[ "$CRITICAL" -eq 0 ]]; then
    pass "Zabbix sin problemas críticos activos"
  else
    warn "Zabbix tiene ${CRITICAL} problema(s) de alta severidad activo(s)"
  fi
fi

# ──────────────────────────────────────────────────────────────
# 5. Wazuh Manager — API REST
# ──────────────────────────────────────────────────────────────

section "Wazuh Manager API"

WAZUH_TOKEN=$(curl -sf -k --max-time 15 \
  -u "${WAZUH_USER}:${WAZUH_PASS}" \
  -X POST "${WAZUH_API}/security/user/authenticate" \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['data']['token'])" 2>/dev/null || echo "")

if [[ -n "$WAZUH_TOKEN" ]]; then
  pass "Wazuh Manager API responde en ${WAZUH_API} (token JWT obtenido)"
else
  fail "Wazuh Manager API no responde en ${WAZUH_API} — ¿está corriendo wazuh-manager?"
  WAZUH_TOKEN=""
fi

# ──────────────────────────────────────────────────────────────
# 6. Wazuh — agente conectado
# ──────────────────────────────────────────────────────────────

if [[ -n "$WAZUH_TOKEN" ]]; then
  AGENTS=$(curl -sf -k --max-time 10 \
    -H "Authorization: Bearer ${WAZUH_TOKEN}" \
    "${WAZUH_API}/agents?status=active" \
    | python3 -c "
import sys, json
d = json.load(sys.stdin)
agents = d.get('data', {}).get('affected_items', [])
print(len(agents))
for a in agents:
    print(f'  → {a[\"name\"]} ({a[\"ip\"]}) status={a[\"status\"]}')
" 2>/dev/null || echo "0")

  COUNT=$(echo "$AGENTS" | head -1)
  DETAIL=$(echo "$AGENTS" | tail -n +2)

  if [[ "$COUNT" -gt 0 ]]; then
    pass "Wazuh tiene ${COUNT} agente(s) activo(s):"
    echo "$DETAIL" | while read -r line; do [[ -n "$line" ]] && echo "         $line"; done
  else
    warn "Wazuh no tiene agentes activos aún — el wazuh-agent puede tardar 1-2 min en registrarse"
  fi

  # Verificar versión del manager
  VERSION=$(curl -sf -k --max-time 10 \
    -H "Authorization: Bearer ${WAZUH_TOKEN}" \
    "${WAZUH_API}/" \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('data',{}).get('api_version','?'))" 2>/dev/null || echo "?")
  pass "Wazuh Manager versión: ${VERSION}"
fi

# ──────────────────────────────────────────────────────────────
# 7. Wazuh Indexer + Dashboard (perfil siem — opcional)
# ──────────────────────────────────────────────────────────────

section "Wazuh Indexer + Dashboard (perfil: siem)"

INDEXER_UP=$(curl -sf -k --max-time 10 \
  "https://localhost:9200/" 2>/dev/null | python3 -c "import sys,json; print('ok')" 2>/dev/null || echo "")

if [[ -n "$INDEXER_UP" ]]; then
  pass "Wazuh Indexer responde en :9200"
else
  warn "Wazuh Indexer no responde — levantar con --profile siem para el SIEM completo"
fi

DASHBOARD_CODE=$(curl -sf -k -o /dev/null -w "%{http_code}" --max-time 10 \
  "https://localhost:5601/" 2>/dev/null || echo "000")

if [[ "$DASHBOARD_CODE" == "200" || "$DASHBOARD_CODE" == "302" || "$DASHBOARD_CODE" == "301" ]]; then
  pass "Wazuh Dashboard responde en https://localhost:5601 (HTTP ${DASHBOARD_CODE})"
else
  warn "Wazuh Dashboard no responde — levantar con --profile siem para el SIEM completo"
fi

# ──────────────────────────────────────────────────────────────
# Resultado final
# ──────────────────────────────────────────────────────────────

TOTAL=$((PASS + FAIL))
echo ""
echo "────────────────────────────────────────"
echo -e "  Resultado: ${GREEN}${PASS} passed${NC} · ${RED}${FAIL} failed${NC} · ${TOTAL} checks"
echo "────────────────────────────────────────"

if [[ $FAIL -eq 0 ]]; then
  echo -e "  ${GREEN}Stack operativo.${NC}"
  echo ""
  echo "  Zabbix Web  → http://localhost:8090  (Admin / zabbix)"
  echo "  Wazuh API   → https://localhost:55000"
  echo ""
  echo "  Para generar eventos: ./demo.sh"
  exit 0
else
  echo -e "  ${RED}Algunos servicios no están listos.${NC}"
  echo "  Revisar logs con: docker compose logs <servicio>"
  exit 1
fi
