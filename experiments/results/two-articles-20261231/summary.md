# Two articles instead of five

50 questions, 30 December, Qwen3 4B on cng5 (GPU). Prompts reuse the rankings of the finished runs
(`experiments/fewer_articles.py`), cut to the first two articles. Labels: LLM judge, method hidden, rules in
`experiments/JUDGING.md`, not checked by a person.

| Method | Correct, 5 articles | Correct, 2 articles | Correct article among the first 2 |
|---|---|---|---|
| vector | 45 | 43 | 39 / 45 |
| vector + recency | 44 | 42 | 38 / 45 |
| hybrid + reranker | 43 | 43 | 40 / 45 |

- Neither recency nor reranking gives more correct answers than vector search with two articles.
- Whenever no correct article was among the two, the answer was not correct.
- Control: the 200 five-article prompts of the earlier run were answered again. 125 answers were identical. Labels were
  rechecked for vector and hybrid + reranker: one of 100 changed (question 19, reranker, no answer -> correct).
  Differences of one or two answers are therefore not meaningful.
