"""Kafka -> embedding -> Chroma indexer.

At-least-once: offsets are committed only after the batch is written to Chroma.
Duplicates are harmless because upserts are keyed on article_id.

Every indexed article is logged to experiments/logs/index_latency.jsonl with:
  external_delay_s  = ingested_at - published_at  (Finnhub / backfill, not our system)
  pipeline_latency_s = indexed_at - ingested_at   (our system: Kafka + embed + write)

Run:  python -m rag.consumer            (runs until Ctrl+C)
      python -m rag.consumer --idle-exit 10   (stop after 10 s with no messages)
"""

import argparse
import json
import time
from datetime import datetime, timezone

from confluent_kafka import Consumer, KafkaError

from rag import config, ollama_client
from rag.vector_store import document_text, get_collection, to_ts, upsert_articles

BATCH_SIZE = 32


def make_consumer():
    consumer = Consumer(
        {
            "bootstrap.servers": config.KAFKA_BOOTSTRAP_SERVERS,
            "group.id": config.KAFKA_GROUP_ID,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
            "broker.address.family": "v4",
        }
    )
    consumer.subscribe([config.KAFKA_TOPIC])
    return consumer


def parse(msg):
    try:
        article = json.loads(msg.value().decode("utf-8"))
        for field in ("article_id", "headline", "published_at", "ingested_at"):
            if field not in article:
                raise ValueError(f"missing field {field}")
        return article
    except (ValueError, UnicodeDecodeError) as exc:
        print(f"Skipping bad message at {msg.partition()}:{msg.offset()}: {exc}")
        return None


def index_batch(collection, messages, log_file):
    pairs = [(m, a) for m in messages if (a := parse(m)) is not None]
    if not pairs:
        return 0

    # Deduplicate articles within the current batch
    unique_articles = {}

    for _, article in pairs:
        unique_articles.setdefault(
            article["article_id"],
            article
        )

    articles = list(unique_articles.values())

    t0 = time.perf_counter()
    embeddings = ollama_client.embed([document_text(a) for a in articles])
    embed_ms = (time.perf_counter() - t0) * 1000

    indexed_at = datetime.now(timezone.utc).isoformat()
    stored = upsert_articles(collection, articles, embeddings, indexed_at)
    # Taken after the write, because only now can the articles be found
    searchable_at = datetime.now(timezone.utc).isoformat()
    searchable_ts = to_ts(searchable_at)

    seen_in_batch = set()

    for msg, a in pairs:
        article_id = a["article_id"]

        is_duplicate = (
            article_id in seen_in_batch
            or stored[article_id] != indexed_at
        )

        seen_in_batch.add(article_id)

        record = {
            # True when this delivery was a duplicate (already in the index or in this batch)
            "redelivered": is_duplicate,
            "article_id": a["article_id"],
            "ticker": a.get("ticker"),
            "partition": msg.partition(),
            "offset": msg.offset(),
            "published_at": a["published_at"],
            "ingested_at": a["ingested_at"],
            "indexed_at": searchable_at,
            "external_delay_s": round(to_ts(a["ingested_at"]) - to_ts(a["published_at"]), 3),
            "pipeline_latency_s": round(searchable_ts - to_ts(a["ingested_at"]), 3),
            "batch_size": len(articles),
            "batch_embed_ms": round(embed_ms, 1),
            "batch_write_ms": round((searchable_ts - to_ts(indexed_at)) * 1000, 1),
        }
        log_file.write(json.dumps(record) + "\n")
    log_file.flush()
    return len(articles)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--idle-exit", type=float, default=0,
                        help="exit after this many seconds without new messages (0 = never)")
    args = parser.parse_args()

    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    collection = get_collection()
    consumer = make_consumer()
    total = 0
    last_message = time.time()
    print(f"Consuming '{config.KAFKA_TOPIC}' from {config.KAFKA_BOOTSTRAP_SERVERS} ...")

    try:
        with open(config.INDEX_LOG, "a", encoding="utf-8") as log_file:
            while True:
                messages = consumer.consume(num_messages=BATCH_SIZE, timeout=1.0)
                good = []
                for m in messages:
                    if m.error():
                        if m.error().code() != KafkaError._PARTITION_EOF:
                            print(f"Kafka error: {m.error()}")
                        continue
                    good.append(m)

                if good:
                    n = index_batch(collection, good, log_file)
                    consumer.commit(asynchronous=False)
                    total += n
                    last_message = time.time()
                    print(f"Indexed {n} articles (total {total}, collection size {collection.count()})")
                elif args.idle_exit and time.time() - last_message > args.idle_exit:
                    print(f"No messages for {args.idle_exit}s, exiting.")
                    break
    except KeyboardInterrupt:
        print("Consumer stopped.")
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
