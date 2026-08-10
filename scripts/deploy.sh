#!/usr/bin/env bash
# Server-side deploy: build images, restart containers, health check, rollback on failure.
# Usage: bash scripts/deploy.sh
set -euo pipefail

DEPLOY_DIR="/var/www/face-ndt"
COMPOSE_FILE="docker-compose.prod.yml"
HEALTH_URL="http://localhost:6080"   # docker-compose.prod.yml dagi nginx HTTP porti
HEALTH_RETRIES=5
HEALTH_INTERVAL=10

cd "$DEPLOY_DIR"

# Save current commit SHA for rollback
PREVIOUS_SHA=$(git rev-parse HEAD)
echo "[DEPLOY] Building from commit ${PREVIOUS_SHA}..."

# Build all images and restart containers
docker compose -f "$COMPOSE_FILE" build
docker compose -f "$COMPOSE_FILE" up -d --remove-orphans

# Health check loop (2xx or 3xx = success; nginx redirects HTTP→HTTPS with 301)
HEALTHY=false
for i in $(seq 1 "$HEALTH_RETRIES"); do
    HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "$HEALTH_URL" 2>/dev/null || echo "000")
    if [[ "$HTTP_CODE" =~ ^[23] ]]; then
        echo "[OK] Health check passed (HTTP ${HTTP_CODE}) on attempt ${i}"
        HEALTHY=true
        break
    fi
    echo "[WARN] Attempt ${i}/${HEALTH_RETRIES}: HTTP ${HTTP_CODE} — waiting ${HEALTH_INTERVAL}s..."
    sleep "$HEALTH_INTERVAL"
done

# Rollback on failure: restore previous commit and rebuild
if [[ "$HEALTHY" != "true" ]]; then
    echo "[FAIL] Health check failed. Rolling back to ${PREVIOUS_SHA}..."
    git checkout "$PREVIOUS_SHA"
    docker compose -f "$COMPOSE_FILE" build
    docker compose -f "$COMPOSE_FILE" up -d --remove-orphans
    echo "[FAIL] Rolled back to ${PREVIOUS_SHA}. Deployment FAILED."
    exit 1
fi

docker image prune -f --filter "until=24h" 2>/dev/null || true
echo "[OK] Deploy complete."
