"""Compare four ways to find the articles: vector, keyword, hybrid, hybrid + reranker.

  python experiments/search_methods.py retrieve experiments/results/my-run   # Kafka, Chroma, Ollama running
  python experiments/search_methods.py answer experiments/results/my-run     # only Ollama running

retrieve  replays the 500 articles day by day (as replay.py), records the rank of the first correct
          article for every method, times each search, and saves the prompts of the last day
answer    lets Qwen answer those prompts; labels are added later (see JUDGING.md)

Only the search differs: streaming mode, no recency weighting, 5 articles, same prompt and model.
"""

import json
import random
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from replay import clean, state
from run_experiments import ROOT, Stream, utc

from rag import config, ollama_client, reranker
from rag.rag_query import build_messages
from rag.retriever import SEARCHES, retrieve
from rag.vector_store import get_client

DEPTH = 20      # ranks are recorded down to here; Qwen sees the first config.TOP_K


def write(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def run_retrieve(out):
    out.mkdir(parents=True)
    here = ROOT / "experiments"
    questions = json.loads((here / "questions.json").read_text())
    days = defaultdict(list)
    for line in open(here / "data" / "corpus_500.jsonl", encoding="utf-8"):
        a = clean(json.loads(line))
        days[a["published_at"][:10]].append(a)

    stream = Stream("search", out)
    config.CHROMA_COLLECTION = stream.name

    # The same question and article pairs come back every day, so remember them while ranking
    embed, score = ollama_client.embed, reranker.score
    seen = lru_cache(None)(lambda text: embed([text], is_query=True))
    pair = lru_cache(None)(lambda q, text: score(q, [text])[0])

    ranks, prompts, times, sent = [], [], [], 1
    try:
        stream.start()
        stream.warm_up()
        get_client().get_collection(stream.name).delete(ids=["warmup"])
        ollama_client.embed = lambda texts, is_query=False: seen(texts[0])
        reranker.score = lambda q, texts: [pair(q, t) for t in texts]
        for day in sorted(days):
            for a in sorted(days[day], key=lambda a: a["published_at"]):
                stream.send(a)
            stream.flush()
            sent += len(days[day])
            stream.wait(sent)
            time.sleep(0.3)
            if stream.count() != sent - 1:
                raise RuntimeError(f"index has {stream.count()} articles, expected {sent - 1}")
            end = datetime.fromisoformat(day + "T00:00:00+00:00") + timedelta(days=1)
            for q in questions:
                now, before = state(q, end)
                for search in SEARCHES:
                    if now:
                        hits, _ = retrieve(q["question"], "streaming", end.timestamp(), top_k=DEPTH, search=search)
                        rank = next((i for i, h in enumerate(hits, 1) if h["article_id"] in now["sources"]), 0)
                        ranks.append({"day": day, "id": q["id"], "type": q["type"], "search": search, "rank": rank})
                    if day == max(days):
                        hits, _ = retrieve(q["question"], "streaming", end.timestamp(), search=search)
                        prompts.append({
                            "day": day, "id": q["id"], "type": q["type"], "search": search, "question": q["question"],
                            "expected": now["answer"] if now else "not in the news",
                            "earlier": [s["answer"] for s in before],
                            "retrieved": [h["article_id"] for h in hits],
                            "messages": build_messages(q["question"], hits, end.isoformat(), "streaming")})
            print(day, "indexed", sent - 1, flush=True)

        ollama_client.embed, reranker.score = embed, score
        for search in SEARCHES:
            retrieve("warm up", "streaming", end.timestamp(), search=search)
        for q in questions:
            for search in SEARCHES:
                started = time.perf_counter()
                _, t = retrieve(q["question"], "streaming", end.timestamp(), search=search)
                times.append({"id": q["id"], "search": search, **t,
                              "total_ms": round((time.perf_counter() - started) * 1000, 1)})
    finally:
        stream.stop()
    write(out / "ranks.jsonl", ranks)
    write(out / "times.jsonl", times)
    write(out / "prompts.jsonl", prompts)
    (out / "settings.json").write_text(json.dumps({
        "finished": utc(), "articles": sent - 1, "top_k": config.TOP_K, "embed": config.EMBED_MODEL,
        "llm": config.LLM_MODEL, "reranker": config.RERANK_MODEL, "hybrid_pool": config.HYBRID_POOL,
        "rerank_candidates": config.RERANK_CANDIDATES}, indent=1))


def run_answer(out):
    rows = [json.loads(x) for x in open(out / "prompts.jsonl", encoding="utf-8")]
    ollama_client.chat([{"role": "user", "content": "Say OK."}])
    answers = {}        # methods that found the same articles in the same order share one answer
    for r in rows:
        prompt = json.dumps(r.pop("messages"))
        if prompt not in answers:
            answers[prompt] = ollama_client.chat(json.loads(prompt))[0]
        r["answer"] = answers[prompt]
    random.Random(2).shuffle(rows)
    write(out / "answers.jsonl", [{**r, "key": i} for i, r in enumerate(rows, 1)])
    print(f"{len(rows)} answers, {len(answers)} different prompts")


if __name__ == "__main__":
    {"retrieve": run_retrieve, "answer": run_answer}[sys.argv[1]](Path(sys.argv[2]).resolve())
