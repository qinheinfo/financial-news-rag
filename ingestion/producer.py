import logging
import requests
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
TOPIC = os.getenv("KAFKA_TOPIC", "financial-news")
MAX_CONSECUTIVE_FAILURES = 5

logger = logging.getLogger(__name__)


class DeliveryError(RuntimeError):
    pass

producer = Producer({
    "bootstrap.servers": os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        "localhost:39092"
    ),
    "message.timeout.ms": 10000,
    "broker.address.family": "v4",
})


def send_article(article):
    result = []

    def delivery_report(err, msg):
        result.append((err, msg))

    producer.produce(
        topic=TOPIC,
        key=article["ticker"],
        value=json.dumps(article).encode("utf-8"),
        callback=delivery_report
    )

    remaining = producer.flush(15)

    if remaining != 0 or not result:
        raise DeliveryError("Delivery timed out")

    err, msg = result[0]

    if err is not None:
        raise DeliveryError(str(err))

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

def is_retryable(error):
    if isinstance(error, requests.HTTPError):
        response = error.response

        if response is None:
            return False

        status = response.status_code

        return status == 429 or 500 <= status < 600

    return isinstance(
        error,
        (
            DeliveryError,
            requests.Timeout,
            requests.ConnectionError,
        ),
    )


def run_forever(conn):
    consecutive_failures = 0

    while True:
        try:
            poll_once(conn)

        except (
            DeliveryError,
            requests.Timeout,
            requests.ConnectionError,
            requests.HTTPError,
        ) as error:

            if not is_retryable(error):
                raise

            consecutive_failures += 1

            logger.warning(
                "Polling failed (%s): %d/%d",
                type(error).__name__,
                consecutive_failures,
                MAX_CONSECUTIVE_FAILURES,
            )

            if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                logger.error("Maximum consecutive failures reached")
                raise

        else:
            consecutive_failures = 0

        logger.info("Waiting %d seconds", POLL_INTERVAL)
        time.sleep(POLL_INTERVAL)

def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    conn = init_db()

    try:
        if "--once" in sys.argv:
            poll_once(conn)
            return

        run_forever(conn)

    except KeyboardInterrupt:
        print("Producer stopped.")

    finally:
        conn.close()


if __name__ == "__main__":
    main()