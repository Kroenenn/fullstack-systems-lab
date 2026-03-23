#!/usr/bin/env bash
# demo.sh — Genera tráfico contra el Django del Lab 07 para poblar métricas.
# Uso: bash demo.sh [duración_en_segundos]

set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8002}"
DURATION="${1:-60}"
ENDPOINTS=(
    "/api/routes/"
    "/api/routes/1/"
    "/api/routes/2/"
    "/api/stops/"
    "/metrics"
)

echo "=================================================="
echo " SIMOVI — Generador de tráfico"
echo " Base URL : $BASE_URL"
echo " Duración : ${DURATION}s"
echo "=================================================="

end=$((SECONDS + DURATION))
count=0

while [ $SECONDS -lt $end ]; do
    for ep in "${ENDPOINTS[@]}"; do
        url="${BASE_URL}${ep}"
        status=$(curl -s -o /dev/null -w "%{http_code}" "$url" 2>/dev/null || echo "ERR")
        printf "[%s] %-35s → %s\n" "$(date +%H:%M:%S)" "$ep" "$status"
        count=$((count + 1))
    done
    sleep 2
done

echo "--------------------------------------------------"
echo "Peticiones enviadas: $count"
echo "Abra Grafana en http://localhost:3001 para ver las métricas."
