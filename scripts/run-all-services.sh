#!/usr/bin/env bash

set -euo pipefail

cleanup() {
  kill 0
}

trap cleanup SIGINT SIGTERM

uvicorn app.main:app --host 0.0.0.0 --port 8000 --app-dir /opt/services/user-service &
USER_PID=$!

uvicorn app.main:app --host 0.0.0.0 --port 8001 --app-dir /opt/services/product-service &
PRODUCT_PID=$!

python -m http.server 80 --directory /opt/services/frontend-dist &
FRONTEND_PID=$!

wait -n "$USER_PID" "$PRODUCT_PID" "$FRONTEND_PID"
EXIT_CODE=$?

kill "$USER_PID" "$PRODUCT_PID" "$FRONTEND_PID" 2>/dev/null || true
wait || true

exit "$EXIT_CODE"