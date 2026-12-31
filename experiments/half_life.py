"""Compare recency half-lives on the 50 questions, retrieval only (needs Ollama, not Kafka or Chroma).

Recomputes the ranking of rag/retriever.py with exact cosine similarity for each replay day and
checks it against the ranks saved by replay.py.

  python experiments/half_life.py experiments/results/cng5-replay-20261230/run
"""

import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from replay import RECENCY_WEIGHT, clean, state
from run_experiments import ROOT

from rag import config, ollama_client
from rag.vector_store import document_text, to_ts

HALF_LIVES = (24, 72, 168)


def unit(vectors):
    v = np.array(vectors)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def main():
    run = Path(sys.argv[1])
    here = ROOT / "experiments"
    articles = [clean(json.loads(x)) for x in open(here / "data" / "corpus_500.jsonl", encoding="utf-8")]
    questions = [q for q in json.loads((here / "questions.json").read_text()) if q["timeline"]]
    docs = unit(sum((ollama_client.embed([document_text(a) for a in articles[i:i + 32]])
                     for i in range(0, len(articles), 32)), []))
    asks = unit(ollama_client.embed([q["question"] for q in questions], is_query=True))
    published = np.array([to_ts(a["published_at"]) for a in articles])
    similarity = asks @ docs.T

    rows = []
    for day in sorted({a["published_at"][:10] for a in articles}):
        end = datetime.fromisoformat(day + "T00:00:00+00:00") + timedelta(days=1)
        known = np.flatnonzero(published < end.timestamp())
        age = (end.timestamp() - published) / 3600
        for q, sims in zip(questions, similarity):
            now, before = state(q, end)
            if not now:
                continue
            best = known[np.argsort(-sims[known], kind="stable")][:config.RECENCY_CANDIDATES]
            old = {s for b in before for s in b["sources"]} - set(now["sources"])
            for h in (None, *HALF_LIVES):
                score = sims[best] if h is None else \
                    (1 - RECENCY_WEIGHT) * sims[best] + RECENCY_WEIGHT * 0.5 ** (age[best] / h)
                top = [articles[i]["article_id"] for i in best[np.argsort(-score, kind="stable")][:config.TOP_K]]
                new = next((i for i, x in enumerate(top, 1) if x in now["sources"]), 0)
                stale = next((i for i, x in enumerate(top, 1) if x in old), 0)
                rows.append({"day": day, "id": q["id"], "type": q["type"], "half_life": h, "rank": new,
                             "stale_first": bool(stale and (not new or stale < new))})

    saved = {(r["day"], r["id"], r["mode"]): r["rank"] for r in map(json.loads, open(run / "ranks.jsonl"))}
    for h, mode in ((None, "streaming"), (24, "streaming_recency")):
        g = [r for r in rows if r["half_life"] == h]
        print(f"check {mode}: {sum(r['rank'] == saved[r['day'], r['id'], mode] for r in g)} of {len(g)} ranks identical")

    def show(title, keep):
        print(f"\n{title}")
        for h in (None, *HALF_LIVES):
            g = [r for r in rows if r["half_life"] == h and keep(r)]
            print(f"  {'none' if h is None else h:>5}  n={len(g)}  top1={sum(r['rank'] == 1 for r in g)}"
                  f"  top5={sum(r['rank'] > 0 for r in g)}  mrr={np.mean([1 / r['rank'] if r['rank'] else 0 for r in g]):.3f}"
                  f"  old_before_new={sum(r['stale_first'] for r in g)}")

    last = max(r["day"] for r in rows)
    show("All days", lambda r: True)
    for t in ("changed", "stable", "noise"):
        show(f"All days, {t}", lambda r: r["type"] == t)
    show(f"{last} only", lambda r: r["day"] == last)
    show(f"{last}, changed", lambda r: r["day"] == last and r["type"] == "changed")

    print("\nMRR difference to 24 h, 95% interval from resampling questions")
    per = defaultdict(lambda: defaultdict(list))
    for r in rows:
        per[r["id"]][r["half_life"]].append(1 / r["rank"] if r["rank"] else 0)
    ids, rng = list(per), random.Random(0)
    for h in (None, 72, 168):
        def diff(sample):
            a = [x for i in sample for x in per[i][h]]
            b = [x for i in sample for x in per[i][24]]
            return np.mean(a) - np.mean(b)
        boot = [diff(rng.choices(ids, k=len(ids))) for _ in range(2000)]
        print(f"  {h}: {diff(ids):+.3f}  [{np.percentile(boot, 2.5):+.3f}, {np.percentile(boot, 97.5):+.3f}]")

    final = {(r["id"], r["half_life"]): r["rank"] for r in rows if r["day"] == last}
    print("\nFinal-day ranks that differ (none, 24, 72, 168)")
    for q in questions:
        v = [final[q["id"], h] for h in (None, *HALF_LIVES)]
        if len(set(v[1:])) > 1:
            print(" ", q["id"], q["type"], v)
    (run / "half_life.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    main()
