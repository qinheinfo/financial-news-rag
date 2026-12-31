"""Write the summary tables to experiments/results/csv/.

  python experiments/visualization/export_csv.py
"""

import csv
import json
from collections import defaultdict

from plot_results import LABELS, MODES, REPLAY, RESULTS, STREAM, SYNTHETIC, changed_scores, judged, load, search_scores

OUT = RESULTS / "csv"


def write(name, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8-sig") as f:   # the BOM lets Excel read it as UTF-8
        table = csv.DictWriter(f, list(rows[0]))
        table.writeheader()
        table.writerows(rows)
    print(name, len(rows))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = judged()
    last = [r for r in rows if r["day"] == max(r["day"] for r in rows)]
    write("1_answers_final_day.csv", [
        {"mode": m, **{l: sum(r["mode"] == m and r["label"] == l for r in last) for l in LABELS},
         "total": sum(r["mode"] == m for r in last)} for m in ("no_rag", *MODES)])
    write("2_changed_questions_by_day.csv", [
        {"mode": m, "day": d, "questions_with_an_answer": n, "correct": c, "correct_percent": round(100 * c / n, 1)}
        for (m, d), (c, n) in changed_scores().items()])

    ranks = defaultdict(list)
    for r in load(REPLAY / "ranks.jsonl"):
        ranks[r["day"], r["mode"]].append(r["rank"])
    write("3_retrieval_by_day.csv", [
        {"day": d, "mode": m, "questions": len(v), "top1": sum(x == 1 for x in v), "top5": sum(x > 0 for x in v),
         "top5_percent": round(100 * sum(x > 0 for x in v) / len(v), 1)} for (d, m), v in sorted(ranks.items())])

    half, table = load(REPLAY / "half_life.jsonl"), []
    for h in (None, 24, 72, 168):
        for t in ("all", "changed", "stable", "noise"):
            g = [r for r in half if r["half_life"] == h and t in ("all", r["type"])]
            table.append({"half_life_h": h or "none", "type": t, "checks": len(g),
                          "top1": sum(r["rank"] == 1 for r in g), "top5": sum(r["rank"] > 0 for r in g),
                          "old_before_new": sum(r["stale_first"] for r in g)})
    write("4_half_life.csv", table)

    s = json.loads((SYNTHETIC / "summary.json").read_text())
    write("5_recency_weight_synthetic.csv", s["rag"]["recency_sweep"])
    stream = json.loads((STREAM / "summary.json").read_text())
    write("6_throughput_synthetic.csv", stream["load"])
    write("7_reliability_synthetic.csv", [{"test": t, "metric": k, "value": v}
                                          for t in ("dedup", "recovery") for k, v in stream[t].items()])
    write("8_query_modes_synthetic.csv", s["rag"]["modes"])
    write("9_search_methods.csv", search_scores())


if __name__ == "__main__":
    main()
