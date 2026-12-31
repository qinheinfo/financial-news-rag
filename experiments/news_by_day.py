import os
import time
import requests

from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("FINNHUB_API_KEY")

BASE_URL = "https://finnhub.io/api/v1/company-news"


def fetch_news(ticker, days=3):
    """Articles of the last `days` calendar days (UTC, today included), oldest first.

    One request returns at most about 250 articles, so each day is requested
    separately; a single request for a longer range would lose the older ones.
    """
    today = datetime.now(timezone.utc).date()
    articles = {}

    for back in range(days):
        for raw in fetch_day(ticker, today - timedelta(days=back)):
            articles[raw["id"]] = raw

    return sorted(articles.values(), key=lambda raw: raw["datetime"])


def fetch_day(ticker, day, retries=5):
    params = {
        "symbol": ticker,
        "from": day.isoformat(),
        "to": day.isoformat()
    }

    headers = {
        "X-Finnhub-Token": API_KEY
    }

    response = requests.get(
        BASE_URL,
        params=params,
        headers=headers,
        timeout=15
    )

    # Free plan: 60 requests per minute
    if response.status_code == 429 and retries > 0:
        time.sleep(15)
        return fetch_day(ticker, day, retries - 1)

    response.raise_for_status()

    return response.json()


if __name__ == "__main__":
    news = fetch_news("TSLA")

    print(f"Received {len(news)} articles")

    if news:
        print(news[0])