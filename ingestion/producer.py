import json
import time
import sys
import os

from confluent_kafka import Producer
from news_api import fetch_news
from normalizer import normalize_article
from state import init_db, is_sent, mark_sent


TICKERS = ["TSLA", "AAPL", "NVDA"]
POLL_INTERVAL = 60

producer = Producer({
    "bootstrap.servers": os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        "localhost:39092"
    ),
    "message.timeout.ms": 10000
    "broker.address.family": "v4",
})


def send_article(article):
    result = []

    def delivery_report(err, msg):
        result.append((err, msg))

    producer.produce(
        topic="financial-news",
        key=article["ticker"],
        value=json.dumps(article).encode("utf-8"),
        callback=delivery_report
    )

    remaining = producer.flush(15)

    if remaining != 0 or not result:
        raise RuntimeError("Delivery timed out")

    err, msg = result[0]

    if err is not None:
        raise RuntimeError(str(err))

    print(
        f"Delivered | {article['article_id']} | "
        f"Partition: {msg.partition()} | "
        f"Offset: {msg.offset()}"
    )


def poll_once(conn):
    for ticker in TICKERS:
        articles = fetch_news(ticker)

        sent = 0
        skipped = 0

        for raw in articles:
            article = normalize_article(raw, ticker)
            article_id = article["article_id"]

            if is_sent(conn, article_id):
                skipped += 1
                continue

            send_article(article)

            mark_sent(conn, article_id)
            sent += 1

        print(
            f"{ticker}: Fetched={len(articles)}, "
            f"Sent={sent}, Skipped={skipped}"
        )


def main():
    conn = init_db()

    try:
        if "--once" in sys.argv:
            poll_once(conn)
            return

        while True:
            poll_once(conn)
            print("Waiting 60 seconds...")
            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("Producer stopped.")

    finally:
        conn.close()


if __name__ == "__main__":
    main()