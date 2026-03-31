#!/bin/bash
set -e

WAZUH_MANAGER=${WAZUH_MANAGER:-wazuh-manager}
WAZUH_AGENT_NAME=${WAZUH_AGENT_NAME:-docker-agent}

echo "[agent] Registrando con manager: ${WAZUH_MANAGER}"

# Esperar a que el manager esté disponible
until curl -sk "https://${WAZUH_MANAGER}:55000/" > /dev/null 2>&1; do
  echo "[agent] Esperando al Wazuh Manager..."
  sleep 5
done

# Obtener token JWT para gestión via API
echo "[agent] Obteniendo token API del manager..."
API_TOKEN=$(curl -sf -k -u "wazuh:wazuh" \
  -X POST "https://${WAZUH_MANAGER}:55000/security/user/authenticate" \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['data']['token'])" 2>/dev/null || echo "")

# Eliminar registros anteriores (evita conflictos de nombre en re-arranques)
if [ -n "$API_TOKEN" ]; then
  OLD_IDS=$(curl -sk \
    -H "Authorization: Bearer ${API_TOKEN}" \
    "https://${WAZUH_MANAGER}:55000/agents" \
    | python3 -c "
import sys, json
d = json.load(sys.stdin)
items = d.get('data', {}).get('affected_items', [])
ids = [a['id'] for a in items if a.get('id') != '000']
print(','.join(ids))
" 2>/dev/null || echo "")

  if [ -n "$OLD_IDS" ]; then
    echo "[agent] Eliminando agentes anteriores: ${OLD_IDS}"
    curl -sk -X DELETE \
      -H "Authorization: Bearer ${API_TOKEN}" \
      "https://${WAZUH_MANAGER}:55000/agents?agents_list=${OLD_IDS}&status=all&older_than=0s&purge=true" \
      > /dev/null 2>&1 || true
    sleep 3
  else
    echo "[agent] No hay agentes previos registrados."
  fi
else
  echo "[agent] Token no obtenido — se omite limpieza de registros anteriores."
fi

# Limpiar clave antigua del agente local
rm -f /var/ossec/etc/client.keys

# Registrar el agente con el manager
echo "[agent] Registrando agente '${WAZUH_AGENT_NAME}'..."
/var/ossec/bin/agent-auth \
  -m "${WAZUH_MANAGER}" \
  -A "${WAZUH_AGENT_NAME}" \
  || { echo "[agent] ERROR: agent-auth falló"; exit 1; }

# Verificar que se escribió la clave
if [ ! -s /var/ossec/etc/client.keys ]; then
  echo "[agent] ERROR: client.keys vacío después de agent-auth"
  exit 1
fi

echo "[agent] Registro exitoso."

# Apuntar al manager en ossec.conf
sed -i "s|<address>.*</address>|<address>${WAZUH_MANAGER}</address>|" \
  /var/ossec/etc/ossec.conf

# Crear archivos de log monitoreados si no existen
touch /var/log/auth.log /var/log/syslog

# Agregar monitoreo de auth.log y syslog si no están ya configurados
if ! grep -q '/var/log/auth.log' /var/ossec/etc/ossec.conf; then
  echo "[agent] Configurando monitoreo de auth.log y syslog..."
  sed -i 's|</ossec_config>|  <localfile>\n    <log_format>syslog</log_format>\n    <location>/var/log/auth.log</location>\n  </localfile>\n\n  <localfile>\n    <log_format>syslog</log_format>\n    <location>/var/log/syslog</location>\n  </localfile>\n\n</ossec_config>|' \
    /var/ossec/etc/ossec.conf
fi

# Arrancar servicios individualmente en background
echo "[agent] Iniciando wazuh-agentd..."
/var/ossec/bin/wazuh-agentd &

sleep 5

echo "[agent] Iniciando wazuh-logcollector..."
/var/ossec/bin/wazuh-logcollector &

echo "[agent] Iniciando wazuh-syscheckd..."
/var/ossec/bin/wazuh-syscheckd &

echo "[agent] Iniciando wazuh-modulesd..."
/var/ossec/bin/wazuh-modulesd &

echo "[agent] Todos los servicios iniciados. Manteniendo contenedor activo..."
exec sleep infinity
