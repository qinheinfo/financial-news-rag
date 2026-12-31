# Real-Time Financial News RAG

A streaming pipeline that ingests financial news from Finnhub,
publishes normalized events to Apache Kafka, and provides
continuously updated data for a retrieval-augmented generation (RAG) application.

## Architecture

Finnhub API → Python Producer → Kafka → Consumer → Vector DB → RAG

The ingestion stage is implemented and tested. Downstream RAG integration
and end-to-end evaluation are in development.

## Requirements

- Python 3.12 (tested environment)
- Docker and Docker Compose
- Finnhub API key (only required for real news ingestion)

## Setup

Start Kafka:

```bash
docker compose up -d
```

Once Kafka has started, create the topic:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 \
  --create --if-not-exists \
  --topic financial-news \
  --partitions 3 \
  --replication-factor 1
```

Install Python dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Linux without Docker

Runs Kafka, Chroma and Ollama natively, with or without a GPU. Needs Java 17+,
`curl`, `zstd`, and `uv` or Python 3.12. Binaries, models and data go to `.local/`.

```bash
./scripts/linux/setup.sh          # once: venv, Kafka, Ollama

# each in its own terminal
./scripts/linux/start-kafka.sh
./scripts/linux/start-chroma.sh
./scripts/linux/start-ollama.sh

# once, while the servers are running
./scripts/linux/create-topic.sh
./scripts/linux/pull-models.sh
```

Try the RAG pipeline with synthetic articles:

```bash
source .venv/bin/activate
python -m rag.publish_samples --set fresh
python -m rag.consumer --idle-exit 10
python -m rag.rag_query "What is the latest news on Tesla?" --mode streaming_recency
```

## RAG Pipeline

Needs Kafka running with the topic created (see Setup), and
[Ollama](https://ollama.com) installed and running.

```bash
# once
pip install -r requirements.txt -r requirements-rag.txt
ollama pull qwen3:4b-instruct
ollama pull nomic-embed-text

# each in its own terminal, with .venv activated
chroma run --host 127.0.0.1 --port 8000 --path chroma-data
python -m rag.consumer
python ingestion/producer.py
```

Ask a question while news is being indexed:

```bash
python -m rag.rag_query "What is the latest news on Tesla?" --mode streaming
```

Modes: `no_rag`, `static`, `streaming`, `streaming_recency`.
Logs are written to `experiments/logs/`: `index_latency.jsonl` (one record per
article) and `queries.jsonl` (one record per question).

### Search methods

Set `SEARCH` in `rag/config.py`: `vector` (default), `keyword`, `hybrid` or `hybrid_rerank`.
The same story under several tickers is shown only once.

### Experiments

| Script in `experiments/` | What it does |
|---|---|
| `replay.py` | replays 500 real articles over 14 days and asks 50 questions in four modes |
| `search_methods.py` | compares the four search methods |
| `half_life.py` | compares recency half-lives |
| `run_experiments.py` | synthetic news: speed, duplicates, crash recovery, recency weight |
| `visualization/` | writes the figures and CSV tables |

Results are in `experiments/results/` (`figures/`, `csv/`, and a `summary.md` per run).
Speed, duplicate and recovery results come from `cng5-stream-20261231`, which measures latency
after the write to Chroma; the older `cng5-20261230` measured it just before.
The news articles are not in the repository because they belong to their publishers.

## Mock Data

Publish a test article without an API key:

```bash
python ingestion/mock_producer.py
```

This command publishes a synthetic article to the business topic.
Use it only in a local test environment where mock data is acceptable.

## Real Data Ingestion

Copy the environment template if a local configuration does not already exist:

```bash
[ -f .env ] || cp .env.example .env
```

Set your Finnhub API key in `.env`. Do not commit this file or expose the key.

Run a single ingestion cycle:

```bash
python ingestion/producer.py --once
```

Start continuous ingestion:

```bash
python ingestion/producer.py
```

The producer polls financial news for TSLA, AAPL and NVDA
with a 60-second pause between cycles. SQLite stores
successfully delivered article IDs for deduplication.

The single-cycle mode fails fast on errors; the continuous mode
applies bounded retry for selected delivery and API errors.

### Configuration

| Environment variable | Default | Description |
|---|---|---|
| `FINNHUB_API_KEY` | None | Required for real news ingestion |
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:39092` | Bootstrap address used by the business producer |
| `KAFKA_TOPIC` | `financial-news` | Destination topic used by the business producer |

The business producer uses a local `ingestion_state.db` SQLite database.
Do not reuse this database for synthetic or unrelated topic-specific tests.
The recovery test uses an isolated in-memory database.

## Kafka Data Contract

- Topic: `financial-news`
- Host bootstrap server: `localhost:39092`
- Docker bootstrap server: `kafka:19092`
- Serialization: UTF-8 JSON
- Message key: Stock ticker
- Timestamps: ISO 8601 in UTC

Example message (synthetic data):

```json
{
  "article_id": "finnhub:TSLA:123456",
  "ticker": "TSLA",
  "headline": "Example financial news",
  "content": "Example news summary",
  "source": "Example News",
  "url": "https://example.com/article",
  "published_at": "2026-12-25T10:00:00+00:00",
  "ingested_at": "2026-12-25T10:01:00+00:00"
}
```

## Reliability and Error Handling

The ingestion pipeline implements:

- Persistent SQLite-based article deduplication.
- State updates only after successful Kafka delivery acknowledgment.
- Error classification for Kafka delivery failures, HTTP errors,
  and network timeouts.
- Bounded retry across polling cycles, with a 60-second
  waiting interval and a maximum of five consecutive failures.
- Fail-fast behavior for non-retryable HTTP errors, including 401 and 403.
- Retry of subsequent polling cycles for delivery errors, selected network errors,
  HTTP 429 and server-side HTTP 5xx errors.
- Configurable Kafka bootstrap server and topic through environment variables.
- Logging of polling failures and retry scheduling.

## Ingestion Performance Benchmark

The benchmark uses synthetic JSON news events and a dedicated
Kafka topic to isolate performance experiments from business
news ingestion and downstream RAG consumption.

### Experimental Setup

- Apache Kafka 4.1.2
- Single local broker running in Docker
- Three partitions, replication factor of one
- Python confluent-kafka producer
- Asynchronous message production
- `acks=all` and idempotent producer enabled in the benchmark
- IPv4 client connections to the local broker and `linger.ms=5`
- Workloads of 100, 1,000 and 10,000 messages
- Three runs for each workload and each startup condition
- Warm-up phase of 30 messages, excluded from measurements

The cold-start experiment includes the first message-delivery initialization
overhead. The warm experiment sends and acknowledges 30 messages before starting
the measurement. Throughput is the number of successfully delivered events
divided by elapsed test time; delivery latency is measured by the Kafka client
from produce to broker acknowledgment. P95 is calculated per run.

### Results

Median throughput (events/s) and median per-run P95 delivery
latency (ms) across three runs:

| Messages | Cold Throughput | Warm Throughput | Cold P95 | Warm P95 |
|----------|----------------:|----------------:|---------:|---------:|
| 100      | 192.04          | 23,958.55       | 520.46   | 3.94     |
| 1,000    | 1,911.06        | 87,305.11       | 522.24   | 8.66     |
| 10,000   | 18,376.13       | 182,216.71      | 530.63   | 7.96     |

All 66,600 measured messages were successfully delivered across 18 experiments,
with zero reported delivery failures or pending messages, excluding warm-up
messages.

The results demonstrate the impact of initialization overhead on cold-start
measurements. They represent local producer-to-Kafka burst performance, not
sustained end-to-end ingestion throughput. The benchmark excludes Finnhub API
latency, SQLite state updates, consumer processing and RAG indexing.

### Reproduce the Benchmark

Create the isolated benchmark topic:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 \
  --create --if-not-exists \
  --topic financial-news-benchmark \
  --partitions 3 \
  --replication-factor 1
```

Run the full 18-experiment protocol from the project root:

```bash
mkdir -p benchmarks

for mode in cold warm; do
  for n in 100 1000 10000; do
    for run in 1 2 3; do
      echo "--- Mode: $mode | Messages: $n | Run: $run ---"

      if [ "$mode" = "warm" ]; then
        python ingestion/benchmark.py "$n" --warm
      else
        python ingestion/benchmark.py "$n"
      fi
    done
  done
done 2>&1 | tee benchmarks/reproduced_ingestion_results.txt
```

Original raw experimental results are available in
`benchmarks/ingestion_results.txt`. The reproduction command writes to a
separate file to preserve the original measurements.

## Fault Tolerance Testing

| Test Scenario | Method | Result |
|---------------|--------|--------|
| Failed delivery does not update SQLite | Unit test | PASS |
| Successful delivery updates SQLite | Unit test | PASS |
| Previously delivered article is skipped | Unit test | PASS |
| Temporary Kafka error recovery logic | Unit test | PASS |
| API timeout recovery logic | Unit test | PASS |
| Invalid API credentials fail fast | Unit test (simulated HTTP 401) | PASS |
| Maximum retry limit enforced | Unit test | PASS |
| Real Kafka shutdown and restart recovery | Integration test | PASS |
| Final real-data ingestion smoke test (512 events) | Smoke test | PASS |

### Unit Tests

```bash
PYTHONPATH=ingestion python -m unittest discover \
  -s tests -p "test_*.py" -v
```

Five automated unit tests cover delivery acknowledgment,
state management, error handling and bounded retry.

### Kafka Recovery Integration Test

Create an isolated recovery topic:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 \
  --create --if-not-exists \
  --topic financial-news-recovery-test \
  --partitions 3 \
  --replication-factor 1
```

Only run this test in an isolated local development environment,
as stopping Kafka interrupts all clients using that broker.

Stop Kafka and execute:

```bash
docker compose stop kafka

KAFKA_TOPIC=financial-news-recovery-test \
PYTHONPATH=ingestion \
python tests/integration_kafka_recovery.py
```

After the expected delivery failure, restart Kafka in another terminal:

```bash
docker compose up -d kafka

docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 --list
```

Press Enter in the test terminal to trigger the recovery attempt.

The test verifies real broker recovery, successful message delivery
and duplicate prevention using an isolated in-memory SQLite database.
The retry after the broker restart is triggered manually by the test;
automatic retry logic is evaluated separately by unit tests.

### Real-Data Smoke Test

```bash
python ingestion/producer.py --once
```

Following the reliability changes, a real ingestion cycle successfully
published 153 TSLA, 111 AAPL and 248 NVDA events (512 events in total).

## Current Limitations

- Single-broker Kafka development environment without broker-level redundancy.
- Kafka persistent storage is not yet configured explicitly.
- Deduplication state is stored locally in SQLite.
- Exactly-once delivery is not guaranteed: a crash between Kafka acknowledgment
  and SQLite commit can cause duplicate delivery.
- The production ingestion code waits for delivery acknowledgment and commits
  SQLite state per article; benchmark throughput is not directly representative
  of that synchronous business path.
- Automatic recovery uses bounded polling-cycle retries; it does not guarantee
  recovery of all source events during extended outages.
- End-to-end RAG integration and system-level evaluation are in development.
