"""Keyword search (BM25) over the articles in Chroma.

A rare word counts more than a common one, and a long article needs more matches.
The index is kept in memory and picks up new articles before each search, so it
stays as fresh as the vector index.
"""

import math
import re
from collections import Counter

K1, B = 1.2, 0.75
STOP = set(
    "a an the of to in on is are was were has have had does do did what which who how much many "
    "for and or its it by at from with so far most recent recently latest according still be been".split()
)


def words(text):
    found = re.findall(r"[a-z0-9$][a-z0-9$.,']*[a-z0-9]|[a-z0-9]", text.lower())
    return [w for w in (re.sub(r"'s$", "", f) for f in found) if w not in STOP]


class KeywordIndex:
    def __init__(self, collection):
        self.collection = collection
        self.articles = {}      # article_id -> (word counts, length, indexed_ts)

    def refresh(self):
        """Add the articles indexed since the last search."""
        if self.collection.count() == len(self.articles):
            return
        new = [i for i in self.collection.get(include=[])["ids"] if i not in self.articles]
        got = self.collection.get(ids=new, include=["documents", "metadatas"])
        for article_id, text, meta in zip(got["ids"], got["documents"], got["metadatas"]):
            counts = Counter(words(text))
            self.articles[article_id] = (counts, sum(counts.values()), meta["indexed_ts"])

    def search(self, question, n, snapshot_ts=None):
        """Article ids, best match first. Articles without any matching word are left out."""
        self.refresh()
        pool = {i: a for i, a in self.articles.items() if snapshot_ts is None or a[2] <= snapshot_ts}
        if not pool:
            return []
        mean_length = sum(a[1] for a in pool.values()) / len(pool)
        scores = Counter()
        for word in sorted(set(words(question))):
            having = [(i, a[0][word], a[1]) for i, a in pool.items() if word in a[0]]
            rarity = math.log(1 + (len(pool) - len(having) + 0.5) / (len(having) + 0.5))
            for article_id, count, length in having:
                norm = K1 * (1 - B + B * length / mean_length)
                scores[article_id] += rarity * count * (K1 + 1) / (count + norm)
        return [i for i, _ in scores.most_common(n)]
