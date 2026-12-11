#!/usr/bin/env python
"""Read-only A3 audit tool for validating test queries prior to J2 freeze.

Performs:
  A. Schema validation on test queries JSONL (exact line numbers on errors).
  B. Complete corpus chunk & page-level split verification on data/chunks.jsonl.
  C. Training leakage checks across pairs_raw.jsonl, pairs_train.jsonl, and
     pairs_train_hard.jsonl (missing files -> BLOCKED, never PASS).
  D. Corpus-backed inspection of known candidate concerns.
  E. Topic/page diversity and near-duplicate candidate checks.
  F. Terminal summary + JSON (outputs/reports/a3_audit_report.json) and
     Markdown (docs/a3_audit_report.md) reports.

Standard library only; never modifies chunks or training datasets.
"""
import argparse
import ast
from collections import Counter, defaultdict
import datetime
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_QUERY_FIELDS = ("query_id", "query", "gold_chunk_id", "annotator")
MIN_VALID_QUERIES = 50
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "if", "in", "into", "is", "it", "its", "of",
    "on", "or", "should", "such", "that", "the", "their", "them", "this",
    "to", "use", "using", "what", "when", "where", "which", "why", "with",
    "you", "your",
}


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+(?:[.\-][a-z0-9_]+)*", text.lower())


def norm_query(text: str) -> str:
    return " ".join(tokenize(text))


def content_tokens(text: str) -> set[str]:
    return {w for w in tokenize(text) if w not in STOPWORDS}


def text_similarity(a: str, b: str) -> dict[str, float]:
    na, nb = norm_query(a), norm_query(b)
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = content_tokens(a), content_tokens(b)
    jac = (len(ta & tb) / len(ta | tb)) if (ta and tb) else 0.0
    return {"jaccard": round(jac, 4), "seq_ratio": round(seq, 4), "max": round(max(jac, seq), 4)}


def load_jsonl_checked(path: Path) -> tuple[list[tuple[int, dict]], list[dict], bool]:
    if not path.is_file():
        return [], [], False
    records, malformed = [], []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            malformed.append({"line": lineno, "error": f"Invalid JSON: {exc.msg}"})
            continue
        if not isinstance(obj, dict):
            malformed.append({"line": lineno, "error": f"Expected JSON object, got {type(obj).__name__}"})
            continue
        records.append((lineno, obj))
    return records, malformed, True


def inspect_chunks(chunks_path: Path) -> dict:
    rows, malformed, exists = load_jsonl_checked(chunks_path)
    if not exists:
        return {"status": "BLOCKED", "exists": False, "path": str(chunks_path), "malformed": []}

    by_id: dict[str, dict] = {}
    duplicate_chunk_ids = []
    invalid_records = []
    split_counts = Counter()
    pages_by_split: dict[str, set[str]] = defaultdict(set)
    by_page: dict[str, list[dict]] = defaultdict(list)

    for lineno, obj in rows:
        cid = obj.get("chunk_id")
        page = obj.get("page")
        split = obj.get("split")
        text = obj.get("text")
        if (
            not isinstance(cid, str) or not cid.strip()
            or not isinstance(page, str) or not page.strip()
            or split not in {"train", "test"}
            or not isinstance(text, str) or not text.strip()
        ):
            invalid_records.append({"line": lineno, "chunk_id": cid})
            continue
        if cid in by_id:
            duplicate_chunk_ids.append({"line": lineno, "chunk_id": cid})
            continue
        by_id[cid] = obj
        split_counts[split] += 1
        pages_by_split[split].add(page)
        by_page[page].append(obj)

    shared_pages = sorted(pages_by_split["train"] & pages_by_split["test"])
    status = "PASS"
    if malformed or invalid_records or duplicate_chunk_ids or shared_pages:
        status = "FAIL"

    return {
        "status": status,
        "exists": True,
        "path": str(chunks_path),
        "total_chunks": len(by_id),
        "train_chunks": split_counts["train"],
        "test_chunks": split_counts["test"],
        "distinct_pages_train": len(pages_by_split["train"]),
        "distinct_pages_test": len(pages_by_split["test"]),
        "shared_pages_across_splits": shared_pages,
        "malformed_lines": malformed,
        "invalid_records": invalid_records,
        "duplicate_chunk_ids": duplicate_chunk_ids,
        "by_id": by_id,
        "by_page": by_page,
    }


def validate_queries(queries_path: Path, chunks_info: dict) -> dict:
    rows, malformed, exists = load_jsonl_checked(queries_path)
    if not exists:
        return {"status": "BLOCKED", "exists": False, "path": str(queries_path), "queries": []}

    by_id = chunks_info.get("by_id", {})
    chunks_ready = chunks_info.get("exists", False)

    missing_or_invalid_fields = []
    seen_qids: dict[str, int] = {}
    duplicate_query_ids = []
    seen_norms: dict[str, str] = {}
    duplicate_normalized_queries = []
    missing_gold_ids = []
    train_gold_ids = []
    valid_queries = []
    parsed_queries = []

    for lineno, obj in rows:
        bad = [
            f for f in REQUIRED_QUERY_FIELDS
            if f not in obj or not isinstance(obj[f], str) or not obj[f].strip()
        ]
        if bad:
            missing_or_invalid_fields.append({"line": lineno, "query_id": obj.get("query_id"), "bad_fields": bad})
            continue

        qid = obj["query_id"].strip()
        query = obj["query"].strip()
        gid = obj["gold_chunk_id"].strip()
        nq = norm_query(query)
        rec = {"line": lineno, **obj, "norm_query": nq}
        parsed_queries.append(rec)

        row_ok = True
        if qid in seen_qids:
            duplicate_query_ids.append({"query_id": qid, "first_line": seen_qids[qid], "duplicate_line": lineno})
            row_ok = False
        else:
            seen_qids[qid] = lineno

        if nq in seen_norms:
            duplicate_normalized_queries.append({"query_id": qid, "matches_query_id": seen_norms[nq], "line": lineno})
            row_ok = False
        else:
            seen_norms[nq] = qid

        if chunks_ready:
            chunk = by_id.get(gid)
            if chunk is None:
                missing_gold_ids.append({"query_id": qid, "gold_chunk_id": gid, "line": lineno})
                row_ok = False
            elif chunk["split"] != "test":
                train_gold_ids.append({
                    "query_id": qid,
                    "gold_chunk_id": gid,
                    "split": chunk["split"],
                    "page": chunk["page"],
                    "line": lineno,
                })
                row_ok = False

        if row_ok:
            valid_queries.append(rec)

    below_min = len(valid_queries) < MIN_VALID_QUERIES
    status = "PASS"
    if not chunks_ready:
        status = "BLOCKED"
    if (
        malformed
        or missing_or_invalid_fields
        or duplicate_query_ids
        or duplicate_normalized_queries
        or missing_gold_ids
        or train_gold_ids
        or below_min
    ):
        status = "FAIL"

    return {
        "status": status,
        "exists": True,
        "path": str(queries_path),
        "total_parsed_records": len(parsed_queries),
        "unique_query_ids": len(seen_qids),
        "unique_normalized_questions": len(seen_norms),
        "valid_candidate_count": len(valid_queries),
        "meets_min_50": not below_min,
        "malformed_lines": malformed,
        "missing_or_invalid_fields": missing_or_invalid_fields,
        "duplicate_query_ids": duplicate_query_ids,
        "duplicate_normalized_queries": duplicate_normalized_queries,
        "missing_gold_ids": missing_gold_ids,
        "train_gold_ids": train_gold_ids,
        "queries": parsed_queries,
    }


def extract_training_entries(name: str, path: Path) -> dict:
    rows, malformed, exists = load_jsonl_checked(path)
    if not exists:
        return {"name": name, "path": str(path), "exists": False, "status": "BLOCKED"}

    schema_keys = sorted({k for _, obj in rows for k in obj.keys()})
    entries = []
    schema_errors = []

    if name == "pairs_raw":
        # Append-only log: check both latest state per chunk_id and all raw chunk_ids.
        latest_by_chunk = {}
        all_chunk_refs = []
        for lineno, obj in rows:
            cid = obj.get("chunk_id")
            if not isinstance(cid, str) or not cid.strip():
                schema_errors.append({"line": lineno, "error": "Missing/invalid chunk_id"})
                continue
            all_chunk_refs.append((lineno, cid, obj.get("status")))
            latest_by_chunk[cid] = (lineno, obj)
            queries = obj.get("queries")
            if queries is not None and not isinstance(queries, list):
                schema_errors.append({"line": lineno, "error": "queries must be a list"})
        for lineno, obj in latest_by_chunk.values():
            cid = obj["chunk_id"]
            if obj.get("status") != "ok":
                continue
            for qobj in obj.get("queries", []):
                if isinstance(qobj, dict) and isinstance(qobj.get("query"), str) and qobj["query"].strip():
                    entries.append({
                        "source": name,
                        "line": lineno,
                        "id": f"{cid}:{qobj.get('style', '')}",
                        "query": qobj["query"].strip(),
                        "norm_query": norm_query(qobj["query"]),
                        "positive_id": cid,
                        "hard_negative_id": None,
                    })
        return {
            "name": name,
            "path": str(path),
            "exists": True,
            "status": "FAIL" if (malformed or schema_errors) else "PASS",
            "records": len(rows),
            "unique_chunks_latest": len(latest_by_chunk),
            "all_chunk_refs": all_chunk_refs,
            "schema_keys": schema_keys,
            "malformed_lines": malformed,
            "schema_errors": schema_errors,
            "entries": entries,
        }

    for lineno, obj in rows:
        q = obj.get("query")
        pos = obj.get("positive_id")
        neg = obj.get("hard_negative_id")
        pid = obj.get("pair_id", f"line_{lineno}")
        if not isinstance(q, str) or not q.strip() or not isinstance(pos, str) or not pos.strip():
            schema_errors.append({"line": lineno, "pair_id": pid, "error": "Missing/invalid query or positive_id"})
            continue
        if name == "pairs_train_hard" and (not isinstance(neg, str) or not neg.strip()):
            schema_errors.append({"line": lineno, "pair_id": pid, "error": "Missing/invalid hard_negative_id"})
            continue
        entries.append({
            "source": name,
            "line": lineno,
            "id": str(pid),
            "query": q.strip(),
            "norm_query": norm_query(q),
            "positive_id": pos,
            "hard_negative_id": neg if isinstance(neg, str) else None,
        })

    return {
        "name": name,
        "path": str(path),
        "exists": True,
        "status": "FAIL" if (malformed or schema_errors) else "PASS",
        "records": len(rows),
        "schema_keys": schema_keys,
        "malformed_lines": malformed,
        "schema_errors": schema_errors,
        "entries": entries,
    }


def check_training_leakage(
    queries: list[dict],
    chunks_info: dict,
    train_files: dict[str, Path],
    sim_threshold: float,
    top_matches: int,
) -> dict:
    datasets = {name: extract_training_entries(name, path) for name, path in train_files.items()}
    missing_datasets = [name for name, d in datasets.items() if not d["exists"]]
    malformed_datasets = [name for name, d in datasets.items() if d["exists"] and d["status"] == "FAIL"]

    by_id = chunks_info.get("by_id", {})
    chunks_ready = chunks_info.get("exists", False)

    test_positives_in_train = []
    test_hard_negatives_in_train = []
    invalid_train_chunk_refs = []
    exact_query_overlaps = []
    normalized_query_overlaps = []
    near_duplicate_review = []

    all_entries = []
    for name, ds in datasets.items():
        if not ds["exists"]:
            continue
        if name == "pairs_raw" and chunks_ready:
            seen_raw_leaks = set()
            for lineno, cid, st in ds.get("all_chunk_refs", []):
                ch = by_id.get(cid)
                if ch is None:
                    invalid_train_chunk_refs.append({"source": name, "line": lineno, "field": "chunk_id", "chunk_id": cid})
                elif ch["split"] != "train" and cid not in seen_raw_leaks:
                    seen_raw_leaks.add(cid)
                    test_positives_in_train.append({
                        "source": name, "line": lineno, "chunk_id": cid, "split": ch["split"], "page": ch["page"], "status": st,
                    })
        for e in ds.get("entries", []):
            all_entries.append(e)
            if chunks_ready and name != "pairs_raw":
                ch_pos = by_id.get(e["positive_id"])
                if ch_pos is None:
                    invalid_train_chunk_refs.append({"source": name, "line": e["line"], "field": "positive_id", "chunk_id": e["positive_id"]})
                elif ch_pos["split"] != "train":
                    test_positives_in_train.append({
                        "source": name, "line": e["line"], "pair_id": e["id"],
                        "chunk_id": e["positive_id"], "split": ch_pos["split"], "page": ch_pos["page"],
                    })
                if e["hard_negative_id"] is not None:
                    ch_neg = by_id.get(e["hard_negative_id"])
                    if ch_neg is None:
                        invalid_train_chunk_refs.append({"source": name, "line": e["line"], "field": "hard_negative_id", "chunk_id": e["hard_negative_id"]})
                    elif ch_neg["split"] != "train":
                        test_hard_negatives_in_train.append({
                            "source": name, "line": e["line"], "pair_id": e["id"],
                            "chunk_id": e["hard_negative_id"], "split": ch_neg["split"], "page": ch_neg["page"],
                        })

    # Query overlap checks (exact, normalized, and similarity review list).
    by_exact: dict[str, list[dict]] = defaultdict(list)
    by_norm: dict[str, list[dict]] = defaultdict(list)
    for e in all_entries:
        by_exact[e["query"]].append(e)
        by_norm[e["norm_query"]].append(e)

    for q in queries:
        if q["query"] in by_exact:
            for e in by_exact[q["query"]]:
                exact_query_overlaps.append({
                    "query_id": q["query_id"], "test_query": q["query"],
                    "source": e["source"], "train_id": e["id"], "train_query": e["query"],
                })
        if q["norm_query"] in by_norm:
            for e in by_norm[q["norm_query"]]:
                normalized_query_overlaps.append({
                    "query_id": q["query_id"], "test_query": q["query"],
                    "source": e["source"], "train_id": e["id"], "train_query": e["query"],
                })

        # Deduplicate identical normalized training queries when computing nearest matches.
        candidates = []
        seen_train_norms = set()
        for e in all_entries:
            if e["norm_query"] in seen_train_norms:
                continue
            seen_train_norms.add(e["norm_query"])
            sim = text_similarity(q["query"], e["query"])
            if sim["max"] >= sim_threshold and e["norm_query"] != q["norm_query"]:
                candidates.append({
                    "source": e["source"],
                    "train_id": e["id"],
                    "train_query": e["query"],
                    "positive_id": e["positive_id"],
                    **sim,
                })
        candidates.sort(key=lambda x: (-x["max"], -x["jaccard"]))
        if candidates:
            near_duplicate_review.append({
                "query_id": q["query_id"],
                "test_query": q["query"],
                "gold_chunk_id": q["gold_chunk_id"],
                "closest_training_matches": candidates[:top_matches],
            })

    has_leak_failure = bool(
        malformed_datasets
        or test_positives_in_train
        or test_hard_negatives_in_train
        or invalid_train_chunk_refs
        or exact_query_overlaps
        or normalized_query_overlaps
    )

    if missing_datasets:
        status = "FAIL" if has_leak_failure else "BLOCKED"
    elif has_leak_failure:
        status = "FAIL"
    elif not chunks_ready:
        status = "BLOCKED"
    elif near_duplicate_review:
        status = "REVIEW"
    else:
        status = "PASS"

    dataset_summaries = {
        name: {k: v for k, v in ds.items() if k not in {"entries", "all_chunk_refs"}}
        for name, ds in datasets.items()
    }
    return {
        "status": status,
        "missing_datasets": missing_datasets,
        "malformed_datasets": malformed_datasets,
        "dataset_summaries": dataset_summaries,
        "exact_query_overlaps": exact_query_overlaps,
        "normalized_query_overlaps": normalized_query_overlaps,
        "test_chunks_as_train_positives": test_positives_in_train,
        "test_chunks_as_hard_negatives": test_hard_negatives_in_train,
        "invalid_train_chunk_references": invalid_train_chunk_refs,
        "near_duplicate_review_threshold": sim_threshold,
        "near_duplicate_training_candidates": near_duplicate_review,
        "note": "Text similarity scores flag candidates for human review only; they do not prove or rule out semantic equivalence.",
    }


def _extract_inline_expressions(text: str) -> list[str]:
    return re.findall(r"(\[[^\]]+\]|\{[^}]+\})", text)


def audit_known_concerns(queries: list[dict], chunks_info: dict) -> dict:
    if not chunks_info.get("exists"):
        return {"status": "BLOCKED", "items": []}

    by_id = chunks_info["by_id"]
    by_page = chunks_info["by_page"]
    qmap = {q["query_id"]: q for q in queries}
    all_chunks = list(by_id.values())
    items = []

    def add(qid: str, finding: str, evidence: dict, recommendation: str):
        items.append({"query_id": qid, "present": qid in qmap, "finding": finding, "evidence": evidence, "recommendation": recommendation})

    # q001: response serialization overlap across chunks
    if "q001" in qmap:
        matches = [
            {"chunk_id": c["chunk_id"], "page": c["page"], "split": c["split"]}
            for c in all_chunks
            if "return a `response` directly" in c["text"].lower() or "won't be serialized with a model" in c["text"].lower()
        ]
        add("q001", "Checked response-serialization overlap across corpus", {"matching_chunks": matches},
            "Verify query targets additional status code (201/JSONResponse) rather than generic direct Response.")

    # q017: fastapi/tutorial/encoder.txt
    if "q017" in qmap:
        enc_chunks = by_page.get("fastapi/tutorial/encoder.txt", [])
        hits = [
            {"chunk_id": c["chunk_id"], "mentions_jsonresponse": "jsonresponse" in c["text"].lower(),
             "mentions_datetime": "datetime" in c["text"].lower()}
            for c in enc_chunks
        ]
        add("q017", f"Inspected fastapi/tutorial/encoder.txt ({len(enc_chunks)} chunks)",
            {"encoder_page_chunks": hits},
            "If encoder.txt covers JSONResponse + datetime directly, mark multi-gold or replace q017.")

    # q026: BackgroundTasks overlap on same page
    if "q026" in qmap:
        bt_chunks = [
            {"chunk_id": c["chunk_id"], "has_dependency_injection": "dependency injection" in c["text"].lower() or "depends(" in c["text"].lower()}
            for c in by_page.get("fastapi/tutorial/background-tasks.txt", [])
        ]
        add("q026", "Inspected fastapi/tutorial/background-tasks.txt for overlapping dependency-injection chunks",
            {"background_tasks_chunks": bt_chunks},
            "Review chunk_addbbcf1cc15 vs chunk_59a2efb726ff; narrow q026 or confirm primary gold.")

    # q036: use_cache=False across train corpus
    if "q036" in qmap:
        hits = [
            {"chunk_id": c["chunk_id"], "page": c["page"], "split": c["split"]}
            for c in all_chunks if "use_cache=false" in c["text"].lower()
        ]
        add("q036", "Searched full corpus for use_cache=False", {"matching_chunks": hits},
            "Confirm non-test hits (e.g. advanced-dependencies) only mention use_cache=False tangentially.")

    # q038: BaseUser / UserIn overlap in response-model.txt
    if "q038" in qmap:
        hits = [
            {"chunk_id": c["chunk_id"], "section": c["section"]}
            for c in by_page.get("fastapi/tutorial/response-model.txt", [])
            if "baseuser" in c["text"].lower() and "userin" in c["text"].lower()
        ]
        add("q038", "Inspected response-model.txt for BaseUser/UserIn overlap", {"matching_chunks": hits},
            "Both chunk_68e5fdc6d5ff and chunk_e4550741ba67 cover BaseUser/UserIn; disambiguate before J2.")

    # q041 & q054: python/exceptions.txt check
    exc_chunks = by_page.get("python/exceptions.txt", [])
    for qid, terms in (("q041", ("valueerror", "indexerror", "remove", "pop")), ("q054", ("keyerror", "dict.get", ".get("))):
        if qid in qmap:
            hits = [
                {"chunk_id": c["chunk_id"], "matched_terms": [t for t in terms if t in c["text"].lower()]}
                for c in exc_chunks if any(t in c["text"].lower() for t in terms)
            ]
            add(qid, f"Checked python/exceptions.txt ({len(exc_chunks)} chunks) for {terms}", {"hits": hits},
                "Confirm python/exceptions.txt does not answer list.remove/pop or dict.get().")

    # q047: python/functions.txt unpacking check
    if "q047" in qmap:
        fn_chunks = by_page.get("python/functions.txt", [])
        hits = [
            {"chunk_id": c["chunk_id"], "section": c["section"],
             "matched_terms": [t for t in ("zip", "matrix", "unpack", "*") if t in c["text"].lower()]}
            for c in fn_chunks if any(t in c["text"].lower() for t in ("zip", "matrix", "unpack"))
        ]
        add("q047", f"Checked python/functions.txt ({len(fn_chunks)} chunks) for unpacking/zip overlap", {"hits": hits},
            "Confirm python/functions.txt covers *args calls rather than zip(*matrix) transposition.")

    # q048 & q055: Python syntax check under local Python runtime
    for qid in ("q048", "q055"):
        if qid in qmap:
            exprs = _extract_inline_expressions(qmap[qid]["query"])
            syntax_checks = []
            for expr in exprs:
                try:
                    ast.parse(expr, mode="eval")
                    syntax_checks.append({"expr": expr, "valid_python_syntax": True})
                except SyntaxError as exc:
                    syntax_checks.append({"expr": expr, "valid_python_syntax": False, "error": exc.msg})
            add(qid, f"Checked inline expression syntax under Python {sys.version.split()[0]}",
                {"expressions": syntax_checks}, "Ensure no Python 3.15-only PEP 798 comprehension unpacking remains.")

    # q053: verify exact tuple dictionary-key wording in gold chunk
    if "q053" in qmap:
        ch = by_id.get(qmap["q053"]["gold_chunk_id"])
        txt = ch["text"] if ch else ""
        add("q053", "Verified tuple dictionary-key wording in gold chunk",
            {"contains_directly_or_indirectly": "directly or indirectly" in txt.lower(),
             "contains_immutable": "immutable" in txt.lower()},
            "Keep answer/evidence aligned with 'strings, numbers, or tuples (no mutable object directly or indirectly)'.")

    return {"status": "REVIEW" if items else "PASS", "items": items}


def classify_topic(page: str) -> str:
    if page == "python/data_structures.txt":
        return "Python Data Structures"
    if "opentelemetry" in page:
        return "Observability (OpenTelemetry)"
    if any(k in page for k in ("response", "additional-status-codes")):
        return "Responses & Serialization"
    if any(k in page for k in ("request-body-limits", "body-multiple-params")):
        return "Request Body & Limits"
    if "dependencies" in page:
        return "Dependency Injection"
    if "events" in page:
        return "Lifespan Events & Testing"
    if any(k in page for k in ("http-basic-auth", "cors")):
        return "Security & CORS"
    if "background-tasks" in page:
        return "Background Tasks"
    return "Tooling, Docs UI & Other"


def compute_diversity(queries: list[dict], chunks_info: dict) -> dict:
    by_id = chunks_info.get("by_id", {})
    pages = Counter()
    topics = Counter()
    gold_counts = Counter()

    for q in queries:
        gid = q["gold_chunk_id"]
        gold_counts[gid] += 1
        ch = by_id.get(gid)
        page = ch["page"] if ch else "UNKNOWN"
        pages[page] += 1
        topics[classify_topic(page)] += 1

    near_pairs = []
    for i in range(len(queries)):
        for j in range(i + 1, len(queries)):
            sim = text_similarity(queries[i]["query"], queries[j]["query"])
            if sim["max"] >= 0.65:
                near_pairs.append({
                    "q1": queries[i]["query_id"],
                    "q2": queries[j]["query_id"],
                    **sim,
                })

    shared_gold = {gid: cnt for gid, cnt in gold_counts.items() if cnt > 1}
    total = max(len(queries), 1)
    max_page, max_page_n = pages.most_common(1)[0] if pages else ("N/A", 0)
    imbalance_flagged = (max_page_n / total) > 0.25 if queries else False

    return {
        "status": "REVIEW" if (imbalance_flagged or near_pairs) else "PASS",
        "total_queries": len(queries),
        "distinct_gold_chunks": len(gold_counts),
        "shared_gold_chunks": shared_gold,
        "distinct_pages_covered": len(pages),
        "questions_per_page": dict(pages.most_common()),
        "questions_per_topic": dict(topics.most_common()),
        "near_duplicate_test_pairs": near_pairs,
        "imbalance_warning": (
            f"Page '{max_page}' accounts for {max_page_n}/{len(queries)} ({max_page_n / total:.1%}) questions."
            if imbalance_flagged else None
        ),
    }


def overall_status(statuses: list[str]) -> str:
    if "FAIL" in statuses:
        return "FAIL"
    if "BLOCKED" in statuses:
        return "BLOCKED"
    if "REVIEW" in statuses:
        return "REVIEW"
    return "PASS"


def render_markdown(report: dict) -> str:
    q = report["query_validation"]
    c = report["corpus_validation"]
    lk = report["leakage_validation"]
    div = report["diversity"]
    kc = report["known_concerns"]

    lines = [
        "# A3 Test Dataset Audit Report",
        "",
        f"- **Date:** {report['generated_at']}",
        f"- **Queries file:** `{q['path']}`",
        f"- **Overall Verdict:** **{report['overall_status']}**",
        "",
        "## Section Statuses",
        "",
        "| Check | Status | Key Metrics |",
        "|---|---|---|",
        f"| A. Query Schema & IDs | **{q['status']}** | {q.get('valid_candidate_count', 0)}/{q.get('total_parsed_records', 0)} valid (>= 50: {q.get('meets_min_50', False)}) |",
        f"| B. Corpus & Split | **{c['status']}** | {c.get('total_chunks', 0)} chunks ({c.get('train_chunks', 0)} train / {c.get('test_chunks', 0)} test), {c.get('distinct_pages_train', 0)}/{c.get('distinct_pages_test', 0)} pages |",
        f"| C. Training Leakage | **{lk['status']}** | missing={len(lk['missing_datasets'])}, exact={len(lk['exact_query_overlaps'])}, norm={len(lk['normalized_query_overlaps'])}, pos_leaks={len(lk['test_chunks_as_train_positives'])}, neg_leaks={len(lk['test_chunks_as_hard_negatives'])} |",
        f"| D. Known Concerns | **{kc['status']}** | {len(kc['items'])} tracked items inspected |",
        f"| E. Diversity & Near-Dups | **{div['status']}** | {div['distinct_gold_chunks']} distinct gold chunks, {div['distinct_pages_covered']} pages, near-dup test pairs={len(div['near_duplicate_test_pairs'])} |",
        "",
    ]

    if lk["missing_datasets"]:
        lines.append(f"**Blocked datasets:** {', '.join(lk['missing_datasets'])}")
        lines.append("")

    if div.get("imbalance_warning"):
        lines.append(f"**Diversity warning:** {div['imbalance_warning']}")
        lines.append("")

    lines.extend(["## Known Candidate Concerns", ""])
    for item in kc["items"]:
        lines.append(f"- **{item['query_id']}**: {item['finding']} — *{item['recommendation']}*")

    lines.extend([
        "",
        "## Training Near-Duplicate Candidates for Human Review",
        "",
        f"Threshold (`max(Jaccard, SequenceMatcher)`): `{lk['near_duplicate_review_threshold']}` — "
        f"{len(lk['near_duplicate_training_candidates'])} test queries have >= 1 close training match.",
        "",
    ])
    for m in lk["near_duplicate_training_candidates"][:20]:
        top = m["closest_training_matches"][0]
        lines.append(
            f"- **{m['query_id']}** (`max={top['max']}`, `{top['source']}:{top['train_id']}`): "
            f"test=`{m['test_query']}` | train=`{top['train_query']}`"
        )

    lines.extend([
        "",
        "## Unresolved Limitations & J2 Freeze Prerequisites",
        "",
        "- Text similarity does not rule out semantic equivalence; close matches require human review.",
        "- At least 50 approved questions must remain after review, with >= 20 independently reviewed by a teammate before freezing J2.",
        "- AI drafting assistance must remain documented in `docs/ai_usage.md`.",
        "",
    ])
    return "\n".join(lines)


def run_audit(
    queries_path: Path,
    chunks_path: Path,
    pairs_raw_path: Path,
    pairs_train_path: Path,
    pairs_hard_path: Path,
    sim_threshold: float = 0.55,
    top_matches: int = 3,
) -> dict:
    chunks_info = inspect_chunks(chunks_path)
    query_val = validate_queries(queries_path, chunks_info)
    queries = query_val.get("queries", [])

    leakage_val = check_training_leakage(
        queries,
        chunks_info,
        {"pairs_raw": pairs_raw_path, "pairs_train": pairs_train_path, "pairs_train_hard": pairs_hard_path},
        sim_threshold=sim_threshold,
        top_matches=top_matches,
    )
    concerns = audit_known_concerns(queries, chunks_info)
    diversity = compute_diversity(queries, chunks_info)

    verdict = overall_status([
        chunks_info["status"],
        query_val["status"],
        leakage_val["status"],
        concerns["status"],
        diversity["status"],
    ])

    # Strip large internal indices before serializing JSON.
    chunks_summary = {k: v for k, v in chunks_info.items() if k not in {"by_id", "by_page"}}
    query_summary = {k: v for k, v in query_val.items() if k != "queries"}

    return {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "overall_status": verdict,
        "corpus_validation": chunks_summary,
        "query_validation": query_summary,
        "leakage_validation": leakage_val,
        "known_concerns": concerns,
        "diversity": diversity,
    }


def write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--queries", type=Path, default=ROOT / "data" / "processed" / "test_queries_draft.jsonl")
    p.add_argument("--chunks", type=Path, default=ROOT / "data" / "chunks.jsonl")
    p.add_argument("--pairs-raw", type=Path, default=ROOT / "data" / "processed" / "pairs_raw.jsonl")
    p.add_argument("--pairs-train", type=Path, default=ROOT / "data" / "processed" / "pairs_train.jsonl")
    p.add_argument("--pairs-hard", type=Path, default=ROOT / "data" / "processed" / "pairs_train_hard.jsonl")
    p.add_argument("--json-out", type=Path, default=ROOT / "outputs" / "reports" / "a3_audit_report.json")
    p.add_argument("--md-out", type=Path, default=ROOT / "docs" / "a3_audit_report.md")
    p.add_argument("--sim-threshold", type=float, default=0.55)
    p.add_argument("--top-matches", type=int, default=3)
    p.add_argument("--no-write-reports", action="store_true")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    report = run_audit(
        queries_path=args.queries if args.queries.is_absolute() else ROOT / args.queries,
        chunks_path=args.chunks if args.chunks.is_absolute() else ROOT / args.chunks,
        pairs_raw_path=args.pairs_raw if args.pairs_raw.is_absolute() else ROOT / args.pairs_raw,
        pairs_train_path=args.pairs_train if args.pairs_train.is_absolute() else ROOT / args.pairs_train,
        pairs_hard_path=args.pairs_hard if args.pairs_hard.is_absolute() else ROOT / args.pairs_hard,
        sim_threshold=args.sim_threshold,
        top_matches=args.top_matches,
    )

    if not args.no_write_reports:
        json_out = args.json_out if args.json_out.is_absolute() else ROOT / args.json_out
        md_out = args.md_out if args.md_out.is_absolute() else ROOT / args.md_out
        write_text_atomic(json_out, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        write_text_atomic(md_out, render_markdown(report))

    print(f"=== A3 Audit Verdict: {report['overall_status']} ===")
    print(f"  Corpus  : {report['corpus_validation']['status']} "
          f"(total={report['corpus_validation'].get('total_chunks', 0)}, "
          f"train={report['corpus_validation'].get('train_chunks', 0)}, "
          f"test={report['corpus_validation'].get('test_chunks', 0)})")
    print(f"  Queries : {report['query_validation']['status']} "
          f"(valid={report['query_validation'].get('valid_candidate_count', 0)}/"
          f"{report['query_validation'].get('total_parsed_records', 0)})")
    print(f"  Leakage : {report['leakage_validation']['status']} "
          f"(missing={len(report['leakage_validation']['missing_datasets'])}, "
          f"exact={len(report['leakage_validation']['exact_query_overlaps'])}, "
          f"norm={len(report['leakage_validation']['normalized_query_overlaps'])}, "
          f"pos={len(report['leakage_validation']['test_chunks_as_train_positives'])}, "
          f"neg={len(report['leakage_validation']['test_chunks_as_hard_negatives'])}, "
          f"near={len(report['leakage_validation']['near_duplicate_training_candidates'])})")
    print(f"  Concerns: {report['known_concerns']['status']} ({len(report['known_concerns']['items'])} tracked)")
    print(f"  Divers. : {report['diversity']['status']} "
          f"(gold={report['diversity']['distinct_gold_chunks']}, "
          f"pages={report['diversity']['distinct_pages_covered']})")
    if not args.no_write_reports:
        print(f"Reports: {args.json_out} | {args.md_out}")

    return 1 if report["overall_status"] in {"FAIL", "BLOCKED"} else 0


if __name__ == "__main__":
    raise SystemExit(main())