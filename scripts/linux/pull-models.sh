#!/usr/bin/env bash
# Download the LLM and embedding model set in rag/config.py or .env (Ollama must be running).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$ROOT"
for model in $(.venv/bin/python -c "from rag import config; print(config.LLM_MODEL, config.EMBED_MODEL)"); do
    "$OLLAMA_HOME_DIR/bin/ollama" pull "$model"
done
