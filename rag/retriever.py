"""Retrieval with the four experiment modes.

  no_rag             - no retrieval at all (LLM only)
  static             - only articles indexed before a snapshot time
                       (simulates a batch index that was built once and never updated)
  streaming          - everything currently in the index, ranked by similarity
  streaming_recency  - streaming + temporal weighting:
                       score = (1 - w) * similarity + w * 0.5 ** (age_hours / half_life)

static and streaming can also search in other ways (config.SEARCH):

  vector         - similar meaning (default)
  keyword        - shared words, BM25
  hybrid         - both rankings merged by reciprocal rank fusion
  hybrid_rerank  - the best hybrid candidates, re-scored by a model that reads them
"""

import re
import time
from collections import Counter
from functools import lru_cache

from rag import config, ollama_client, reranker
from rag.keyword_search import KeywordIndex
from rag.vector_store import get_collection

MODES = ("no_rag", "static", "streaming", "streaming_recency")
SEARCHES = ("vector", "keyword", "hybrid", "hybrid_rerank")
META = ("ticker", "headline", "source", "url", "published_at", "indexed_at")
RRF_K = 60      # usual constant of reciprocal rank fusion


@lru_cache(maxsize=4)
def keyword_index(collection_name):
    return KeywordIndex(get_collection())


def drop_copies(hits):
    """Keep the best-ranked copy: Finnhub returns the same story under several tickers.
    The summary must match too, since some columns reuse one headline for new content."""
    unique = {}
    for h in hits:
        unique.setdefault(re.sub(r"\W+", " ", h["document"].lower()).strip(), h)
    return list(unique.values())


def search_other(question, search, now_ts, snapshot_ts, top_k):
    """keyword, hybrid and hybrid_rerank. Same return value as retrieve()."""
    timings = {"embed_ms": 0.0}
    collection = get_collection()
    rankings = []
    if search != "keyword":
        t0 = time.perf_counter()
        query_vec = ollama_client.embed([question], is_query=True)[0]
        timings["embed_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    t1 = time.perf_counter()
    if search != "keyword":
        rankings.append(collection.query(
            query_embeddings=[query_vec],
            n_results=config.HYBRID_POOL,
            where={"indexed_ts": {"$lte": snapshot_ts}} if snapshot_ts else None,
            include=[],
        )["ids"][0])
    rankings.append(keyword_index(config.CHROMA_COLLECTION).search(question, config.HYBRID_POOL, snapshot_ts))

    # An article near the top of both rankings beats one at the top of only one
    scores = Counter()
    for ranking in rankings:
        for rank, article_id in enumerate(ranking, 1):
            scores[article_id] += 1 / (RRF_K + rank)
    keep = scores.most_common(config.RERANK_CANDIDATES if search == "hybrid_rerank" else 2 * top_k)
    if not keep:
        return [], {**timings, "search_ms": round((time.perf_counter() - t1) * 1000, 1)}
    got = collection.get(ids=[i for i, _ in keep], include=["metadatas", "documents"])
    found = {i: (m, d) for i, m, d in zip(got["ids"], got["metadatas"], got["documents"])}
    timings["search_ms"] = round((time.perf_counter() - t1) * 1000, 1)

    if search == "hybrid_rerank":
        t2 = time.perf_counter()
        ids = [i for i, _ in keep]
        keep = sorted(zip(ids, reranker.score(question, [found[i][1] for i in ids])), key=lambda x: -x[1])
        timings["rerank_ms"] = round((time.perf_counter() - t2) * 1000, 1)

    hits = []
    for article_id, score in keep:
        meta, doc = found[article_id]
        age_hours = max(0.0, (now_ts - meta["published_ts"]) / 3600)
        hits.append({
            "article_id": article_id,
            "document": doc,
            "similarity": None,     # not comparable across these searches
            "recency": round(0.5 ** (age_hours / config.RECENCY_HALF_LIFE_HOURS), 4),
            "score": round(float(score), 4),
            "age_hours": round(age_hours, 2),
            **{k: meta[k] for k in META},
        })
    return drop_copies(hits)[:top_k], timings


def retrieve(question, mode, now_ts, snapshot_ts=None, top_k=None, search=None):
    """Return (hits, timings). Each hit is a dict with metadata + similarity + score."""
    top_k = top_k or config.TOP_K
    if mode == "no_rag":
        return [], {"embed_ms": 0.0, "search_ms": 0.0}
    if mode == "static" and snapshot_ts is None:
        raise ValueError("static mode needs a snapshot time")

    search = search or config.SEARCH
    if search not in SEARCHES:
        raise ValueError(f"unknown search: {search}")
    if search != "vector":
        if mode == "streaming_recency":
            raise ValueError("streaming_recency only works with vector search")
        return search_other(question, search, now_ts, snapshot_ts if mode == "static" else None, top_k)

    t0 = time.perf_counter()
    query_vec = ollama_client.embed([question], is_query=True)[0]
    embed_ms = (time.perf_counter() - t0) * 1000

    n = config.RECENCY_CANDIDATES if mode == "streaming_recency" else 2 * top_k     # spare ones replace copies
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
            **{k: meta[k] for k in META},
        })

    hits.sort(key=lambda h: h["score"], reverse=True)
    return drop_copies(hits)[:top_k], {"embed_ms": round(embed_ms, 1), "search_ms": round(search_ms, 1)}
