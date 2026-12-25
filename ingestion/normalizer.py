from datetime import datetime, timezone


def normalize_article(raw, ticker):
    return {
        "article_id": f"finnhub:{ticker}:{raw['id']}",
        "ticker": ticker,
        "headline": raw["headline"],
        "content": raw.get("summary", ""),
        "source": raw.get("source", ""),
        "url": raw.get("url", ""),
        "published_at": datetime.fromtimestamp(
            raw["datetime"],
            tz=timezone.utc
        ).isoformat(),
        "ingested_at": datetime.now(
            timezone.utc
        ).isoformat()
    }