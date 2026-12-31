"""Run the streaming and RAG experiments on SYNTHETIC articles.

Kafka, Chroma and Ollama must already be running (see scripts/linux/).

  python experiments/run_experiments.py --out experiments/results/my-run
  python experiments/run_experiments.py --out experiments/results/my-run --only load dedup recovery

Part A  load:      throughput and pipeline latency at controlled input rates
        dedup:     every article delivered twice, index must not grow
        recovery:  consumer killed (SIGKILL) mid-stream and restarted, no loss allowed
Part B  rag:       the four query modes on labelled questions
        sweep:     retrieval quality against RECENCY_WEIGHT

Each experiment uses its own topic, consumer group and collection.
"""

import argparse
import json
import os
import random
import re
import signal
import statistics
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from confluent_kafka import Producer  # noqa: E402
from confluent_kafka.admin import AdminClient, NewTopic  # noqa: E402

from rag import config, ollama_client  # noqa: E402
from rag.rag_query import answer  # noqa: E402
from rag.retriever import MODES, retrieve  # noqa: E402
from rag.vector_store import get_client  # noqa: E402

RUN = datetime.now(timezone.utc).strftime("%m%d%H%M%S")
COMPANIES = [("TSLA", "Tesla"), ("AAPL", "Apple"), ("NVDA", "Nvidia"), ("MSFT", "Microsoft"),
             ("AMZN", "Amazon"), ("GOOGL", "Alphabet"), ("META", "Meta"), ("INTC", "Intel")]


def utc(hours_ago=0.0):
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def article(aid, ticker, headline, content, hours_ago=0.0):
    return {"article_id": aid, "ticker": ticker, "headline": headline, "content": content,
            "source": "Synthetic", "url": f"https://example.com/{aid}",
            "published_at": utc(hours_ago)}


def pct(values, p):
    values = sorted(values)
    return round(values[min(len(values) - 1, int(p * len(values)))], 3)


class Stream:
    """One isolated topic + collection + consumer process."""

    def __init__(self, name, out):
        self.name = f"exp-{name}-{RUN}"
        self.dir = out / name
        self.dir.mkdir(parents=True)
        self.env = {**os.environ, "KAFKA_TOPIC": self.name, "KAFKA_GROUP_ID": self.name,
                    "CHROMA_COLLECTION": self.name, "RAG_LOG_DIR": str(self.dir)}
        servers = {"bootstrap.servers": config.KAFKA_BOOTSTRAP_SERVERS, "broker.address.family": "v4"}
        admin = AdminClient(servers)  # must stay referenced until the futures resolve
        for future in admin.create_topics([NewTopic(self.name, 3, 1)]).values():
            future.result(30)
        self.producer = Producer(servers)
        self.errors = []
        self.proc = None

    def send(self, a):
        body = {**a, "ingested_at": utc()}
        self.producer.produce(self.name, key=a["ticker"], value=json.dumps(body).encode(),
                              callback=lambda e, m: self.errors.append(str(e)) if e else None)
        self.producer.poll(0)

    def flush(self):
        if self.producer.flush(30) or self.errors:
            raise RuntimeError(f"delivery failed: {self.errors[:3]}")

    def start(self):
        with open(self.dir / "consumer.out", "a") as f:
            self.proc = subprocess.Popen([sys.executable, "-u", "-m", "rag.consumer"],
                                         cwd=ROOT, env=self.env, stdout=f, stderr=f)

    def warm_up(self):
        """Wait until the consumer is assigned and the embedding model is loaded."""
        self.send(article("warmup", "WARM", "warm-up", "warm-up"))
        self.flush()
        self.wait(1)

    def records(self):
        path = self.dir / "index_latency.jsonl"
        text = path.read_text() if path.exists() else ""
        return [json.loads(x) for x in text[:text.rfind("\n") + 1].splitlines()]

    def wait(self, n, timeout=150, unique=False):
        end = time.time() + timeout
        while time.time() < end:
            r = self.records()
            if (len({x["article_id"] for x in r}) if unique else len(r)) >= n:
                return r
            if self.proc.poll() is not None:
                raise RuntimeError(f"consumer exited, see {self.dir}/consumer.out")
            time.sleep(0.2)
        raise TimeoutError(f"{self.name}: {len(self.records())} of {n} records")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
            try:
                self.proc.wait(20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()

    def count(self):
        return get_client().get_collection(self.name).count()


def load_articles(n, seed):
    rng = random.Random(seed)
    topics = ["quarterly revenue", "supply chain", "new product", "regulatory filing", "share buyback"]
    out = []
    for i in range(n):
        ticker, name = COMPANIES[i % len(COMPANIES)]
        t = rng.choice(topics)
        out.append(article(f"load:{seed}:{i}", ticker, f"{name} update {i} on {t}",
                           f"{name} published details about its {t}, with a change of "
                           f"{rng.uniform(-9, 9):.1f}% against the previous period. Analysts "
                           f"at firm {rng.randint(1, 99)} commented on the outlook."))
    return out


def ts(s):
    return datetime.fromisoformat(s).timestamp()


def send_at_rate(stream, articles, rate):
    start = time.perf_counter()
    for i, a in enumerate(articles):
        delay = start + i / rate - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        stream.send(a)
    stream.flush()
    return len(articles) / (time.perf_counter() - start)


def exp_load(out):
    results = []
    for rate in (5, 20, 80, None):
        n = 1000 if rate is None else rate * 12
        s = Stream(f"load-{rate or 'burst'}", out)
        try:
            s.start()
            s.warm_up()
            achieved = send_at_rate(s, load_articles(n, rate or 0), rate or 1e9)
            r = [x for x in s.wait(n + 1) if x["article_id"] != "warmup"]
        finally:
            s.stop()
        lat = [x["pipeline_latency_s"] for x in r]
        span = max(ts(x["indexed_at"]) for x in r) - min(ts(x["ingested_at"]) for x in r)
        results.append({"target_rate": rate or "burst", "articles": n,
                        "achieved_input_per_s": round(achieved, 1),
                        "indexed_per_s": round(n / span, 1),
                        "latency_p50_s": pct(lat, .5), "latency_p95_s": pct(lat, .95),
                        "latency_max_s": max(lat),
                        "mean_batch": round(statistics.mean(x["batch_size"] for x in r), 1)})
        print(results[-1], flush=True)
    return results


def exp_dedup(out):
    s = Stream("dedup", out)
    arts = load_articles(200, 7)
    try:
        s.start()
        s.warm_up()
        for expected in (201, 401):
            for a in arts:
                s.send(a)
            s.flush()
            r = s.wait(expected)
    finally:
        s.stop()
    return {"unique_articles": 200, "deliveries": len(r) - 1,
            "flagged_redelivered": sum(x["redelivered"] for x in r),
            "documents_in_index": s.count() - 1}


def exp_recovery(out):
    s = Stream("recovery", out)
    arts = load_articles(400, 11)
    try:
        s.start()
        s.warm_up()
        send_at_rate(s, arts[:200], 40)
        s.proc.kill()
        s.proc.wait()
        killed = time.time()
        before = len(s.records())
        send_at_rate(s, arts[200:], 100)     # arrives while no consumer is alive
        s.start()
        restarted = time.time()
        r = s.wait(401, unique=True)
    finally:
        s.stop()
    after = r[before:]
    return {"articles": 400, "indexed_before_kill": before - 1,
            "unique_indexed": len({x["article_id"] for x in r}) - 1,
            "documents_in_index": s.count() - 1,
            "reprocessed": len(r) - len({x["article_id"] for x in r}),
            "downtime_before_restart_s": round(restarted - killed, 1),
            "restart_to_first_index_s": round(min(ts(x["indexed_at"]) for x in after) - restarted, 1),
            "restart_to_caught_up_s": round(max(ts(x["indexed_at"]) for x in after) - restarted, 1)}


def rag_dataset():
    """updated: an old and a fresh article disagree, the fresh one is right.
    background: only an old article has the answer, so favouring recency can hurt."""
    rng = random.Random(42)
    values = iter(rng.sample(range(101, 999), 100))
    old, fresh, questions = [], [], []
    updated = [
        ("target", "Analysts set {c} price target at ${v}",
         "The consensus twelve-month price target for {c} stock is now ${v}.",
         "What is the latest consensus price target for {c} stock?"),
        ("orders", "{c} order backlog stands at {v} million dollars",
         "{c} said its order backlog is {v} million dollars.",
         "What is the current size of {c}'s order backlog?"),
    ]
    for t, c in COMPANIES:
        for kind, head, body, q in updated:
            o, f = next(values), next(values)
            oid, fid = f"rag:{t}:{kind}:old", f"rag:{t}:{kind}:fresh"
            old.append(article(oid, t, head.format(c=c, v=o), body.format(c=c, v=o), rng.uniform(48, 72)))
            fresh.append(article(fid, t, head.format(c=c, v=f), body.format(c=c, v=f), rng.uniform(.5, 6)))
            questions.append({"type": "updated", "question": q.format(c=c), "gold": fid,
                              "answer": str(f), "stale": str(o)})
        v = next(values)
        bid = f"rag:{t}:plant:old"
        old.append(article(bid, t, f"{c} to hire {v} engineers at new research site",
                           f"{c} plans to hire {v} engineers for a new research site.", rng.uniform(48, 72)))
        questions.append({"type": "background", "question": f"How many engineers does {c} plan to hire "
                          "for its new research site?", "gold": bid, "answer": str(v), "stale": None})
    return old, fresh, questions


def score(q, ids, text=None):
    row = {"hit1": ids[:1] == [q["gold"]], "hit5": q["gold"] in ids[:5],
           "rr": 1 / (ids.index(q["gold"]) + 1) if q["gold"] in ids else 0.0}
    if text is not None:
        nums = re.findall(r"\d+", text.replace(",", ""))
        row["correct"] = q["answer"] in nums
        row["stale_only"] = bool(q["stale"]) and q["stale"] in nums and q["answer"] not in nums
    return row


def mean(rows, key):
    return round(statistics.mean(float(r[key]) for r in rows), 3)


def exp_rag(out):
    s = Stream("rag", out)
    old, fresh, questions = rag_dataset()
    try:
        s.start()
        s.warm_up()
        for a in old:
            s.send(a)
        s.flush()
        s.wait(1 + len(old))
        time.sleep(0.5)
        snapshot = time.time()
        time.sleep(0.5)
        for a in fresh:
            s.send(a)
        s.flush()
        s.wait(1 + len(old) + len(fresh))
    finally:
        s.stop()

    config.CHROMA_COLLECTION = s.name
    config.QUERY_LOG = s.dir / "queries.jsonl"
    config.LOG_DIR = s.dir
    ollama_client.chat([{"role": "user", "content": "Say OK."}])  # load the model before timing

    rows = []
    for q in questions:
        for mode in MODES:
            r = answer(q["question"], mode, snapshot_ts=snapshot if mode == "static" else None)
            rows.append({"mode": mode, "type": q["type"], "question": q["question"],
                         "expected": q["answer"], "stale": q["stale"], "answer": r["answer"],
                         **score(q, [x["article_id"] for x in r["sources"]], r["answer"]),
                         "mean_age_h": r["freshness"]["mean_age_hours"], **r["timings_ms"]})
    with open(s.dir / "scored.jsonl", "w") as f:
        f.writelines(json.dumps(x) + "\n" for x in rows)

    table = []
    for mode in MODES:
        for kind in ("updated", "background"):
            g = [x for x in rows if x["mode"] == mode and x["type"] == kind]
            ages = [x["mean_age_h"] for x in g if x["mean_age_h"] is not None]
            table.append({"mode": mode, "type": kind, "n": len(g),
                          "hit1": mean(g, "hit1"), "hit5": mean(g, "hit5"), "mrr": mean(g, "rr"),
                          "answer_correct": mean(g, "correct"), "answer_stale": mean(g, "stale_only"),
                          "mean_context_age_h": round(statistics.mean(ages), 1) if ages else None,
                          "embed_ms_p50": pct([x["embed_ms"] for x in g], .5),
                          "search_ms_p50": pct([x["search_ms"] for x in g], .5),
                          "llm_ms_p50": pct([x["llm_ms"] for x in g], .5),
                          "total_ms_p50": pct([x["total_ms"] for x in g], .5),
                          "total_ms_p95": pct([x["total_ms"] for x in g], .95)})

    sweep, default = [], config.RECENCY_WEIGHT
    for w in (0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7):
        config.RECENCY_WEIGHT = w
        for kind in ("updated", "background"):
            g = [score(q, [h["article_id"] for h in
                           retrieve(q["question"], "streaming_recency", time.time())[0]])
                 for q in questions if q["type"] == kind]
            sweep.append({"weight": w, "type": kind, "hit1": mean(g, "hit1"),
                          "hit5": mean(g, "hit5"), "mrr": mean(g, "rr")})
    config.RECENCY_WEIGHT = default
    return {"modes": table, "recency_sweep": sweep}


def markdown(rows):
    keys = list(rows[0])
    lines = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    return "\n".join(lines + ["| " + " | ".join(str(r[k]) for k in keys) + " |" for r in rows])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True, help="new directory for the results")
    tests = {"rag": exp_rag, "load": exp_load, "dedup": exp_dedup, "recovery": exp_recovery}
    parser.add_argument("--only", nargs="+", choices=tests, default=list(tests))
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)

    result = {"started": utc(), "llm": config.LLM_MODEL, "embed": config.EMBED_MODEL,
              "embed_on_cpu": config.EMBED_ON_CPU, "top_k": config.TOP_K,
              "recency_weight": config.RECENCY_WEIGHT}
    for name, fn in tests.items():
        if name not in args.only:
            continue
        t = time.time()
        result[name] = fn(out)
        print(f"{name} done in {time.time() - t:.0f}s", flush=True)
        (out / "summary.json").write_text(json.dumps(result, indent=2))

    settings = {k: v for k, v in result.items() if not isinstance(v, (dict, list))}
    parts = ["# Experiment results (synthetic articles)", markdown([settings])]
    if "rag" in result:
        parts += ["## Query modes", markdown(result["rag"]["modes"]),
                  "## Recency weight sweep (retrieval only)", markdown(result["rag"]["recency_sweep"])]
    for name, title in (("load", "Input rate"), ("dedup", "Duplicate delivery"),
                        ("recovery", "Consumer crash recovery")):
        if name in result:
            rows = result[name]
            parts += [f"## {title}", markdown(rows if isinstance(rows, list) else [rows])]
    (out / "summary.md").write_text("\n\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
