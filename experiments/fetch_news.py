"""Save every article of the last N days to a file, one request per day (news_by_day.py).

  python experiments/fetch_news.py --days 14
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from news_by_day import fetch_news

TICKERS = ("TSLA", "AAPL", "NVDA")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--out", type=Path, default=ROOT / "experiments" / "data" / "raw_news.jsonl")
    args = parser.parse_args()

    rows = []
    for ticker in TICKERS:
        news = fetch_news(ticker, args.days)
        print(f"{ticker}: {len(news)}")
        rows += [{"query_ticker": ticker, **raw} for raw in news]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


if __name__ == "__main__":
    main()
