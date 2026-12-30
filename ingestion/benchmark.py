import json
import sys
import time
from datetime import datetime, timezone
from statistics import mean
from math import ceil
from uuid import uuid4

from confluent_kafka import Producer


TOPIC = "financial-news-benchmark"
NUM_MESSAGES = int(sys.argv[1]) if len(sys.argv) > 1 else 1000

producer = Producer({
    "bootstrap.servers": "127.0.0.1:39092",
    "broker.address.family": "v4",
    "acks": "all",
    "enable.idempotence": True,
    "linger.ms": 5,
    "message.timeout.ms": 20000,
})

stats = {
    "delivered": 0,
    "failed": 0,
}

latencies = []


def delivery_callback(err, msg):
    if err is not None:
        stats["failed"] += 1
    else:
        stats["delivered"] += 1

        latency = msg.latency()

        if latency is not None:
            latencies.append(latency * 1000)


tickers = ["TSLA", "AAPL", "NVDA"]
run_id = uuid4().hex

if "--warm" in sys.argv:
    print("Warming up Kafka producer...")

    for i in range(30):
        ticker = tickers[i % len(tickers)]
        now = datetime.now(timezone.utc).isoformat()

        article = {
            "article_id": f"warmup-{run_id}-{i}",
            "ticker": ticker,
            "headline": "Warm-up article",
            "content": "Synthetic warm-up message.",
            "source": "Benchmark",
            "url": "https://example.com/warmup",
            "published_at": now,
            "ingested_at": now,
        }

        producer.produce(
            TOPIC,
            key=ticker,
            value=json.dumps(article).encode("utf-8"),
            callback=delivery_callback,
        )

    pending = producer.flush(30)

    if pending or stats["failed"] or stats["delivered"] != 30:
        raise RuntimeError("Warm-up failed")

    stats["delivered"] = 0
    stats["failed"] = 0
    latencies.clear()

start = time.perf_counter()

for i in range(NUM_MESSAGES):
    ticker = tickers[i % len(tickers)]
    now = datetime.now(timezone.utc).isoformat()

    article = {
        "article_id": f"benchmark-{run_id}-{i}",
        "ticker": ticker,
        "headline": "Benchmark financial news",
        "content": "Synthetic news article for performance testing.",
        "source": "Benchmark",
        "url": "https://example.com/benchmark",
        "published_at": now,
        "ingested_at": now,
    }

    while True:
        try:
            producer.produce(
                TOPIC,
                key=ticker,
                value=json.dumps(article).encode("utf-8"),
                callback=delivery_callback,
            )
            break

        except BufferError:
            producer.poll(0.1)

    producer.poll(0)


pending = producer.flush(30)

elapsed = time.perf_counter() - start

print("\n--- Benchmark Results ---")
print(f"Messages: {NUM_MESSAGES}")
print(f"Delivered: {stats['delivered']}")
print(f"Failed: {stats['failed']}")
print(f"Pending: {pending}")
print(f"Elapsed time: {elapsed:.3f} s")
print(f"Throughput: {stats['delivered'] / elapsed:.2f} events/s")

if latencies:
    ordered = sorted(latencies)
    p95 = ordered[ceil(len(ordered) * 0.95) - 1]

    print(f"Average latency: {mean(latencies):.2f} ms")
    print(f"P95 latency: {p95:.2f} ms")
    print(f"Max latency: {max(latencies):.2f} ms")