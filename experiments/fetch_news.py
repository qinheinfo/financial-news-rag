"""Save every article of a period to a file, one request per day (news_by_day.py).

  python experiments/fetch_news.py --start 2026-12-17 --end 2026-12-30   # the period used in the report
  python experiments/fetch_news.py --days 14                             # the last 14 days
"""

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from news_by_day import fetch_day, fetch_news

TICKERS = ("TSLA", "AAPL", "NVDA")


def fetch_period(ticker, start, end):
    """Articles published from `start` to `end` (UTC dates, both included), oldest first."""
    articles = {}
    for i in range((end - start).days + 1):
        for raw in fetch_day(ticker, start + timedelta(days=i)):
            articles[raw["id"]] = raw
    return sorted(articles.values(), key=lambda raw: raw["datetime"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--start", type=date.fromisoformat, help="first day, YYYY-MM-DD (needs --end)")
    parser.add_argument("--end", type=date.fromisoformat, help="last day, YYYY-MM-DD (needs --start)")
    parser.add_argument("--out", type=Path, default=ROOT / "experiments" / "data" / "raw_news.jsonl")
    args = parser.parse_args()
    if bool(args.start) != bool(args.end):
        parser.error("--start and --end must be given together")
    if args.start and args.start > args.end:
        parser.error("--start must not be after --end")

    rows = []
    for ticker in TICKERS:
        news = fetch_period(ticker, args.start, args.end) if args.start else fetch_news(ticker, args.days)
        print(f"{ticker}: {len(news)}")
        rows += [{"query_ticker": ticker, **raw} for raw in news]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


if __name__ == "__main__":
    main()
