"""Pick a balanced sample from raw_news.jsonl and publish it to Kafka in time order.

  python experiments/build_corpus.py --size 500            # only write the sample
  python experiments/build_corpus.py --size 500 --publish  # also send it to Kafka
  python experiments/build_corpus.py --ids experiments/corpus_ids.txt   # exactly the 500 articles of the report

Kept: articles whose headline or summary names the company, with a usable summary.
Each company gets an equal share, spread over days in proportion to its news volume.
"""

import argparse
import json
import random
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ingestion")]

from normalizer import normalize_article  # noqa: E402

DATA = ROOT / "experiments" / "data"
NAMES = {"TSLA": r"\btesla\b|\btsla\b|\bmusk\b",
         "AAPL": r"\bapple\b|\baapl\b|\biphone|\btim cook\b",
         "NVDA": r"\bnvidia\b|\bnvda\b|\bjensen huang\b"}
MIN_SUMMARY = 40


def key(headline):
    return re.sub(r"\W+", " ", headline.lower()).strip()


def candidates(rows):
    """One entry per article, filed under the company it is most clearly about."""
    best = {}
    for r in rows:
        summary = (r.get("summary") or "").strip()
        if len(summary) < MIN_SUMMARY:
            continue
        pattern = NAMES[r["query_ticker"]]
        rank = 2 if re.search(pattern, r["headline"], re.I) else 1 if re.search(pattern, summary, re.I) else 0
        k = key(r["headline"])
        if rank and (k not in best or rank > best[k][0]):
            best[k] = (rank, r)
    return best.values()


def sample(pool, size, rng):
    groups = defaultdict(lambda: defaultdict(list))
    for rank, r in pool:
        day = datetime.fromtimestamp(r["datetime"], timezone.utc).date().isoformat()
        groups[r["query_ticker"]][day].append((rank, r))
    chosen = []
    for i, ticker in enumerate(NAMES):
        days = groups[ticker]
        total = sum(map(len, days.values()))
        want = min(total, size // len(NAMES) + (i < size % len(NAMES)))
        share = {d: want * len(v) / total for d, v in days.items()}
        quota = {d: int(x) for d, x in share.items()}
        for d in sorted(days, key=lambda d: quota[d] - share[d])[:want - sum(quota.values())]:
            quota[d] += 1
        for d, items in sorted(days.items()):
            rng.shuffle(items)
            items.sort(key=lambda x: -x[0])  # headline matches first
            chosen += [r for _, r in items[:quota[d]]]
    return sorted(chosen, key=lambda r: r["datetime"])


def by_ids(rows, path):
    """The articles listed in `path` (one article_id per line), in that order."""
    found = {f"finnhub:{r['query_ticker']}:{r['id']}": r for r in rows}
    ids = path.read_text().split()
    missing = [i for i in ids if i not in found]
    if missing:
        print(f"WARNING: {len(missing)} of {len(ids)} articles are not in raw_news.jsonl, e.g. {missing[:3]}")
    return [found[i] for i in ids if i in found]


def publish(articles):
    from confluent_kafka import Producer
    from rag import config
    errors = []
    producer = Producer({"bootstrap.servers": config.KAFKA_BOOTSTRAP_SERVERS, "broker.address.family": "v4"})
    for a in articles:
        a["ingested_at"] = datetime.now(timezone.utc).isoformat()
        producer.produce(config.KAFKA_TOPIC, key=a["ticker"], value=json.dumps(a).encode(),
                         callback=lambda e, m: errors.append(str(e)) if e else None)
        producer.poll(0)
    if producer.flush(30) or errors:
        raise RuntimeError(f"delivery failed: {errors[:3]}")
    print(f"Published {len(articles)} articles to {config.KAFKA_TOPIC}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, default=500)
    parser.add_argument("--ids", type=Path, help="take exactly the articles listed in this file, no sampling")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    rows = [json.loads(x) for x in open(DATA / "raw_news.jsonl", encoding="utf-8")]
    pool = list(candidates(rows))
    chosen = by_ids(rows, args.ids) if args.ids else sample(pool, args.size, random.Random(0))
    articles = [normalize_article(r, r["query_ticker"]) for r in chosen]
    counts = {t: (sum(r["query_ticker"] == t for _, r in pool), sum(a["ticker"] == t for a in articles)) for t in NAMES}
    print(f"raw {len(rows)}, candidates {len(pool)}, sample {len(articles)}; (candidates, sampled): {counts}")
    out = DATA / f"corpus_{len(args.ids.read_text().split()) if args.ids else args.size}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(a, ensure_ascii=False) + "\n" for a in articles)
    if args.publish:
        publish(articles)


if __name__ == "__main__":
    main()
