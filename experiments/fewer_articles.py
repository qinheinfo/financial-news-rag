"""Do recency or reranking help when Qwen only gets the first two articles instead of five?

  python experiments/fewer_articles.py prompts experiments/results/my-run   # no server needed
  python experiments/search_methods.py answer experiments/results/my-run    # only Ollama running

Reuses the rankings of the finished runs (replay.py, search_methods.py), 30 December, 50 questions.
Needs the corpus (fetch_news.py, build_corpus.py). If the five-article prompts of search_methods.py are
present, each one is rebuilt and compared first. They are not in the repository: they contain full articles.
"""

import json
import sys
from pathlib import Path

from replay import clean
from search_methods import ROOT, write

from rag.rag_query import build_messages

ARTICLES = 2
RESULTS = ROOT / "experiments" / "results"


def load(path):
    return [json.loads(x) for x in open(path, encoding="utf-8")]


def main(out):
    corpus = {a["article_id"]: a for a in map(clean, load(ROOT / "experiments" / "data" / "corpus_500.jsonl"))}

    def messages(row, n):
        hits = [{**a, "document": f"{a['headline']}\n{a['content']}".strip()}
                for a in (corpus[i] for i in row["retrieved"][:n])]
        return build_messages(row["question"], hits, "2026-12-31T00:00:00+00:00", "streaming")

    run = RESULTS / "search-methods-20261231"
    if (run / "prompts.jsonl").exists():
        for r in load(run / "prompts.jsonl"):
            if messages(r, 5) != r["messages"]:
                raise RuntimeError(f"question {r['id']}: rebuilt prompt differs from the saved one")

    fields = ("day", "id", "type", "question", "expected", "earlier", "retrieved")
    rows = [{"search": r["search"], **{k: r[k] for k in fields}}
            for r in load(run / "answers.jsonl") if r["search"] in ("vector", "hybrid_rerank")]
    for r in load(RESULTS / "cng5-replay-20261230" / "run" / "answers.jsonl"):
        if r["day"] == "2026-12-30" and r["mode"] == "streaming_recency":
            rows.append({"search": "recency", **{k: r[k] for k in fields}})
    for r in rows:
        r["messages"] = messages(r, ARTICLES)
        r["retrieved"] = r["retrieved"][:ARTICLES]
    out.mkdir(parents=True)
    write(out / "prompts.jsonl", rows)
    print(len(rows), "prompts,", len({json.dumps(r["messages"]) for r in rows}), "different")


if __name__ == "__main__":
    if sys.argv[1] != "prompts":
        sys.exit(__doc__)
    main(Path(sys.argv[2]).resolve())
