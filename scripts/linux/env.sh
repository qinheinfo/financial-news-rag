# Shared paths for the Linux scripts (sourced, not run directly).
# Everything lives in <repo>/.local (git-ignored); no Docker or sudo needed.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LOCAL_DIR="${RAG_LOCAL_DIR:-$ROOT/.local}"
KAFKA_VERSION="4.1.2"
OLLAMA_VERSION="v0.40.26"
KAFKA_HOME="$LOCAL_DIR/kafka_2.13-$KAFKA_VERSION"
KAFKA_DATA="$LOCAL_DIR/kafka-data"
KAFKA_CONFIG="$LOCAL_DIR/kafka-server.properties"
OLLAMA_HOME_DIR="$LOCAL_DIR/ollama"
export OLLAMA_MODELS="${OLLAMA_MODELS:-$LOCAL_DIR/ollama-models}"
export LOG_DIR="$LOCAL_DIR/kafka-logs"   # Kafka's own application logs
