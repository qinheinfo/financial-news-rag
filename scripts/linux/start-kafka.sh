#!/usr/bin/env bash
# Native single-node Kafka on localhost:39092 (replaces docker compose).
# The first run formats the storage. Ctrl+C to stop.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
export KAFKA_HEAP_OPTS="${KAFKA_HEAP_OPTS:--Xmx512M -Xms512M}"
mkdir -p "$LOCAL_DIR"

# Same settings as the Windows config; only the data directory differs.
sed "s|^log.dirs=.*|log.dirs=$KAFKA_DATA|" \
    "$ROOT/scripts/windows/kafka-server.properties" | tr -d '\r' > "$KAFKA_CONFIG"

if [ ! -f "$KAFKA_DATA/meta.properties" ]; then
    echo "Formatting Kafka storage in $KAFKA_DATA ..."
    "$KAFKA_HOME/bin/kafka-storage.sh" format --standalone -t "4L6g3nShT-eMCtK--X86sw" -c "$KAFKA_CONFIG"
fi
exec "$KAFKA_HOME/bin/kafka-server-start.sh" "$KAFKA_CONFIG"
