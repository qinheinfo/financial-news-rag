# 14-day replay on real news (500 articles, 50 questions)

Setup: Qwen3 4B instruct on an A100, nomic-embed-text on CPU, top 5 articles, 17 to 30 December 2026.
`static` is frozen after 20 December. `streaming_recency` uses weight 0.1, chosen beforehand on synthetic data.
Judge: an LLM, blind to the mode, rules in `experiments/JUDGING.md`. Some of the labels were also checked by hand (`run/human_check.csv`).

## Answers on 30 December (50 questions)

| mode | correct | outdated | wrong | no answer |
|---|---|---|---|---|
| no_rag | 4 | 1 | 7 | 38 |
| static | 15 | 8 | 1 | 26 |
| streaming | 45 | 3 | 1 | 1 |
| streaming_recency | 44 | 4 | 1 | 1 |

## Correct by question type, 30 December

| mode | changed (15) | stable (20) | noise (10) | not in the news (5) |
|---|---|---|---|---|
| no_rag | 0 | 0 | 0 | 4 |
| static | 0 | 7 | 3 | 5 |
| streaming | 11 | 19 | 10 | 5 |
| streaming_recency | 11 | 19 | 9 | 5 |

## Changing questions over time

The same 15 questions were asked on four days. Correct answers / questions whose answer was already in
the news that day, so the total of 55 counts question-days, not different questions.
27 December was added on 31 December to space the days evenly (see `../cng5-replay-27dec-20261231/summary.md`).

| mode | 21 Dec | 24 Dec | 27 Dec | 30 Dec | total |
|---|---|---|---|---|---|
| static | 6/11 | 1/14 | 1/15 | 0/15 | 8/55 |
| streaming | 9/11 | 8/14 | 11/15 | 11/15 | 39/55 |
| streaming_recency | 11/11 | 9/14 | 10/15 | 11/15 | 41/55 |

Four questions on 21 December and one on 24 December had no answer in the news yet and are left out:
there, "not available" counts as correct, which made the early days look easier.

## Limits

- One run, 50 questions, three companies, two weeks. Small differences between the streaming modes are noise.
- Questions, expected answers and labels all come from an LLM; questions were written from articles in the index.
- "$343" for question 10 is labelled outdated although it is within the $2 tolerance, because the answer
  relies on an older report. Counting it as correct adds one to both streaming modes.
- Answers without news are easy to recognise, so judging `no_rag` was not truly blind.
