"""Replay the 500 real articles day by day and test the index at the end of each day.

  python experiments/replay.py --out experiments/results/my-run [--no-llm] [--answer-days 2026-12-27]

Articles go through Kafka -> consumer -> Chroma in publication order. After each day:
  retrieval  every question whose answer is already in the news (rank of a correct article)
  answers    on ANSWER_DAYS, Qwen answers; labels are added later (see JUDGING.md)

  no_rag             no news, last day only
  static             index frozen after FREEZE_DAY
  streaming          everything published so far
  streaming_recency  same index, RECENCY_WEIGHT fixed beforehand on the synthetic data
"""

import argparse
import html
import json
import random
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from run_experiments import ROOT, Stream, mean, utc

from rag import config, ollama_client
from rag.rag_query import answer
from rag.retriever import retrieve
from rag.vector_store import get_client

FREEZE_DAY = "2026-12-20"
ANSWER_DAYS = {"2026-12-21": ("changed",), "2026-12-24": ("changed",),
               "2026-12-27": ("changed",),
               "2026-12-30": ("changed", "stable", "noise")}
RECENCY_WEIGHT = 0.1
MODES = ("static", "streaming", "streaming_recency")


def clean(article):
    text = html.unescape(article["content"])
    if text.startswith("Key Takeaways"):
        text = text[len("Key Takeaways"):].strip()
    return {**article, "headline": html.unescape(article["headline"]), "content": text}


def state(question, end):
    """(expected state, earlier states) as known at time `end`."""
    known = [s for s in question["timeline"] if datetime.fromisoformat(s["from"]) < end]
    return (known[-1], known[:-1]) if known else (None, [])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--answer-days", nargs="+", choices=ANSWER_DAYS, default=list(ANSWER_DAYS),
                        help="only let Qwen answer on these days (default: all of them)")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)

    here = ROOT / "experiments"
    questions = json.loads((here / "questions.json").read_text())
    days = defaultdict(list)
    for line in open(here / "data" / "corpus_500.jsonl", encoding="utf-8"):
        a = clean(json.loads(line))
        days[a["published_at"][:10]].append(a)

    config.RECENCY_WEIGHT = RECENCY_WEIGHT
    stream = Stream("replay", out)
    config.CHROMA_COLLECTION = stream.name
    config.LOG_DIR, config.QUERY_LOG = stream.dir, stream.dir / "queries.jsonl"
    if not args.no_llm:
        ollama_client.chat([{"role": "user", "content": "Say OK."}])

    ranks, answers, sent, snapshot = [], [], 1, None
    try:
        stream.start()
        stream.warm_up()
        get_client().get_collection(stream.name).delete(ids=["warmup"])
        for day in sorted(days):
            for a in sorted(days[day], key=lambda a: a["published_at"]):
                stream.send(a)
            stream.flush()
            sent += len(days[day])
            stream.wait(sent)
            time.sleep(0.3)
            if stream.count() != sent - 1:
                raise RuntimeError(f"index has {stream.count()} articles, expected {sent - 1}")
            if day <= FREEZE_DAY:
                snapshot = time.time()
                time.sleep(0.3)

            end = datetime.fromisoformat(day + "T00:00:00+00:00") + timedelta(days=1)
            for q in questions:
                now, before = state(q, end)
                if now:
                    for mode in MODES:
                        hits, _ = retrieve(q["question"], mode, end.timestamp(), snapshot_ts=snapshot)
                        ids = [h["article_id"] for h in hits]
                        rank = next((i for i, x in enumerate(ids, 1) if x in now["sources"]), 0)
                        ranks.append({"day": day, "id": q["id"], "type": q["type"], "mode": mode, "rank": rank})
                if args.no_llm or day not in args.answer_days or q["type"] not in ANSWER_DAYS.get(day, ()):
                    continue
                for mode in MODES + (("no_rag",) if day == max(days) else ()):
                    r = answer(q["question"], mode, snapshot_ts=snapshot, now_ts=end.timestamp())
                    answers.append({"day": day, "id": q["id"], "type": q["type"], "mode": mode,
                                    "question": q["question"],
                                    "expected": now["answer"] if now else "not in the news",
                                    "earlier": [s["answer"] for s in before], "answer": r["answer"],
                                    "retrieved": [s["article_id"] for s in r["sources"]],
                                    "total_ms": r["timings_ms"]["total_ms"]})
            print(day, "indexed", sent - 1, "answers", len(answers), flush=True)
    finally:
        stream.stop()

    random.Random(1).shuffle(answers)
    for i, a in enumerate(answers, 1):
        a["key"] = i
    for name, rows in (("ranks", ranks), ("answers", answers)):
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)

    table = []
    for day in sorted(days):
        for mode in MODES:
            g = [{"top1": r["rank"] == 1, "top5": r["rank"] > 0} for r in ranks
                 if r["day"] == day and r["mode"] == mode]
            if g:
                table.append({"day": day, "mode": mode, "n": len(g),
                              "top1": mean(g, "top1"), "top5": mean(g, "top5")})
    summary = {"finished": utc(), "llm": config.LLM_MODEL, "embed": config.EMBED_MODEL,
               "top_k": config.TOP_K, "recency_weight": RECENCY_WEIGHT,
               "half_life_h": config.RECENCY_HALF_LIFE_HOURS, "freeze_day": FREEZE_DAY,
               "articles": sent - 1, "retrieval_by_day": table}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    for r in table:
        print(r)


if __name__ == "__main__":
    main()
