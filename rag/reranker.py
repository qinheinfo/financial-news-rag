"""Second look at the candidates: a small model reads the question together with each
article and scores how well the article answers it. Needs: pip install fastembed."""

from functools import lru_cache

from rag import config


@lru_cache(maxsize=1)
def get_model():
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    return TextCrossEncoder(config.RERANK_MODEL, cache_dir=config.RERANK_CACHE)


def score(question, texts):
    """One relevance score per text, higher is better."""
    return list(get_model().rerank(question, texts))
