# A3 Test Dataset Audit Report

- **Date:** 2026-12-11T20:54:56+00:00
- **Queries file:** `C:\Users\Lenovo\Desktop\M2-S1\prj\rag-negatives-fastapi\data\processed\test_queries.jsonl`
- **Overall Verdict:** **REVIEW**

## Section Statuses

| Check | Status | Key Metrics |
|---|---|---|
| A. Query Schema & IDs | **PASS** | 55/55 valid (>= 50: True) |
| B. Corpus & Split | **PASS** | 910 chunks (776 train / 134 test), 116/29 pages |
| C. Training Leakage | **REVIEW** | missing=0, exact=0, norm=0, pos_leaks=0, neg_leaks=0 |
| D. Known Concerns | **REVIEW** | 8 tracked items inspected |
| E. Diversity & Near-Dups | **REVIEW** | 54 distinct gold chunks, 20 pages, near-dup test pairs=0 |

**Diversity warning:** Page 'python/data_structures.txt' accounts for 20/55 (36.4%) questions.

## Known Candidate Concerns

- **q017**: Inspected fastapi/tutorial/encoder.txt (2 chunks) — *If encoder.txt covers JSONResponse + datetime directly, mark multi-gold or replace q017.*
- **q036**: Searched full corpus for use_cache=False — *Confirm non-test hits (e.g. advanced-dependencies) only mention use_cache=False tangentially.*
- **q041**: Checked python/exceptions.txt (16 chunks) for ('valueerror', 'indexerror', 'remove', 'pop') — *Confirm python/exceptions.txt does not answer list.remove/pop or dict.get().*
- **q054**: Checked python/exceptions.txt (16 chunks) for ('keyerror', 'dict.get', '.get(') — *Confirm python/exceptions.txt does not answer list.remove/pop or dict.get().*
- **q047**: Checked python/functions.txt (26 chunks) for unpacking/zip overlap — *Confirm python/functions.txt covers *args calls rather than zip(*matrix) transposition.*
- **q048**: Checked inline expression syntax under Python 3.15.0 — *Ensure no Python 3.15-only PEP 798 comprehension unpacking remains.*
- **q055**: Checked inline expression syntax under Python 3.15.0 — *Ensure no Python 3.15-only PEP 798 comprehension unpacking remains.*
- **q053**: Verified tuple dictionary-key wording in gold chunk — *Keep answer/evidence aligned with 'strings, numbers, or tuples (no mutable object directly or indirectly)'.*

## Training Near-Duplicate Candidates for Human Review

Threshold (`max(Jaccard, SequenceMatcher)`): `0.55` — 14 test queries have >= 1 close training match.

- **q002** (`max=0.554`, `pairs_raw:chunk_d2c2b72a33a2:full_question`): test=`How can I return an HTMLResponse object directly from a FastAPI endpoint while still documenting text/html in OpenAPI?` | train=`How can you stream a JSON lines response from a FastAPI endpoint using an asynchronous generator?`
- **q004** (`max=0.6032`, `pairs_raw:chunk_c2531a0a4733:how_to`): test=`How do I create a custom Response subclass in FastAPI using orjson for indented JSON output?` | train=`how to create a custom response class inheriting from StreamingResponse with a specific media type`
- **q005** (`max=0.5974`, `pairs_raw:chunk_45f07ef1f5a6:how_to`): test=`How to change the default response class globally for all routes in a FastAPI app or APIRouter?` | train=`how to require authentication for all routes in an APIRouter`
- **q012** (`max=0.6053`, `pairs_raw:chunk_5450e0d37812:how_to`): test=`How do I disable OpenTelemetry error logging for unhandled exceptions in FastAPI?` | train=`how do I import error classes for HTTP and WebSocket requests in FastAPI`
- **q013** (`max=0.5614`, `pairs_raw:chunk_8859555ab3ed:full_question`): test=`How can I exclude specific ASGI paths like /health from FastAPI OpenTelemetry instrumentation?` | train=`How can I hide a specific route from the generated OpenAPI documentation schema?`
- **q024** (`max=0.6194`, `pairs_raw:chunk_36a4fb175b7e:full_question`): test=`How do you mount a Strawberry GraphQL schema onto a FastAPI application?` | train=`How do you implement security scopes for specific endpoints in a FastAPI application?`
- **q029** (`max=0.5612`, `pairs_raw:chunk_aa339aa66bac:full_question`): test=`How do you receive a single scalar parameter like an int as a JSON body field instead of a query parameter?` | train=`Why does declaring multiple form parameters prevent the use of JSON body fields in FastAPI?`
- **q030** (`max=0.5789`, `pairs_raw:chunk_3209572e4f91:full_question`): test=`How can I nest a single Pydantic body model under its parameter name in the JSON payload?` | train=`Can I use Pydantic models to define cookie parameters in FastAPI?`
- **q033** (`max=0.5568`, `pairs_raw:chunk_17b69cc9f737:how_to`): test=`How does the Depends() shortcut work when using a Python class as a FastAPI dependency?` | train=`how do I ensure database sessions automatically close after yielding in a FastAPI dependency`
- **q035** (`max=0.5517`, `pairs_raw:chunk_af2f107f37e9:how_to`): test=`How can I reuse an Annotated dependency declaration across multiple FastAPI routes without duplicating Depends()?` | train=`how to share dependencies across multiple routes using APIRouter`
- **q036** (`max=0.5581`, `pairs_raw:chunk_2f685717dd4f:full_question`): test=`How do you force a FastAPI dependency to run every time instead of reusing its per-request cached value?` | train=`How do you inject settings as a dependency in FastAPI using lru_cache?`
- **q041** (`max=0.5591`, `pairs_raw:chunk_ac2f31da03a8:full_question`): test=`What is the difference between list.remove() and list.pop() in Python, and what error does each raise on failure?` | train=`What is the difference between syntax errors and execution exceptions in Python?`
- **q055** (`max=0.5749`, `pairs_raw:chunk_5ff81847e1e9:full_question`): test=`How do you merge multiple Python dictionaries into a new dictionary using unpacking?` | train=`How do you convert a Pydantic model into a dictionary containing its data in FastAPI?`
- **q057** (`max=0.5679`, `pairs_raw:chunk_8d280662d1e6:full_question`): test=`Why is it safer to create a new list rather than modifying a list while looping over it in Python?` | train=`How can I safely modify a dictionary while looping over its items?`

## Unresolved Limitations & J2 Freeze Prerequisites

- Text similarity does not rule out semantic equivalence; close matches require human review.
- At least 50 approved questions must remain after review, with >= 20 independently reviewed by a teammate before freezing J2.
- AI drafting assistance must remain documented in `docs/ai_usage.md`.
