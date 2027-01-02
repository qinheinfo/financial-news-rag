# Real-Time Financial News RAG Pipeline

An end-to-end streaming data pipeline and Retrieval-Augmented
Generation (RAG) system for continuously updated financial news.

The system ingests financial news from Finnhub, publishes normalized
events to Apache Kafka, and incrementally indexes articles in ChromaDB
for retrieval and LLM-based question answering.

Developed as a two-person Data Stream Processing course project
at Institut Polytechnique de Paris.

## Key Results

| Metric | Result |
|---|---:|
| Synthetic events successfully delivered | 66,600 |
| Producer benchmark runs | 18 |
| Median warm-start producer burst throughput (10K events) | 182,217 events/s |
| Median warm-start P95 delivery latency (10K events) | 7.96 ms |
| Automated ingestion unit tests | 5 passed |
| Streaming RAG answer accuracy | 90% (45/50) |
| Static RAG answer accuracy | 30% (15/50) |
| Final real-data integration collection size | 1,427 records |

Producer benchmark results represent local asynchronous
producer-to-Kafka burst performance, not sustained end-to-end
pipeline throughput.

## Architecture

```mermaid
flowchart TD
    A[Finnhub API] --> B[Python Producer]
    B --> C[Normalization and Deduplication]
    C <--> D[(SQLite State)]
    C --> E[Apache Kafka]
    E --> F[Kafka Consumer]
    F --> G[Embedding Model]
    G --> H[(ChromaDB)]
    I[User Question] --> J[Retriever]
    H --> J
    J --> K[Ollama / Qwen3]
    K --> L[Answer with Sources]
```

The architecture separates continuous news ingestion from
indexing and query processing.

- The producer collects, normalizes and publishes financial news.
- Kafka buffers incoming events and decouples producers from consumers.
- SQLite persists successfully delivered article IDs.
- The consumer generates embeddings and incrementally updates ChromaDB.
- The retriever selects relevant articles for the language model.
- The RAG application generates answers grounded in retrieved documents.

## Technology Stack

| Component | Technology |
|---|---|
| Data source | Finnhub API |
| Ingestion | Python, requests |
| Event streaming | Apache Kafka 4.1.2 |
| Kafka client | confluent-kafka |
| Deduplication state | SQLite |
| Vector database | ChromaDB |
| Embedding model | nomic-embed-text |
| Language model | Qwen3 4B Instruct |
| Model serving | Ollama |
| Infrastructure | Docker Compose |
| Testing | Python unittest |

## Repository Structure

```text
financial-news-rag/
├── ingestion/
│   ├── news_api.py
│   ├── normalizer.py
│   ├── producer.py
│   ├── state.py
│   ├── mock_producer.py
│   └── benchmark.py
├── rag/
│   ├── config.py
│   ├── consumer.py
│   ├── ollama_client.py
│   ├── vector_store.py
│   ├── retriever.py
│   ├── keyword_search.py
│   ├── reranker.py
│   ├── publish_samples.py
│   └── rag_query.py
├── benchmarks/
│   └── ingestion_results.txt
├── experiments/
│   ├── results/
│   ├── visualization/
│   ├── replay.py
│   ├── run_experiments.py
│   └── search_methods.py
├── tests/
├── scripts/
│   ├── linux/
│   └── windows/
├── docker-compose.yml
├── requirements.txt
├── requirements-rag.txt
├── .env.example
└── README.md
```

## Quick Start

### Requirements

- Python 3.12
- Docker and Docker Compose
- Ollama
- Finnhub API key (optional for synthetic-data testing)

### 1. Clone the Repository

```bash
git clone https://github.com/qinheinfo/financial-news-rag.git
cd financial-news-rag
```

### 2. Start Kafka

```bash
docker compose up -d
docker compose ps
```

Create the news topic once Kafka is ready:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 \
  --create --if-not-exists \
  --topic financial-news \
  --partitions 3 \
  --replication-factor 1
```

### 3. Install Python Dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt -r requirements-rag.txt
```

### 4. Prepare Ollama Models

Ensure Ollama is installed and running.

```bash
ollama pull nomic-embed-text
ollama pull qwen3:4b-instruct
```

### 5. Start ChromaDB

In a separate terminal:

```bash
source .venv/bin/activate

chroma run \
  --host 127.0.0.1 \
  --port 8000 \
  --path chroma-data
```

### 6. Run the System with Synthetic News

No Finnhub API key is required for this demonstration.

Use a fresh local development environment to avoid mixing
synthetic articles with previously ingested real news.

```bash
python -m rag.publish_samples --set fresh
python -m rag.consumer --idle-exit 10
```

Ask a question:

```bash
python -m rag.rag_query \
  "What is the latest news on Tesla?" \
  --mode streaming_recency
```

The available query modes are:

- `no_rag`
- `static`
- `streaming`
- `streaming_recency`

## Real-Time News Ingestion

### API Configuration

Create the local configuration file if it does not already exist:

```bash
[ -f .env ] || cp .env.example .env
```

Set your Finnhub API key in `.env`.

Never commit the `.env` file or expose the API key.

### Start the Consumer

In a separate terminal:

```bash
source .venv/bin/activate
python -m rag.consumer
```

### Run the Producer

Execute a single ingestion cycle:

```bash
python ingestion/producer.py --once
```

Or start continuous ingestion:

```bash
python ingestion/producer.py
```

The producer polls financial news for:

- Tesla (TSLA)
- Apple (AAPL)
- Nvidia (NVDA)

There is a 60-second pause between polling cycles.

To query the continuously updated index:

```bash
python -m rag.rag_query \
  "What is the latest news on Nvidia?" \
  --mode streaming
```

## Linux Native Setup

The project also supports running the infrastructure natively
on Linux without Docker.

Requirements include Java 17+, curl, zstd, and uv or Python 3.12.

```bash
./scripts/linux/setup.sh
```

Start each service in its own terminal:

```bash
./scripts/linux/start-kafka.sh
./scripts/linux/start-chroma.sh
./scripts/linux/start-ollama.sh
```

Initialize the topic and download models:

```bash
./scripts/linux/create-topic.sh
./scripts/linux/pull-models.sh
```

Linux binaries, models and runtime data are stored under `.local/`.

## Kafka Data Contract

| Property | Value |
|---|---|
| Topic | `financial-news` |
| Host bootstrap server | `localhost:39092` |
| Docker bootstrap server | `kafka:19092` |
| Partitions | 3 |
| Replication factor | 1 |
| Serialization | UTF-8 JSON |
| Message key | Stock ticker |
| Timestamp format | ISO 8601 UTC |

Example synthetic event:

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

## Configuration

Selected environment variables:

| Variable | Default |
|---|---|
| `FINNHUB_API_KEY` | Required for real news |
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:39092` |
| `KAFKA_TOPIC` | `financial-news` |
| `KAFKA_GROUP_ID` | `rag-indexer` |
| `CHROMA_HOST` | `127.0.0.1` |
| `CHROMA_PORT` | `8000` |
| `CHROMA_COLLECTION` | `financial_news` |
| `OLLAMA_URL` | `http://127.0.0.1:11434` |
| `LLM_MODEL` | `qwen3:4b-instruct` |
| `EMBED_MODEL` | `nomic-embed-text` |
| `TOP_K` | `5` |
| `SEARCH` | `vector` |

Additional retrieval and experiment settings are defined in
[`rag/config.py`](rag/config.py).

## Ingestion Reliability

The ingestion pipeline implements:

- Persistent SQLite-based article deduplication.
- State updates only after successful Kafka delivery acknowledgment.
- Error classification for HTTP, network and Kafka delivery failures.
- Bounded retry across polling cycles.
- A maximum of five consecutive retryable failures.
- Fail-fast behavior for non-retryable HTTP errors, including 401 and 403.
- Retry handling for selected network errors, HTTP 429 and HTTP 5xx.

### Delivery and State Management

```mermaid
flowchart TD
    A[Fetch Article] --> B[Normalize Event]
    B --> C{Already Sent?}
    C -->|Yes| D[Skip Article]
    C -->|No| E[Publish to Kafka]
    E --> F{Delivery Successful?}
    F -->|Yes| G[Commit Article ID to SQLite]
    F -->|No| H[Error Handling and Retry]
```

The SQLite database is stored locally as `ingestion_state.db`.

The producer records an article ID only after successful Kafka
delivery. Previously delivered articles are skipped in subsequent
polling cycles and after producer restarts.

A crash between Kafka acknowledgment and SQLite commit can still
cause duplicate delivery. Therefore, the system does not guarantee
strict exactly-once semantics.

## Producer Performance Benchmark

### Experimental Setup

- Apple M4 Max, 36 GB unified memory.
- Python 3.12.
- Apache Kafka 4.1.2 running in Docker.
- Single broker, three partitions, replication factor of one.
- Dedicated topic: `financial-news-benchmark`.
- Asynchronous message publication.
- `acks=all` and idempotent producer enabled.
- `linger.ms=5`.
- Workloads of 100, 1,000 and 10,000 synthetic events.
- Three repetitions per workload and startup condition.
- Warm-up phase of 30 messages, excluded from measurements.

### Results

Median throughput and median per-run P95 delivery latency
across three repetitions:

| Workload | Cold Throughput (events/s) | Warm Throughput (events/s) | Cold P95 (ms) | Warm P95 (ms) |
|---:|---:|---:|---:|---:|
| 100 | 192.04 | 23,958.55 | 520.46 | 3.94 |
| 1,000 | 1,911.06 | 87,305.11 | 522.24 | 8.66 |
| 10,000 | 18,376.13 | 182,216.71 | 530.63 | 7.96 |

All 66,600 measured events were delivered successfully across
18 experiments, excluding warm-up messages.

The results illustrate the significant impact of producer
initialization overhead on cold-start performance.

The benchmark excludes API request latency, SQLite state updates,
consumer processing and embedding generation. It should not be
interpreted as sustained production ingestion capacity.

Original measurements:
[`benchmarks/ingestion_results.txt`](benchmarks/ingestion_results.txt).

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

Run the full experimental protocol:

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

Reproduced measurements are written to a separate file to
preserve the original benchmark results.

## RAG Evaluation

### Evaluation Dataset

The evaluation uses:

- 500 selected financial news articles.
- Three companies: Tesla, Apple and Nvidia.
- News published over 14 days.
- 50 questions covering changing, stable, distracting
  and unanswerable facts.

### Answer Quality

| Configuration | Correct Answers | Accuracy |
|---|---:|---:|
| No RAG | 4/50 | 8% |
| Static RAG | 15/50 | 30% |
| Streaming RAG | 45/50 | 90% |
| Streaming RAG + Recency | 44/50 | 88% |

![Answer quality](experiments/results/figures/1_answers_final_day.png)

Continuous indexing substantially improved answer accuracy
compared with a static index.

### Retrieval Over Time

![Retrieval over time](experiments/results/figures/3_retrieval_by_day.png)

The streaming index maintained access to newer information
after the static index stopped receiving updates.

### Retrieval Methods

The system evaluates four retrieval methods:

- Vector similarity search.
- BM25 keyword search.
- Hybrid search.
- Hybrid search with reranking.

Select a retrieval method through the `SEARCH` environment variable:

```bash
SEARCH=hybrid python -m rag.rag_query \
  "What is the latest news on Tesla?" \
  --mode streaming
```

![Retrieval methods](experiments/results/figures/7_search_methods.png)

Reranking improved top-1 retrieval accuracy from 75% to 83%,
but did not produce a corresponding improvement in final
answer accuracy.

The default recency weight is 0.1, the value selected in the
report. It can be changed with the `RECENCY_WEIGHT` environment
variable. The archived synthetic query-mode results
(`8_query_modes_synthetic.csv`) were measured earlier with 0.3.

## Downstream Indexing Performance

| Arrival Rate | Indexing Throughput (articles/s) | Median Latency (s) | P95 Latency (s) |
|---|---:|---:|---:|
| 5/s | 4.7 | 0.8 | 1.3 |
| 20/s | 19.1 | 1.4 | 2.2 |
| 80/s | 43.4 | 7.5 | 10.1 |
| 1,000-event burst | 55.2 | 8.8 | 16.4 |

Approximately 90% of downstream processing time was
spent generating embeddings.

![Consumer backlog](experiments/results/figures/5_backlog.png)

When the incoming event rate exceeds indexing capacity,
Kafka buffers the accumulated backlog.

These measurements evaluate the consumer-to-vector-store
path and are separate from the producer benchmark. The stages
were benchmarked on different hardware environments.

## Fault Tolerance Testing

### Producer Reliability

| Test Scenario | Result |
|---|---|
| Failed delivery does not update SQLite | PASS |
| Successful delivery updates SQLite | PASS |
| Previously delivered article is skipped | PASS |
| Temporary Kafka error recovery logic | PASS |
| API timeout recovery logic | PASS |
| Invalid API credentials fail fast | PASS |
| Maximum retry limit enforced | PASS |
| Real Kafka shutdown and restart recovery | PASS |

Run the five automated unit tests:

```bash
PYTHONPATH=ingestion python -m unittest discover \
  -s tests -p "test_*.py" -v
```

### Kafka Recovery Integration Test

Run this experiment only in an isolated local development
environment. Stopping Kafka interrupts all connected clients.

Create a dedicated recovery topic:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 \
  --create --if-not-exists \
  --topic financial-news-recovery-test \
  --partitions 3 \
  --replication-factor 1
```

Stop Kafka:

```bash
docker compose stop kafka
```

Run the integration test:

```bash
KAFKA_TOPIC=financial-news-recovery-test \
PYTHONPATH=ingestion \
python tests/integration_kafka_recovery.py
```

After the expected delivery failure, restart Kafka in
another terminal:

```bash
docker compose up -d kafka

docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 --list
```

Press Enter in the test terminal to trigger the recovery attempt.

The test uses an isolated in-memory SQLite database and verifies
that failed deliveries do not incorrectly update ingestion state,
that delivery succeeds after broker recovery, and that previously
delivered articles are skipped.

Recovery in this integration test is manually triggered.
Automatic bounded retry logic is evaluated separately by unit tests.

### Consumer Crash Recovery

The downstream recovery experiment verified that the consumer
could process buffered articles after a crash and restart.

Repeated article delivery did not create duplicate vector
database entries in the tested scenarios.

![Consumer crash recovery](experiments/results/figures/6_crash_recovery.png)

## End-to-End Integration

The complete pipeline was validated using real financial news
on macOS.

| Integration Metric | Result |
|---|---:|
| News events fetched | 470 |
| Previously delivered events skipped | 164 |
| Newly delivered events | 306 |
| Newly indexed events | 306 |
| Final vector collection size | 1,427 |

An integration issue involving duplicate article IDs within
consumer batches was identified and resolved by deduplicating
articles before embedding and vector database operations.

A targeted RAG query retrieved and cited the expected article
with a total response time of approximately 2.94 seconds.

The final collection size includes records from earlier
development and integration runs.

## Experiment Reproduction

The RAG experiment scripts are available under `experiments/`.

| Script | Purpose |
|---|---|
| `fetch_news.py` | Collect source news |
| `build_corpus.py` | Prepare the evaluation corpus |
| `replay.py` | Replay historical news and evaluate RAG modes |
| `search_methods.py` | Compare retrieval methods |
| `half_life.py` | Compare recency half-lives |
| `run_experiments.py` | Synthetic throughput, duplicates, recovery and recency tests |
| `visualization/` | Generate experimental figures and CSV tables |

Experimental evidence is available in:

- [`experiments/results/`](experiments/results/)
- [`experiments/results/csv/`](experiments/results/csv/)
- [`experiments/results/figures/`](experiments/results/figures/)

The final downstream speed, duplicate and recovery results
are based on `cng5-stream-20261231`, which records indexing
latency after the write to ChromaDB.

Raw third-party news articles are not redistributed in the
repository. The IDs of the 500 selected articles are listed in
[`experiments/corpus_ids.txt`](experiments/corpus_ids.txt), so the
same corpus can be downloaded again as long as Finnhub still
provides these articles.

Synthetic producer and recovery tests do not require access
to historical news articles.

### Reproducing the RAG Experiments

Kafka, ChromaDB and Ollama must be running, and both models must be
downloaded (see Quick Start). Run all commands from the project root
with the virtual environment active. Each experiment creates its own
Kafka topic and ChromaDB collection, and the output directory must
not exist yet.

**1. Download the corpus** (needs `FINNHUB_API_KEY` in `.env`)

```bash
python experiments/fetch_news.py --start 2026-12-17 --end 2026-12-30
python experiments/build_corpus.py --ids experiments/corpus_ids.txt
```

The second command prints a warning if any of the 500 articles is
no longer available.

**2. Answer quality and retrieval over time**

```bash
python experiments/replay.py --out experiments/results/my-replay
```

The retrieval results are in `summary.json` and `ranks.jsonl`, and
the generated answers are in `answers.jsonl`.

**3. Retrieval methods**

```bash
python experiments/search_methods.py retrieve experiments/results/my-search
python experiments/search_methods.py answer experiments/results/my-search
```

The reranking model is downloaded on first use.

The additional test with two articles instead of five reuses the
archived rankings, so it needs only step 1 and Ollama:

```bash
python experiments/fewer_articles.py prompts experiments/results/my-two-articles
python experiments/search_methods.py answer experiments/results/my-two-articles
```

**4. Indexing speed, duplicates, crash recovery and recency weight**

These tests use synthetic articles, so step 1 is not needed.

```bash
python experiments/run_experiments.py --out experiments/results/my-run
```

**5. Figures and tables of the report**

```bash
python experiments/visualization/plot_results.py
python experiments/visualization/export_csv.py
```

These two scripts read the archived results in `experiments/results/`
and need no running service. To plot a new run, change the result
directories at the top of `plot_results.py`.

#### Labelling the Answers

Steps 2 and 3 generate answers but do not score them. The answers
were labelled by a separate LLM, Claude Opus 5.6, following the fixed rules in
[`experiments/JUDGING.md`](experiments/JUDGING.md) and without
knowing which configuration had produced each answer. Some of the
labels were also checked by hand. There is no command for this step.
The labels used in the report are archived in the `judged.jsonl`
files under `experiments/results/`. Retrieval results do not depend
on these labels.

#### Random Seeds

All seeds are fixed in the code:

| Use | Script | Seed |
|---|---|---:|
| Selecting the 500 articles | `build_corpus.py` | 0 |
| Shuffling the answers before labelling | `replay.py` | 1 |
| Shuffling the answers before labelling | `search_methods.py` | 2 |
| Synthetic questions and articles | `run_experiments.py` | 42 |
| Synthetic load at 5, 20 and 80 articles/s | `run_experiments.py` | 5, 20, 80 |
| Synthetic burst load | `run_experiments.py` | 0 |
| Duplicate and recovery tests | `run_experiments.py` | 7, 11 |
| Resampling of the questions | `half_life.py` | 0 |

The language model runs at temperature 0, but its answers can still
differ slightly between runs. When we generated 200 answers a second
time from the same prompts, 125 were identical word for word.
Differences of one or two correct answers are therefore not
meaningful. Measured times also depend on the hardware.

## Current Limitations

- Kafka runs as a single-broker local development cluster.
- Kafka persistent storage is not explicitly configured.
- Producer deduplication state is stored in a local SQLite database.
- Strict exactly-once delivery is not guaranteed.
- Producer benchmark throughput does not represent sustained
  end-to-end ingestion capacity.
- Consumer throughput is constrained primarily by embedding generation.
- Extended source or broker outages may cause missed source events.
- The RAG evaluation uses a limited corpus, time range and question set.

## Future Work

- Multi-broker Kafka deployment and durable storage.
- Improved distributed deduplication and recovery guarantees.
- GPU-accelerated embedding generation and parallel consumers.
- Time-aware retrieval and reranking for changing financial facts.
- Evaluation on larger and more diverse news datasets.

## Contributors

### Qin He — Data Engineering

- Finnhub API ingestion and event normalization.
- Kafka infrastructure and producer development.
- SQLite-based deduplication and delivery state management.
- Ingestion performance benchmarking.
- Fault tolerance and automated reliability testing.
- End-to-end integration and consumer duplicate-ID bug fix.

### Rubing Li — Streaming RAG

- Kafka consumer and incremental vector indexing.
- Embedding generation and LLM integration.
- Retrieval and recency-aware ranking.
- RAG evaluation and indexing performance experiments.
- Hybrid retrieval, reranking and experimental visualization.