# AGENTS.md — RAG technique & stratégies de négatifs

This file is the single source of truth for AI assistants working in this
repository. Read it before touching anything. When in doubt, the repository
itself is the source of truth — this file describes the intended architecture,
not a guarantee of the current state.

## Project

- Master ADIA, Université Ibnou Zohr, Deep Learning, Pr. Anass Garbaz.
- Dense semantic retrieval over Python + FastAPI documentation chunks.
- Compare 3 configurations under the SAME protocol:
  1. Baseline (pretrained `intfloat/e5-small-v2`, no fine-tuning).
  2. In-batch negatives fine-tuning.
  3. Hard negatives fine-tuning (mined with `e5-small`, `top_k=100`,
     `score_margin=0.015`, same-page and duplicate-text exclusions).

## Team / responsibilities

| Member | Responsibility |
|---|---|
| Wafa Lotfy | Corpus preparation (W1–W5) |
| Maryem Mahtaj | Training pairs + baseline retrieval |
| Kamal Lotfi | Shared training code + in-batch model |
| Soufiane Tidrarini | Hard negatives |
| Ayoub Touabi | Test dataset (A1–A6) + evaluation |

## Corpus data contract — `data/chunks.jsonl`

Each line: `chunk_id, page, section, text, split, code_fragments[]`.

- 910 chunks total: 776 train / 134 test.
- 145 retained pages: 116 train / 29 test.
- 152 cleaned documents; 7 exclusions (see `docs/audit_refactorisation.md`).
- Budgets: 300 words / 480 tokens including the E5 `passage: ` prefix.
- Deterministic `chunk_id = "chunk_" + sha256("page:index")[:12]`.
- Seed 42, target 20 % of pages in test; whole duplicate families stay
  together. Reviewed page assignments are preserved from
  `docs/chunking_report.json` on re-run.
- SHA-256 of the frozen corpus is tracked in `docs/quality_report.json`.
  Changing the JSONL changes positions; freeze JSONL + reports + annotations
  together before any experiment.

## Test query contract — `data/processed/test_queries.jsonl`

The PDF contract is strict:

```json
{"query_id": "q001", "query": "…English question…", "gold_chunk_id": "chunk_…", "annotator": "Ayoub"}