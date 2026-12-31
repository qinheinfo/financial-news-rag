# Experiment results (synthetic articles)

| started | llm | embed | embed_on_cpu | top_k | recency_weight |
|---|---|---|---|---|---|
| 2026-12-31T14:14:26.942027+00:00 | qwen3:4b-instruct | nomic-embed-text | True | 5 | 0.3 |

## Input rate

| target_rate | articles | achieved_input_per_s | indexed_per_s | latency_p50_s | latency_p95_s | latency_max_s | mean_batch |
|---|---|---|---|---|---|---|---|
| 5 | 60 | 5.1 | 4.7 | 0.758 | 1.304 | 1.421 | 5.9 |
| 20 | 240 | 20.1 | 19.1 | 1.446 | 2.21 | 2.438 | 30.5 |
| 80 | 960 | 80.1 | 43.4 | 7.46 | 10.079 | 10.54 | 32 |
| burst | 1000 | 69377.8 | 55.2 | 8.764 | 16.419 | 18.104 | 31.8 |

## Duplicate delivery

| unique_articles | deliveries | flagged_redelivered | documents_in_index |
|---|---|---|---|
| 200 | 400 | 200 | 200 |

## Consumer crash recovery

| articles | indexed_before_kill | unique_indexed | documents_in_index | reprocessed | downtime_before_restart_s | restart_to_first_index_s | restart_to_caught_up_s |
|---|---|---|---|---|---|---|---|
| 400 | 96 | 400 | 400 | 0 | 2.0 | 43.4 | 48.9 |
