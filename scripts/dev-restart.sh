#!/usr/bin/env bash
# Rebuild and restart the Elenchus dev stack (backend, frontend, SearXNG).
# Usage: ./scripts/dev-restart.sh   (from repo root) or  scripts/dev-restart.sh

set -e
cd "$(dirname "$0")/.."
echo "Rebuilding and restarting dev stack..."
docker compose -f docker-compose.dev.yml up -d --build
echo "Done. App: http://localhost:5173  Backend: http://localhost:8586  SearXNG: http://localhost:8585"
