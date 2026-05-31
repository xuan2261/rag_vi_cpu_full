# Baseline RAG Accuracy Eval

- Generated report: `rag-accuracy-eval-260531-191213.md`
- Command: `.venv\Scripts\python.exe scripts\run_rag_accuracy_eval.py --mode retrieval --output-dir plans\260531-1826-rag-accuracy-evaluation-contextual-retrieval\reports`
- Cases: 22
- Answerable cases: 19
- Negative cases: 3
- Runtime errors: 0
- top1_source_hit: 1.0
- top3_source_hit: 1.0
- article_hit: 0.8421
- citation_valid: 0.8421
- must_contain_pass: 0.8421
- must_not_contain_pass: 0.6316
- not_found_pass: 1.0

Notes:
- Baseline generated with repo `.venv`, where `faiss` is available.
- Retrieval hit rates are calculated over answerable cases only; negative cases
  are tracked by `not_found_pass`.
