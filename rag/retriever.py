"""Retrieval with the four experiment modes.

  no_rag             - no retrieval at all (LLM only)
  static             - only articles indexed before a snapshot time
                       (simulates a batch index that was built once and never updated)
  streaming          - everything currently in the index, ranked by similarity
  streaming_recency  - streaming + temporal weighting:
                       score = (1 - w) * similarity + w * 0.5 ** (age_hours / half_life)
"""

import time

from rag import config, ollama_client
from rag.vector_store import get_collection

MODES = ("no_rag", "static", "streaming", "streaming_recency")


def retrieve(question, mode, now_ts, snapshot_ts=None, top_k=None):
    """Return (hits, timings). Each hit is a dict with metadata + similarity + score."""
    top_k = top_k or config.TOP_K
    if mode == "no_rag":
        return [], {"embed_ms": 0.0, "search_ms": 0.0}
    if mode == "static" and snapshot_ts is None:
        raise ValueError("static mode needs a snapshot time")

    t0 = time.perf_counter()
    query_vec = ollama_client.embed([question], is_query=True)[0]
    embed_ms = (time.perf_counter() - t0) * 1000

    n = config.RECENCY_CANDIDATES if mode == "streaming_recency" else top_k
    where = {"indexed_ts": {"$lte": snapshot_ts}} if mode == "static" else None

    t1 = time.perf_counter()
    collection = get_collection()
    result = collection.query(
        query_embeddings=[query_vec],
        n_results=n,
        where=where,
        include=["metadatas", "documents", "distances"],
    )
    search_ms = (time.perf_counter() - t1) * 1000

    hits = []
    for article_id, meta, doc, dist in zip(
        result["ids"][0], result["metadatas"][0], result["documents"][0], result["distances"][0]
    ):
        similarity = 1.0 - dist  # cosine distance -> cosine similarity
        age_hours = max(0.0, (now_ts - meta["published_ts"]) / 3600)
        recency = 0.5 ** (age_hours / config.RECENCY_HALF_LIFE_HOURS)
        if mode == "streaming_recency":
            w = config.RECENCY_WEIGHT
            score = (1 - w) * similarity + w * recency
        else:
            score = similarity
        hits.append({
            "article_id": article_id,
            "document": doc,
            "similarity": round(similarity, 4),
            "recency": round(recency, 4),
            "score": round(score, 4),
            "age_hours": round(age_hours, 2),
            **{k: meta[k] for k in ("ticker", "headline", "source", "url",
                                    "published_at", "indexed_at")},
        })

    hits.sort(key=lambda h: h["score"], reverse=True)
    return hits[:top_k], {"embed_ms": round(embed_ms, 1), "search_ms": round(search_ms, 1)}
