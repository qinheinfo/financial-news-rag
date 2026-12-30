"""Publish synthetic articles to Kafka for testing the RAG side without a Finnhub key.

  python -m rag.publish_samples --set old     # news from 2-3 days ago
  python -m rag.publish_samples --set fresh   # news from the last hour

The two sets talk about the same companies, so you can check whether
streaming / recency-weighted retrieval picks the fresh articles.
All content is SYNTHETIC test data, not real news.
"""

import argparse
import json
from datetime import datetime, timedelta, timezone

from confluent_kafka import Producer

from rag import config

SAMPLES = {
    "old": [
        ("TSLA", 70, "Tesla shares slip as investors await quarterly delivery numbers",
         "Tesla stock fell 2% as analysts debated whether fourth-quarter vehicle deliveries "
         "would meet expectations. (synthetic test article)"),
        ("NVDA", 60, "Nvidia supplier reports strong demand for AI server chips",
         "A major Nvidia supplier said orders for AI data-center components remain strong "
         "into next year. (synthetic test article)"),
        ("AAPL", 50, "Apple faces regulatory review of its App Store fees in Europe",
         "European regulators opened a review of Apple's App Store commission structure. "
         "(synthetic test article)"),
    ],
    "fresh": [
        ("TSLA", 0.5, "Tesla reports record quarterly deliveries, beating estimates",
         "Tesla announced record fourth-quarter deliveries that beat analyst estimates; "
         "shares rose 6% in pre-market trading. (synthetic test article)"),
        ("NVDA", 0.8, "Nvidia unveils new AI chip for data centers",
         "Nvidia introduced a next-generation data-center AI accelerator and said shipments "
         "begin next quarter. (synthetic test article)"),
    ],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=SAMPLES, required=True)
    args = parser.parse_args()

    producer = Producer({
        "bootstrap.servers": config.KAFKA_BOOTSTRAP_SERVERS,
        "broker.address.family": "v4",
    })
    now = datetime.now(timezone.utc)
    errors = []

    for i, (ticker, hours_ago, headline, content) in enumerate(SAMPLES[args.set]):
        article = {
            "article_id": f"sample:{args.set}:{ticker}:{i}",
            "ticker": ticker,
            "headline": headline,
            "content": content,
            "source": "Synthetic Test Data",
            "url": f"https://example.com/sample/{args.set}/{i}",
            "published_at": (now - timedelta(hours=hours_ago)).isoformat(),
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }
        producer.produce(
            config.KAFKA_TOPIC,
            key=ticker,
            value=json.dumps(article).encode("utf-8"),
            callback=lambda err, msg: errors.append(err) if err else None,
        )

    if producer.flush(15) != 0 or errors:
        raise RuntimeError(f"Delivery failed: {errors}")
    print(f"Published {len(SAMPLES[args.set])} '{args.set}' articles to {config.KAFKA_TOPIC}")


if __name__ == "__main__":
    main()
