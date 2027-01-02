# Experiment results (synthetic articles)

| started | llm | embed | embed_on_cpu | top_k | recency_weight |
|---|---|---|---|---|---|
| 2026-12-30T15:42:34.766943+00:00 | qwen3:4b-instruct | nomic-embed-text | True | 5 | 0.3 |

## Query modes

| mode | type | n | hit1 | hit5 | mrr | answer_correct | answer_stale | mean_context_age_h | embed_ms_p50 | search_ms_p50 | llm_ms_p50 | total_ms_p50 | total_ms_p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| no_rag | updated | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None | 0.0 | 0.0 | 353.5 | 353.5 | 19915.0 |
| no_rag | background | 8 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None | 0.0 | 0.0 | 407.4 | 407.4 | 433.0 |
| static | updated | 16 | 0.0 | 0.0 | 0.0 | 0.0 | 1.0 | 59.9 | 23.0 | 50.8 | 207.3 | 286.7 | 790.0 |
| static | background | 8 | 1.0 | 1.0 | 1.0 | 1.0 | 0.0 | 63.4 | 28.1 | 46.5 | 197.0 | 279.9 | 608.5 |
| streaming | updated | 16 | 0.438 | 1.0 | 0.719 | 1.0 | 0.0 | 31.4 | 17.1 | 45.9 | 526.2 | 681.5 | 1143.7 |
| streaming | background | 8 | 1.0 | 1.0 | 1.0 | 1.0 | 0.0 | 63.4 | 50.4 | 49.4 | 212.3 | 309.4 | 435.1 |
| streaming_recency | updated | 16 | 1.0 | 1.0 | 1.0 | 1.0 | 0.0 | 2.2 | 40.7 | 47.5 | 220.5 | 305.1 | 711.2 |
| streaming_recency | background | 8 | 0.125 | 1.0 | 0.479 | 1.0 | 0.0 | 21.3 | 45.3 | 52.0 | 208.4 | 304.0 | 512.6 |

## Recency weight sweep (retrieval only)

| weight | type | hit1 | hit5 | mrr |
|---|---|---|---|---|
| 0.0 | updated | 0.438 | 1.0 | 0.719 |
| 0.0 | background | 1.0 | 1.0 | 1.0 |
| 0.05 | updated | 1.0 | 1.0 | 1.0 |
| 0.05 | background | 1.0 | 1.0 | 1.0 |
| 0.1 | updated | 1.0 | 1.0 | 1.0 |
| 0.1 | background | 1.0 | 1.0 | 1.0 |
| 0.2 | updated | 1.0 | 1.0 | 1.0 |
| 0.2 | background | 1.0 | 1.0 | 1.0 |
| 0.3 | updated | 1.0 | 1.0 | 1.0 |
| 0.3 | background | 0.125 | 1.0 | 0.479 |
| 0.5 | updated | 1.0 | 1.0 | 1.0 |
| 0.5 | background | 0.0 | 0.0 | 0.0 |
| 0.7 | updated | 0.688 | 0.875 | 0.736 |
| 0.7 | background | 0.0 | 0.0 | 0.0 |

## Input rate

| target_rate | articles | achieved_input_per_s | indexed_per_s | latency_p50_s | latency_p95_s | latency_max_s | mean_batch |
|---|---|---|---|---|---|---|---|
| 5 | 60 | 5.1 | 4.4 | 0.703 | 2.061 | 2.461 | 5.5 |
| 20 | 240 | 20.1 | 17.8 | 1.269 | 2.007 | 2.326 | 28.6 |
| 80 | 960 | 80.1 | 49.6 | 4.813 | 6.975 | 7.754 | 32 |
| burst | 1000 | 56067.1 | 50.2 | 10.726 | 18.224 | 19.899 | 31.8 |

## Duplicate delivery

| unique_articles | deliveries | flagged_redelivered | documents_in_index |
|---|---|---|---|
| 200 | 400 | 200 | 200 |

## Consumer crash recovery

| articles | indexed_before_kill | unique_indexed | documents_in_index | reprocessed | downtime_before_restart_s | restart_to_first_index_s | restart_to_caught_up_s |
|---|---|---|---|---|---|---|---|
| 400 | 160 | 400 | 400 | 0 | 2.0 | 43.3 | 48.2 |
