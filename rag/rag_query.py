"""Ask a question with one of the four experiment modes.

  python -m rag.rag_query "What is the latest news on Tesla?" --mode streaming
  python -m rag.rag_query "..." --mode static --snapshot 2026-12-30T08:00:00+00:00
  python -m rag.rag_query "..." --mode streaming_recency
  python -m rag.rag_query "..." --mode no_rag

Every query is appended to experiments/logs/queries.jsonl with timings
(embed / search / LLM / total) and freshness of the retrieved articles.
"""

import argparse
import json
import time
from datetime import datetime, timezone

from rag import config, ollama_client
from rag.retriever import MODES, retrieve

SYSTEM_RAG = (
    "You are a financial news assistant. Answer the question using ONLY the news "
    "articles provided. Cite articles like [1], [2]. Prefer the most recent articles "
    "when they conflict. If the articles do not contain the answer, say so. "
    "Be concise (at most 5 sentences)."
)
SYSTEM_NO_RAG = (
    "You are a financial news assistant. Answer the question from your own knowledge. "
    "If you do not know recent events, say so. Be concise (at most 5 sentences)."
)


def build_messages(question, hits, now_iso, mode):
    if mode == "no_rag":
        user = f"Current time: {now_iso}\n\nQuestion: {question}"
        return [{"role": "system", "content": SYSTEM_NO_RAG}, {"role": "user", "content": user}]

    blocks = [
        f"[{i}] ({h['ticker']}, published {h['published_at']}, source {h['source']})\n{h['document']}"
        for i, h in enumerate(hits, 1)
    ]
    context = "\n\n".join(blocks) if blocks else "(no articles found)"
    user = f"Current time: {now_iso}\n\nNews articles:\n{context}\n\nQuestion: {question}"
    return [{"role": "system", "content": SYSTEM_RAG}, {"role": "user", "content": user}]


def answer(question, mode="streaming", snapshot_ts=None, now_ts=None, top_k=None):
    """Run one query end to end and return a result record (also logged)."""
    started = time.perf_counter()
    query_ts = time.time()
    now_ts = now_ts or query_ts
    now_iso = datetime.fromtimestamp(now_ts, tz=timezone.utc).isoformat()

    hits, timings = retrieve(question, mode, now_ts, snapshot_ts=snapshot_ts, top_k=top_k)
    text, llm_stats = ollama_client.chat(build_messages(question, hits, now_iso, mode))
    total_ms = (time.perf_counter() - started) * 1000

    ages = [h["age_hours"] for h in hits]
    record = {
        "query_time": datetime.fromtimestamp(query_ts, tz=timezone.utc).isoformat(),
        "mode": mode,
        "question": question,
        "llm_model": config.LLM_MODEL,
        "snapshot_ts": snapshot_ts,
        "answer": text,
        "sources": [
            {k: h[k] for k in ("article_id", "headline", "published_at",
                               "similarity", "recency", "score", "age_hours")}
            for h in hits
        ],
        # Answer Freshness: how old the context given to the LLM is
        "freshness": {
            "newest_age_hours": min(ages) if ages else None,
            "mean_age_hours": round(sum(ages) / len(ages), 2) if ages else None,
        },
        # Query-to-Answer Latency breakdown
        "timings_ms": {**timings, **llm_stats, "total_ms": round(total_ms, 1)},
    }

    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.QUERY_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--mode", choices=MODES, default="streaming")
    parser.add_argument("--snapshot", help="ISO time; static mode only sees articles indexed before it")
    parser.add_argument("--top-k", type=int)
    args = parser.parse_args()

    snapshot_ts = datetime.fromisoformat(args.snapshot).timestamp() if args.snapshot else None
    r = answer(args.question, args.mode, snapshot_ts=snapshot_ts, top_k=args.top_k)

    print(f"\n=== mode: {r['mode']} ===")
    for i, s in enumerate(r["sources"], 1):
        print(f"[{i}] score={s['score']:.3f} sim={s['similarity'] or float('nan'):.3f} "
              f"age={s['age_hours']:.1f}h  {s['headline']}")
    print(f"\nAnswer:\n{r['answer']}\n")
    print(f"Timings (ms): {r['timings_ms']}")
    print(f"Freshness: {r['freshness']}")


if __name__ == "__main__":
    main()
