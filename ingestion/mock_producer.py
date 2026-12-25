import json
from datetime import datetime, timezone
from confluent_kafka import Producer

producer = Producer({
    "bootstrap.servers": "localhost:39092"
})

now = datetime.now(timezone.utc).isoformat()

article = {
    "article_id": "mock-002",
    "ticker": "TSLA",
    "headline": "Example financial news",
    "content": "This is a mock financial news article.",
    "source": "Mock News",
    "url": "https://example.com/mock-002",
    "published_at": now,
    "ingested_at": now
}

def delivery_report(err, msg):
    if err is not None:
        raise RuntimeError(f"Delivery failed: {err}")

    print(
        f"Delivered to {msg.topic()} | "
        f"Partition: {msg.partition()} | "
        f"Offset: {msg.offset()}"
    )

producer.produce(
    topic="financial-news",
    key=article["ticker"],
    value=json.dumps(article).encode("utf-8"),
    callback=delivery_report
)

if producer.flush(15) != 0:
    raise RuntimeError("Messages remain undelivered")