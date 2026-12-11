"""Synthetic unit tests for scripts/audit_test_dataset.py (stdlib only)."""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_test_dataset as aud


def _uniq_query(i: int) -> str:
    h = hashlib.sha256(f"test-q-{i}".encode("utf-8")).hexdigest()
    alpha = "bcdfghjklmnpqrst"
    w = "".join(alpha[int(ch, 16)] for ch in h[:24])
    return f"{w[:6]} {w[6:12]} {w[12:18]} {w[18:24]}"


def _write_jsonl(path: Path, rows):
    lines = [r if isinstance(r, str) else json.dumps(r, ensure_ascii=False) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _make_fixture(tmp: Path, n_test: int = 55):
    chunks = [
        {"chunk_id": f"tr_{i}", "page": f"fastapi/tr_{i % 5}.txt", "section": "S", "text": f"Train doc {i}", "split": "train"}
        for i in range(10)
    ] + [
        {"chunk_id": f"te_{i}", "page": f"fastapi/te_{i % 10}.txt", "section": "S", "text": f"Test doc {i}", "split": "test"}
        for i in range(n_test)
    ]
    queries = [
        {"query_id": f"t{i:03d}", "query": _uniq_query(i), "gold_chunk_id": f"te_{i}", "annotator": "Ayoub"}
        for i in range(n_test)
    ]
    raw = [
        {"chunk_id": "tr_0", "page": "fastapi/tr_0.txt", "status": "ok",
         "queries": [{"style": "how_to", "query": "how to explain alpha topic zero"}]}
    ]
    train = [
        {"pair_id": "p000001", "query": "how to explain alpha topic zero", "positive_id": "tr_0", "positive_text": "Train doc 0", "generator": "gemini"}
    ]
    hard = [
        {"pair_id": "p000001", "query": "how to explain alpha topic zero", "positive_id": "tr_0", "positive_text": "Train doc 0",
         "generator": "gemini", "hard_negative_id": "tr_1", "hard_negative_text": "Train doc 1"}
    ]

    p_chunks = tmp / "chunks.jsonl"
    p_queries = tmp / "queries.jsonl"
    p_raw = tmp / "pairs_raw.jsonl"
    p_train = tmp / "pairs_train.jsonl"
    p_hard = tmp / "pairs_hard.jsonl"

    _write_jsonl(p_chunks, chunks)
    _write_jsonl(p_queries, queries)
    _write_jsonl(p_raw, raw)
    _write_jsonl(p_train, train)
    _write_jsonl(p_hard, hard)
    return p_queries, p_chunks, p_raw, p_train, p_hard


def test_valid_separation():
    with tempfile.TemporaryDirectory() as td:
        paths = _make_fixture(Path(td))
        res = aud.run_audit(*paths)
        assert res["corpus_validation"]["status"] == "PASS"
        assert res["query_validation"]["status"] == "PASS"
        assert res["leakage_validation"]["status"] == "PASS"
        assert res["overall_status"] == "PASS", res


def test_nonexistent_gold_id():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        rows = [json.loads(l) for l in p_queries.read_text(encoding="utf-8").splitlines()]
        rows[0]["gold_chunk_id"] = "chunk_does_not_exist"
        _write_jsonl(p_queries, rows)
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["query_validation"]["status"] == "FAIL"
        assert len(res["query_validation"]["missing_gold_ids"]) == 1
        assert res["overall_status"] == "FAIL"


def test_train_chunk_as_gold_rejected():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        rows = [json.loads(l) for l in p_queries.read_text(encoding="utf-8").splitlines()]
        rows[0]["gold_chunk_id"] = "tr_0"
        _write_jsonl(p_queries, rows)
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["query_validation"]["status"] == "FAIL"
        assert len(res["query_validation"]["train_gold_ids"]) == 1


def test_duplicate_query_ids():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        rows = [json.loads(l) for l in p_queries.read_text(encoding="utf-8").splitlines()]
        rows[1]["query_id"] = rows[0]["query_id"]
        _write_jsonl(p_queries, rows)
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["query_validation"]["status"] == "FAIL"
        assert len(res["query_validation"]["duplicate_query_ids"]) == 1


def test_duplicate_questions():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        rows = [json.loads(l) for l in p_queries.read_text(encoding="utf-8").splitlines()]
        rows[1]["query"] = rows[0]["query"].upper()
        _write_jsonl(p_queries, rows)
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["query_validation"]["status"] == "FAIL"
        assert len(res["query_validation"]["duplicate_normalized_queries"]) == 1


def test_test_chunk_as_training_positive():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        _write_jsonl(p_train, [
            {"pair_id": "p1", "query": "unrelated question", "positive_id": "te_0", "positive_text": "Test doc 0", "generator": "gemini"}
        ])
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["leakage_validation"]["status"] == "FAIL"
        assert len(res["leakage_validation"]["test_chunks_as_train_positives"]) == 1


def test_test_chunk_as_hard_negative():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        _write_jsonl(p_hard, [
            {"pair_id": "p1", "query": "unrelated question", "positive_id": "tr_0", "positive_text": "Train doc 0",
             "generator": "gemini", "hard_negative_id": "te_2", "hard_negative_text": "Test doc 2"}
        ])
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["leakage_validation"]["status"] == "FAIL"
        assert len(res["leakage_validation"]["test_chunks_as_hard_negatives"]) == 1


def test_missing_training_dataset_is_blocked():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        p_hard.unlink()
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["leakage_validation"]["status"] == "BLOCKED"
        assert "pairs_train_hard" in res["leakage_validation"]["missing_datasets"]
        assert res["overall_status"] == "BLOCKED"


def test_malformed_jsonl_records():
    with tempfile.TemporaryDirectory() as td:
        p_queries, p_chunks, p_raw, p_train, p_hard = _make_fixture(Path(td))
        lines = p_queries.read_text(encoding="utf-8").splitlines()
        lines.insert(1, "{not valid json")
        _write_jsonl(p_queries, lines)
        res = aud.run_audit(p_queries, p_chunks, p_raw, p_train, p_hard)
        assert res["query_validation"]["status"] == "FAIL"
        assert res["query_validation"]["malformed_lines"][0]["line"] == 2


def test_below_50_valid_queries_fails():
    with tempfile.TemporaryDirectory() as td:
        paths = _make_fixture(Path(td), n_test=10)
        res = aud.run_audit(*paths)
        assert res["query_validation"]["status"] == "FAIL"
        assert not res["query_validation"]["meets_min_50"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)