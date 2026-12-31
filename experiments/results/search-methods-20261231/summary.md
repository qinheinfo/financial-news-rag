# Experiment 9: four ways to search

Same 500 articles, 50 questions, prompt and model (Qwen3 4B); only the search differs. `streaming` mode, no recency weighting, 5 articles per question.

| Search | Correct article 1st | in top 5 | in top 20 | Correct answers, 30 Dec | Median search time |
|---|---|---|---|---|---|
| vector (baseline) | 343 / 456 (75%) | 426 (93%) | 447 | 45 / 50 | 0.13 s |
| keyword (BM25) | 326 (71%) | 404 (89%) | 438 | 43 / 50 | 0.01 s |
| hybrid (both, rank fusion) | 358 (79%) | 429 (94%) | 447 | 42 / 50 | 0.11 s |
| hybrid + reranker | 380 (83%) | 427 (94%) | 447 | 43 / 50 | 2.1 s |

456 checks = 45 answerable questions, checked at the end of each day once the news had an answer.

## Reading

- The reranker puts the correct article first more often (+8 points), mostly on stable questions (153 to 189 of 192). The top 5 hardly changes, and Qwen reads all five.
- No method gives more correct answers than the baseline. The reranker fixed Q13 and Q33 and lost Q1, Q7, Q14 and Q19.
- In Q1 and Q14 it moved the newest article to 6th place: it scores relevance and does not know which article is newer.
- Q10 (Apple share price) and Q8 (Tesla this year) fail with every method.

## Limits

- Resampling the questions, 95% intervals against the baseline: reranker top 1 -2.6 to +20.3 points, top 5 -3.6 to +3.8. Not conclusive. Only keyword top 5 is clearly lower (-10.2 to -0.2).
- The same questions had been looked at before the methods were chosen, so this is not an independent test.
- The list of correct articles was built by an LLM. Labels are by the same LLM judge, with the method hidden (`judged.jsonl`), and not yet checked by a person. Borderline: keys 48, 104, 113.
- Baseline check: same articles as the earlier replay for 50 / 50 questions, same label for 50 / 50.
- Retrieval ran on a laptop (embedding and reranker on CPU), answers on cng5.
