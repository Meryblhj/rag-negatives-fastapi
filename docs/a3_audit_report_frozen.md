# A3 Test Dataset Audit Report

- **Date:** 2026-12-11T20:47:51+00:00
- **Queries file:** `C:\Users\Lenovo\Desktop\M2-S1\prj\rag-negatives-fastapi\data\processed\test_queries.jsonl`
- **Overall Verdict:** **FAIL**

## Section Statuses

| Check | Status | Key Metrics |
|---|---|---|
| A. Query Schema & IDs | **FAIL** | 4/4 valid (>= 50: False) |
| B. Corpus & Split | **PASS** | 910 chunks (776 train / 134 test), 116/29 pages |
| C. Training Leakage | **REVIEW** | missing=0, exact=0, norm=0, pos_leaks=0, neg_leaks=0 |
| D. Known Concerns | **PASS** | 0 tracked items inspected |
| E. Diversity & Near-Dups | **REVIEW** | 4 distinct gold chunks, 1 pages, near-dup test pairs=0 |

**Diversity warning:** Page 'fastapi/advanced/custom-response.txt' accounts for 4/4 (100.0%) questions.

## Known Candidate Concerns


## Training Near-Duplicate Candidates for Human Review

Threshold (`max(Jaccard, SequenceMatcher)`): `0.55` — 3 test queries have >= 1 close training match.

- **q002** (`max=0.554`, `pairs_raw:chunk_d2c2b72a33a2:full_question`): test=`How can I return an HTMLResponse object directly from a FastAPI endpoint while still documenting text/html in OpenAPI?` | train=`How can you stream a JSON lines response from a FastAPI endpoint using an asynchronous generator?`
- **q004** (`max=0.6032`, `pairs_raw:chunk_c2531a0a4733:how_to`): test=`How do I create a custom Response subclass in FastAPI using orjson for indented JSON output?` | train=`how to create a custom response class inheriting from StreamingResponse with a specific media type`
- **q005** (`max=0.5974`, `pairs_raw:chunk_45f07ef1f5a6:how_to`): test=`How to change the default response class globally for all routes in a FastAPI app or APIRouter?` | train=`how to require authentication for all routes in an APIRouter`

## Unresolved Limitations & J2 Freeze Prerequisites

- Text similarity does not rule out semantic equivalence; close matches require human review.
- At least 50 approved questions must remain after review, with >= 20 independently reviewed by a teammate before freezing J2.
- AI drafting assistance must remain documented in `docs/ai_usage.md`.
