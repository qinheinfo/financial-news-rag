"""Chroma vector store. article_id is the primary key, so re-delivered Kafka
messages overwrite themselves (idempotent upsert) instead of creating duplicates."""

from datetime import datetime
from functools import lru_cache

import chromadb

from rag import config


def to_ts(iso_string):
    return datetime.fromisoformat(iso_string).timestamp()


@lru_cache(maxsize=1)
def get_client():
    """One shared client: a new one per query leaks connections until Chroma stops answering."""
    return chromadb.HttpClient(host=config.CHROMA_HOST, port=config.CHROMA_PORT)


def get_collection():
    return get_client().get_or_create_collection(
        name=config.CHROMA_COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )


def document_text(article):
    return f"{article['headline']}\n{article.get('content', '')}".strip()


def upsert_articles(collection, articles, embeddings, indexed_at):
    """Upsert a batch. If an article is re-delivered, keep its FIRST indexed_at:
    that is when it became searchable, and static-mode snapshots depend on it.
    Returns {article_id: indexed_at actually stored}."""
    ids = [a["article_id"] for a in articles]
    existing = collection.get(ids=ids, include=["metadatas"])
    first_seen = {i: m["indexed_at"] for i, m in zip(existing["ids"], existing["metadatas"])}
    stored = {i: first_seen.get(i, indexed_at) for i in ids}

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=[document_text(a) for a in articles],
        metadatas=[
            {
                "ticker": a.get("ticker", ""),
                "headline": a.get("headline", ""),
                "source": a.get("source", ""),
                "url": a.get("url", ""),
                "published_at": a["published_at"],
                "ingested_at": a["ingested_at"],
                "indexed_at": stored[a["article_id"]],
                # numeric copies so Chroma can filter on them ($lte / $gte)
                "published_ts": to_ts(a["published_at"]),
                "ingested_ts": to_ts(a["ingested_at"]),
                "indexed_ts": to_ts(stored[a["article_id"]]),
            }
            for a in articles
        ],
    )
    return stored
