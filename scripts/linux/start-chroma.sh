#!/usr/bin/env bash
# Chroma vector DB server on 127.0.0.1:8000. Ctrl+C to stop.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
exec "$ROOT/.venv/bin/chroma" run --path "$LOCAL_DIR/chroma-data" --host 127.0.0.1 --port 8000
