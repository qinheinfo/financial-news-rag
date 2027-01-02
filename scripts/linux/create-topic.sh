#!/usr/bin/env bash
# Create the financial-news topic (Kafka must be running).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
topics="$KAFKA_HOME/bin/kafka-topics.sh"
"$topics" --bootstrap-server localhost:39092 --create --if-not-exists \
    --topic financial-news --partitions 3 --replication-factor 1
"$topics" --bootstrap-server localhost:39092 --describe --topic financial-news
