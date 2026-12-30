#!/usr/bin/env bash
# Ollama server on 127.0.0.1:11434. Uses the CPU when there is no supported GPU.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
exec "$OLLAMA_HOME_DIR/bin/ollama" serve
