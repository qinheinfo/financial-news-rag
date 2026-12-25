import os
import requests

from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("FINNHUB_API_KEY")

BASE_URL = "https://finnhub.io/api/v1/company-news"


def fetch_news(ticker):
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=2)

    params = {
        "symbol": ticker,
        "from": start_date.isoformat(),
        "to": today.isoformat()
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

    response.raise_for_status()

    return response.json()


if __name__ == "__main__":
    news = fetch_news("TSLA")

    print(f"Received {len(news)} articles")

    if news:
        print(news[0])