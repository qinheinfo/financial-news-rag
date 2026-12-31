"""Draw the result figures into experiments/results/figures/ (needs: pip install matplotlib).

  python experiments/visualization/plot_results.py

Everything is read from the saved results, so run it again after the labels change.
Set HUMAN_CHECKED = True once human_check.csv is done, to drop the "pending" note.
"""

import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402

HUMAN_CHECKED = False

RESULTS = Path(__file__).resolve().parents[1] / "results"
REPLAY = RESULTS / "cng5-replay-20261230" / "run"      # real news
REPLAY_27 = RESULTS / "cng5-replay-27dec-20261231" / "run"   # same replay, answers added for 27 December
SYNTHETIC = RESULTS / "cng5-20261230" / "run"          # synthetic news: query modes, recency weight
STREAM = RESULTS / "cng5-stream-20261231" / "run"      # synthetic news: speed, duplicates, crash recovery
SEARCH = RESULTS / "search-methods-20261231"           # four search methods on the real news
FIGURES = RESULTS / "figures"

INK, MUTED, GRID = "#191919", "#666666", "#e3e3e1"
# One color per mode, the same in every figure
MODES = {"static": "#f47230", "streaming": "#257de0", "streaming_recency": "#00b894"}
LABELS = {  # judge label: (name, color, sign inside the square)
    "correct": ("Correct", "#0aac23", ""),
    "outdated": ("Outdated", "#fbb315", "!"),
    "wrong": ("Wrong", "#dc3c3d", "×"),
    "no_answer": ("No answer", "#d9d9d6", "–"),
}
JUDGE_NOTE = "Answers labelled by an LLM judge" + ("." if HUMAN_CHECKED else "; human check pending.")

plt.rcParams.update({
    "font.family": ["Noto Sans", "DejaVu Sans"], "font.size": 11, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.spines.left": False, "axes.grid": True, "axes.grid.axis": "y",
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True, "xtick.color": MUTED,
    "ytick.color": MUTED, "xtick.major.size": 0, "ytick.major.size": 0,
    "lines.linewidth": 2, "lines.solid_capstyle": "round", "legend.frameon": False,
})
DOT = {"marker": "o", "markersize": 8, "markeredgecolor": "white", "markeredgewidth": 1.5}


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def judged():
    return load(REPLAY / "judged.jsonl") + load(REPLAY_27 / "judged.jsonl")


def changed_scores():
    """{(mode, day): (correct, questions)} for changing questions whose answer is already in the news."""
    rows = [r for r in judged() if r["type"] == "changed" and r["expected"] != "not in the news"]
    scores = {}
    for mode in MODES:
        for day in sorted({r["day"] for r in rows}):
            labels = [r["label"] for r in rows if r["mode"] == mode and r["day"] == day]
            scores[mode, day] = labels.count("correct"), len(labels)
    return scores


def search_scores():
    """One row per search method: where the correct article lands, answers, time."""
    ranks, answers, times = (load(SEARCH / f"{n}.jsonl") for n in ("ranks", "judged", "times"))
    table = []
    for method in ("vector", "keyword", "hybrid", "hybrid_rerank"):
        rank = [r["rank"] for r in ranks if r["search"] == method]
        labels = [r["label"] for r in answers if r["search"] == method]
        table.append({
            "search": method, "checks": len(rank), "rank_1": sum(r == 1 for r in rank),
            "rank_2_to_5": sum(2 <= r <= 5 for r in rank), "rank_6_to_20": sum(r > 5 for r in rank),
            "not_in_top_20": rank.count(0), "questions_answered": len(labels),
            **{l: labels.count(l) for l in LABELS},
            "median_search_ms": round(median(t["total_ms"] for t in times if t["search"] == method), 1)})
    return table


def seconds(text):
    return datetime.fromisoformat(text).timestamp()


def finish(fig, name, title, subtitle, note, top=0.80, bottom=0.17):
    """Title, subtitle and source note at fixed distances from the edges, then save."""
    h = fig.get_figheight()
    fig.subplots_adjust(top=top, bottom=bottom)
    fig.text(0.03, 1 - 0.18 / h, title, fontsize=15, fontweight="bold", va="top")
    fig.text(0.03, 1 - 0.52 / h, subtitle, fontsize=11, color=MUTED, va="top")
    fig.text(0.03, 0.12 / h, note, fontsize=9, color=MUTED, va="bottom")
    fig.savefig(FIGURES / f"{name}.png", dpi=300, facecolor="white")
    plt.close(fig)
    print(f"{name}.png")


def answers_final_day():
    """Fig 1. One square per question."""
    rows = judged()
    last = max(r["day"] for r in rows)
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.7))
    fig.subplots_adjust(left=0.03, right=0.97, wspace=0.14)
    for ax, mode in zip(axes, ("no_rag", *MODES)):
        count = Counter(r["label"] for r in rows if r["day"] == last and r["mode"] == mode)
        total = sum(count.values())
        for i, label in enumerate(l for l in LABELS for _ in range(count[l])):
            _, color, sign = LABELS[label]
            x, y = i % 10, i // 10
            ax.add_patch(FancyBboxPatch((x + .12, y + .12), .76, .76, facecolor=color, linewidth=0,
                                        boxstyle="round,pad=0,rounding_size=0.14"))
            ax.text(x + .5, y + .52, sign, ha="center", va="center", fontsize=10, fontweight="bold",
                    color="white" if label == "wrong" else INK)
        ax.set(xlim=(0, 10), ylim=(total / 10, 0), aspect="equal")
        ax.axis("off")
        ax.set_title(f"{mode}\n", loc="left", fontsize=11.5, color=INK, pad=2)
        ax.text(0.1, -0.25, f"{count['correct']} of {total} correct", fontsize=11, color=MUTED)
    fig.legend(handles=[Patch(color=c, label=f"{s}  {n}" if s else n) for n, c, s in LABELS.values()],
               loc="lower left", bbox_to_anchor=(0.02, 0.08), ncol=4, handlelength=1, handleheight=1)
    finish(fig, "1_answers_final_day", "An index that stays up to date answers most questions",
           f"Answers on {datetime.fromisoformat(last):%-d %B}, one square per question",
           f"Real news, 500 articles. static stopped updating after 20 December. {JUDGE_NOTE}",
           top=0.72, bottom=0.2)


def changed_questions():
    """Fig 2. Slope chart of the questions whose answer changes."""
    scores = changed_scores()
    days = sorted({d for _, d in scores})
    x = [datetime.fromisoformat(d) for d in days]
    total = len({r["id"] for r in judged() if r["type"] == "changed"})
    values = {m: [100 * scores[m, d][0] / scores[m, d][1] for d in days] for m in MODES}
    fig, ax = plt.subplots(figsize=(8.5, 5))
    fig.subplots_adjust(left=0.09, right=0.96)
    for mode, y in values.items():
        ax.plot(x, y, color=MODES[mode], label=mode, clip_on=False, zorder=3, **DOT)
    for i, day in enumerate(x):
        for v in {values[m][i] for m in MODES}:
            under = any(0 < values[m][i] - v < 25 for m in MODES)      # another point just above
            ax.annotate(f"{v:.0f}%", (day, v), (0, -20 if under else 10), textcoords="offset points",
                        ha="center", fontweight="bold", zorder=5,
                        bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.5})
    ax.set(ylim=(0, 108), yticks=range(0, 101, 25), xticks=x)
    ax.set_xticklabels([f"{d:%-d %b}\n{scores['static', k][1]} of {total} questions" for d, k in zip(x, days)])
    ax.yaxis.set_major_formatter("{x:.0f}%")
    ax.margins(x=0.08)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=3, handlelength=1.6)
    finish(fig, "2_changed_questions", "Without updates, changing facts are soon out of reach",
           f"The same {total} questions, whose answers change over time, asked on four days",
           f"Share answered correctly, counting only questions the news could already answer that day. "
           f"static stopped updating\nafter 20 December. Small sample: one question is 7 to 9 points. {JUDGE_NOTE}",
           top=0.78, bottom=0.23)


def retrieval_by_day():
    """Fig 3. Share of questions with a correct article in the top 5."""
    hits = defaultdict(list)
    for r in load(REPLAY / "ranks.jsonl"):
        hits[r["mode"], r["day"]].append(r["rank"] > 0)
    days = sorted({d for _, d in hits})
    x = [datetime.fromisoformat(d) for d in days]
    y = {m: [100 * sum(hits[m, d]) / len(hits[m, d]) for d in days] for m in MODES}
    asked = [len(hits["static", d]) for d in days]
    frozen = datetime.fromisoformat(json.loads((REPLAY / "summary.json").read_text())["freeze_day"])

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.subplots_adjust(left=0.07, right=0.94)
    ax.fill_between(x, y["static"], y["streaming"], color=MODES["static"], alpha=0.10, linewidth=0)
    ax.axvline(frozen, color=MUTED, linewidth=1.5, linestyle=(0, (4, 3)), zorder=1)
    ax.text(frozen, 6, "static stops updating  ", color=MUTED, ha="right", va="center")
    for mode in ("streaming_recency", "streaming", "static"):
        ax.plot(x, y[mode], color=MODES[mode], label=mode, zorder=3, clip_on=False)
        ax.plot(x[-1], y[mode][-1], color=MODES[mode], zorder=4, clip_on=False, **DOT)
    ax.annotate(f"{y['static'][-1]:.0f}%", (x[-1], y["static"][-1]), (9, 0), textcoords="offset points",
                va="center", fontweight="bold")
    ax.annotate(f"{y['streaming'][-1]:.0f}%", (x[-1], y["streaming"][-1]), (9, -3),
                textcoords="offset points", va="center", fontweight="bold")
    ax.text(x[9], 62, "cost of not updating", ha="center", va="center", color=INK)
    ax.set(ylim=(0, 100), yticks=range(0, 101, 25), xticks=x[1::2])
    ax.yaxis.set_major_formatter("{x:.0f}%")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%-d Dec"))
    ax.margins(x=0.01)
    handles, names = ax.get_legend_handles_labels()
    order = [names.index(m) for m in MODES]
    ax.legend([handles[i] for i in order], [names[i] for i in order], loc="lower left",
              bbox_to_anchor=(-0.02, 1.0), ncol=3, handlelength=1.6)
    finish(fig, "3_retrieval_by_day", "Once updates stop, the right news is found less and less often",
           "Questions with a correct article among the top 5 results",
           f"Real news, checked at the end of each day. Questions with a known answer grow from "
           f"{asked[0]} to {asked[-1]}.", top=0.77, bottom=0.15)


def recency_weight():
    """Fig 4. The trade-off behind the recency weight."""
    sweep = json.loads((SYNTHETIC / "summary.json").read_text())["rag"]["recency_sweep"]
    series = {kind: {r["weight"]: 100 * r["hit1"] for r in sweep if r["type"] == kind}
              for kind in ("updated", "background")}
    safe = [w for w in series["updated"] if min(s[w] for s in series.values()) == 100]
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    fig.subplots_adjust(left=0.09, right=0.96)
    ax.axvspan(min(safe), max(safe), color="#efefef", linewidth=0, zorder=0)
    ax.text((min(safe) + max(safe)) / 2, 50, "both\n100%", ha="center", va="center", color=MUTED)
    for kind, color, width, name in (
            ("updated", "#ee7fac", 4.5, "Answer is in the newest article (16 questions)"),
            ("background", "#6a4ce2", 2, "Answer is only in an old article (8 questions)")):
        ax.plot(list(series[kind]), list(series[kind].values()), color=color, linewidth=width,
                label=name, clip_on=False, zorder=3, **DOT)
    for w, kind, dx, dy in ((0.0, "updated", 14, -14), (0.3, "background", 16, 8), (0.7, "updated", -4, -20)):
        v = series[kind][w]
        ax.annotate(f"{v:.3g}%", (w, v), (dx, dy), textcoords="offset points", ha="center", fontweight="bold")
    ax.set(ylim=(0, 100), yticks=range(0, 101, 25), xticks=list(series["updated"]),
           xlabel="Weight of recency in the score")
    ax.set_xticklabels([f"{w:g}" for w in series["updated"]])
    ax.yaxis.set_major_formatter("{x:.0f}%")
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=2, handlelength=1.6, fontsize=10,
              columnspacing=1.2)
    finish(fig, "4_recency_weight", "A little recency helps, too much hides older answers",
           "Correct article ranked first", "Synthetic news, retrieval only. The replay on real news uses 0.1.",
           top=0.76, bottom=0.2)


def arrivals(name):
    """Sorted send and index times of one synthetic run, in seconds from the first article."""
    rows = [r for r in load(STREAM / name / "index_latency.jsonl") if r["article_id"] != "warmup"]
    start = min(seconds(r["ingested_at"]) for r in rows)
    return (sorted(seconds(r["ingested_at"]) - start for r in rows),
            sorted(seconds(r["indexed_at"]) - start for r in rows))


def draw_backlog(ax, sent, indexed, end):
    """Cumulative sent and indexed articles; the area between them waits in Kafka."""
    times = sorted({0, end, *sent, *indexed})
    lines = []
    for events in (sent, indexed):
        i, line = 0, []
        for t in times:
            while i < len(events) and events[i] <= t:
                i += 1
            line.append(i)
        lines.append(line)
    ax.fill_between(times, lines[1], lines[0], step="post", color="#257de0", alpha=0.13, linewidth=0)
    ax.step(times, lines[0], where="post", color="#8a8a88", label="Sent to Kafka", zorder=3)
    ax.step(times, lines[1], where="post", color="#257de0", label="Indexed in Chroma", zorder=4)
    gap, at = max((s - d, t) for t, s, d in zip(times, *lines))
    return gap, at, lines


def backlog():
    """Fig 5. How the queue builds up and drains at two input rates."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True, sharex=True)
    fig.subplots_adjust(left=0.07, right=0.97, wspace=0.08)
    runs = {rate: arrivals(f"load-{rate}") for rate in (20, 80)}
    end = max(i[-1] for _, i in runs.values()) + 0.6
    for ax, (rate, (sent, indexed)) in zip(axes, runs.items()):
        gap, at, _ = draw_backlog(ax, sent, indexed, end)
        ax.set_title(f"{rate} articles per second", loc="left", fontsize=11.5)
        done = sum(t <= at for t in indexed)
        if gap > 200:      # room for the label inside the shaded area
            ax.annotate("", (at, done), (at, done + gap), arrowprops={"arrowstyle": "<->", "color": INK})
            ax.text(at + 0.35, done + gap - 32, f"up to {gap} waiting", va="center")
        else:
            ax.annotate(f"up to {gap} waiting", (at, done + gap), (at, done + 260), ha="center",
                        arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 1})
        ax.set_xlabel("Seconds since the first article")
    axes[0].set(ylim=(0, 1000), xlim=(0, end), xticks=range(0, 21, 5))
    axes[0].set_ylabel("Articles, cumulative")
    axes[0].legend(loc="upper left", handlelength=1.6)
    finish(fig, "5_backlog", "Above about 50 articles per second, news queues up in Kafka",
           "The shaded gap is news that has been sent but cannot be searched yet",
           "Synthetic news, sent for 12 seconds, one consumer, embedding on CPU. One run per rate.",
           top=0.77, bottom=0.2)


def recovery():
    """Fig 6. The consumer is killed and restarted."""
    result = json.loads((STREAM / "summary.json").read_text())["recovery"]
    sent, indexed = arrivals("recovery")
    resumed = indexed[result["indexed_before_kill"]]
    restarted = resumed - result["restart_to_first_index_s"]
    killed = restarted - result["downtime_before_restart_s"]
    end = indexed[-1] + 3
    fig, ax = plt.subplots(figsize=(10, 4.8))
    fig.subplots_adjust(left=0.08, right=0.97)
    draw_backlog(ax, sent, indexed, end)
    for t, text, align in ((killed, "killed ", "right"), (restarted, " restarted", "left"),
                           (resumed, "resumes ", "right")):
        ax.axvline(t, color=MUTED, linewidth=1.5, linestyle=(0, (4, 3)), zorder=1)
        ax.text(t, 428, text, ha=align, va="center", color=MUTED)
    ax.annotate("", (restarted, 280), (resumed, 280), arrowprops={"arrowstyle": "<->", "color": INK})
    ax.text((restarted + resumed) / 2, 292, f"{result['restart_to_first_index_s']:.0f} s until it reads again",
            ha="center", va="bottom", fontweight="bold")
    ax.text((restarted + resumed) / 2, 225, f"{len(sent) - result['indexed_before_kill']} articles wait safely in Kafka",
            ha="center", va="center", color=MUTED)
    ax.set(ylim=(0, 445), yticks=range(0, 401, 100), xlim=(0, end), xlabel="Seconds since the first article")
    ax.set_ylabel("Articles, cumulative")
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=2, handlelength=1.6)
    finish(fig, "6_crash_recovery",
           f"After a crash, all {result['documents_in_index']} articles arrive, but recovery is slow",
           "The consumer is killed while news keeps coming, then restarted",
           "Synthetic news, one run. The wait is probably Kafka's 45 s default session timeout.",
           top=0.77, bottom=0.2)


def search_methods():
    """Fig 7. Where each search method ranks the correct article, with answers and time beside it."""
    table = search_scores()
    names = {"vector": "Vector", "keyword": "Keyword", "hybrid": "Hybrid", "hybrid_rerank": "Hybrid + reranker"}
    parts = (("rank_1", "1st", "#0e3d7e", "white"), ("rank_2_to_5", "2nd to 5th", "#257de0", "white"),
             ("rank_6_to_20", "6th to 20th", "#84b9f3", INK), ("not_in_top_20", "Not in the top 20", "#d9d9d6", INK))
    fig, ax = plt.subplots(figsize=(10, 4.6))
    fig.subplots_adjust(left=0.17, right=0.75)
    for y, row in enumerate(table):
        left = 0
        for key, _, color, ink in parts:
            share = 100 * row[key] / row["checks"]
            ax.barh(y, share, left=left, height=0.56, color=color, edgecolor="white", linewidth=1.5, zorder=3)
            if key == "not_in_top_20":      # too narrow for a label inside
                ax.text(101, y, f"{share:.0f}%", ha="left", va="center", color=MUTED)
            else:
                ax.text(left + share / 2, y, f"{share:.0f}%", ha="center", va="center", color=ink, zorder=4)
            left += share
        ms = row["median_search_ms"]
        ax.text(113, y, f"{row['correct']} of {row['questions_answered']}", ha="center", va="center", fontweight="bold")
        ax.text(129, y, f"{ms / 1000:.1f} s" if ms >= 1000 else f"{ms / 1000:.2f} s", ha="center", va="center",
                fontweight="bold")
    ax.text(113, -0.62, "Correct\nanswers", ha="center", va="bottom", color=MUTED)
    ax.text(129, -0.62, "Search\ntime", ha="center", va="bottom", color=MUTED)
    ax.set(xlim=(0, 100), ylim=(3.5, -0.5), xticks=[], yticks=range(4))
    ax.set_yticklabels([names[r["search"]] for r in table], color=INK)
    ax.grid(False)
    ax.legend(handles=[Patch(color=c, label=n) for _, n, c, _ in parts], loc="lower left",
              bbox_to_anchor=(-0.01, 1.0), ncol=4, handlelength=1, handleheight=1, columnspacing=1.1, fontsize=10)
    finish(fig, "7_search_methods", "Reranking puts the right article first more often, but answers do not improve",
           "Position of the first correct article in the search results",
           f"Real news, 45 questions checked daily for 14 days ({table[0]['checks']} checks). Qwen reads the top 5. "
           f"Answers: 50 questions on 30 December.\nMedian search time on a laptop CPU. "
           f"Gains over Vector are within sampling error. Shares are rounded. {JUDGE_NOTE}", top=0.72, bottom=0.16)


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    for draw in (answers_final_day, changed_questions, retrieval_by_day, recency_weight, backlog, recovery,
                 search_methods):
        draw()
