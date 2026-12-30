# Real-Time Financial News RAG

A streaming pipeline that ingests financial news from Finnhub,
publishes normalized events to Apache Kafka, and provides
continuously updated data for a RAG application.

## Architecture

Finnhub API → Python Producer → Kafka → Consumer → Vector DB → RAG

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

## Mock Data

Publish a test article without an API key:

```bash
python ingestion/mock_producer.py
```

## Real Data Ingestion

Copy the environment template:

```bash
cp .env.example .env
```

Set your Finnhub API key in `.env`.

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

## Kafka Data Contract

- Topic: `financial-news`
- Host bootstrap server: `localhost:39092`
- Docker bootstrap server: `kafka:19092`
- Serialization: UTF-8 JSON
- Message key: Stock ticker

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

## Current Limitations

- Single-broker Kafka development environment.
- Kafka persistent storage is not yet configured explicitly.
- Deduplication state is stored locally in SQLite.
- Exactly-once delivery is not guaranteed.
- RAG integration and performance evaluation are in development.