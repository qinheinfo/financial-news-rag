# Replay with answers for 27 December

Added after the first results were known, so that Qwen answers 1, 4, 7 and 10 days after `static` stops.
Same articles, questions, models, settings and package versions as `cng5-replay-20261230`.
Difference: embedding ran on the GPU, because the server's CPU was overloaded.

Checks against the first run

- All 1368 retrieval ranks are identical.
- 24 December was answered again only as a check: 27 of 45 answers have the same text, and 1 of 45 changes
  between correct and not correct. These answers are not used in the results.

`run/judged.jsonl` holds the 45 labelled answers for 27 December (same rules, mode hidden).
They are not part of `human_check.csv`.
