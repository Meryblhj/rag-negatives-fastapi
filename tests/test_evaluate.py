"""Unit tests for src/evaluate.py using synthetic corpus and mocked embeddings."""
import csv
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import evaluate as ev
from src.retrieval import Retriever


class MockSentenceTransformer:
    """Deterministic toy encoder returning pre-configured vectors for queries/passages."""

    def __init__(self, mapping: dict[str, list[float]]):
        self.mapping = mapping
        self.max_seq_length = 128

    def encode(self, texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True):
        rows = []
        for t in texts:
            vec = np.array(self.mapping[t], dtype=np.float32)
            if normalize_embeddings:
                norm = np.linalg.norm(vec)
                if norm > 0:
                    vec = vec / norm
            rows.append(vec)
        return np.vstack(rows)


def _make_chunks(n: int = 15, split_cut: int = 10) -> list[dict]:
    return [
        {
            "chunk_id": f"chunk_{i:02d}",
            "page": f"p_{i}.txt",
            "section": "S",
            "text": f"doc_{i}",
            "split": "train" if i < split_cut else "test",
        }
        for i in range(n)
    ]


def test_ranks_metrics_and_full_corpus_mrr_beyond_10():
    chunks = _make_chunks(15)
    # 2D vectors oriented by angle so similarity drops monotonically from chunk_00 to chunk_14.
    mapping = {}
    for i, c in enumerate(chunks):
        angle = i * (math.pi / 32)
        mapping["passage: " + c["text"]] = [math.cos(angle), math.sin(angle)]
    # Query 1 aligns with chunk_00 -> rank 1.
    # Query 2 aligns best with chunk_14 (reverse angle), putting chunk_03 at rank 12 (> 10!).
    mapping["query: q1"] = [1.0, 0.0]
    angle_last = 14 * (math.pi / 32)
    mapping["query: q2"] = [math.cos(angle_last), math.sin(angle_last)]

    queries = [
        {"query_id": "q001", "query": "q1", "gold_chunk_id": "chunk_00", "annotator": "Ayoub"},
        {"query_id": "q002", "query": "q2", "gold_chunk_id": "chunk_03", "annotator": "Ayoub"},
    ]

    mock_model = MockSentenceTransformer(mapping)
    retriever = Retriever("e5-small", model=mock_model, cache=False)
    res = ev.evaluate_retriever(retriever, queries, chunks, max_seq_length=512)

    assert mock_model.max_seq_length == 512
    assert res["n_chunks"] == 15
    ranks = {r["query_id"]: r["rank"] for r in res["per_query"]}
    assert ranks["q001"] == 1
    assert ranks["q002"] == 12  # 14,13,12,11,10,9,8,7,6,5,4,3 -> chunk_03 is 12th!

    m = res["metrics"]
    assert math.isclose(m["Recall@1"], 0.5)
    assert math.isclose(m["Recall@5"], 0.5)
    assert math.isclose(m["Recall@10"], 0.5)
    # Full-corpus MRR must include 1/12 (would be 0 if truncated at k=10!).
    expected_mrr = (1.0 + 1.0 / 12.0) / 2.0
    assert math.isclose(m["MRR"], expected_mrr, rel_tol=1e-6)
    assert math.isclose(m["MRR@10"], 0.5, rel_tol=1e-6)
    assert math.isclose(m["nDCG@10"], 0.5, rel_tol=1e-6)


def test_deterministic_tie_handling():
    # Give chunks in reverse order with identical vectors to verify chunk_id tie-breaking.
    chunks = [
        {"chunk_id": "chunk_b", "page": "p1.txt", "section": "S", "text": "b", "split": "test"},
        {"chunk_id": "chunk_a", "page": "p2.txt", "section": "S", "text": "a", "split": "test"},
        {"chunk_id": "chunk_c", "page": "p3.txt", "section": "S", "text": "c", "split": "train"},
    ]
    mapping = {
        "passage: b": [1.0, 0.0],
        "passage: a": [1.0, 0.0],
        "passage: c": [0.0, 1.0],
        "query: q_tie": [1.0, 0.0],
    }
    queries = [{"query_id": "q1", "query": "q_tie", "gold_chunk_id": "chunk_b", "annotator": "Ayoub"}]
    retriever = Retriever("e5-small", model=MockSentenceTransformer(mapping), cache=False)
    res = ev.evaluate_retriever(retriever, queries, chunks)

    # chunk_a < chunk_b lexicographically on exact score tie -> chunk_a is rank 1, chunk_b is rank 2.
    row = res["per_query"][0]
    assert row["top5_chunk_ids"] == "chunk_a|chunk_b|chunk_c"
    assert row["rank"] == 2
    assert math.isclose(res["metrics"]["MRR"], 0.5)
    assert math.isclose(res["metrics"]["Recall@1"], 0.0)
    assert math.isclose(res["metrics"]["nDCG@10"], 1.0 / math.log2(3))


def test_missing_gold_chunk_raises():
    chunks = _make_chunks(5)
    mapping = {"passage: " + c["text"]: [1.0, 0.0] for c in chunks}
    mapping["query: q1"] = [1.0, 0.0]
    queries = [{"query_id": "q1", "query": "q1", "gold_chunk_id": "chunk_nonexistent", "annotator": "Ayoub"}]
    retriever = Retriever("e5-small", model=MockSentenceTransformer(mapping), cache=False)
    try:
        ev.evaluate_retriever(retriever, queries, chunks)
    except ValueError as exc:
        assert "Missing gold chunk IDs" in str(exc)
    else:
        raise AssertionError("Expected ValueError for nonexistent gold_chunk_id")


def test_empty_dataset_handling():
    chunks = _make_chunks(3)
    retriever = Retriever("e5-small", model=MockSentenceTransformer({}), cache=False)
    for q_arg, c_arg in [([], chunks), ([{"query_id": "q1", "query": "x", "gold_chunk_id": "chunk_00", "annotator": "A"}], [])]:
        try:
            ev.evaluate_retriever(retriever, q_arg, c_arg)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected ValueError for empty queries or chunks")


def test_csv_output_and_summary_consistency():
    chunks = _make_chunks(12)
    mapping = {}
    for i, c in enumerate(chunks):
        angle = i * (math.pi / 30)
        mapping["passage: " + c["text"]] = [math.cos(angle), math.sin(angle)]
    mapping["query: q1"] = [1.0, 0.0]
    mapping["query: q2"] = [math.cos(11 * math.pi / 30), math.sin(11 * math.pi / 30)]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        c_path = tmp / "chunks.jsonl"
        q_path = tmp / "test_queries.jsonl"
        cfg_path = tmp / "config.yaml"
        out_dir = tmp / "eval"

        c_path.write_text("\n".join(json.dumps(c) for c in chunks) + "\n", encoding="utf-8")
        queries = [
            {"query_id": "q001", "query": "q1", "gold_chunk_id": "chunk_00", "annotator": "Ayoub"},
            {"query_id": "q002", "query": "q2", "gold_chunk_id": "chunk_10", "annotator": "Ayoub"},
        ]
        q_path.write_text("\n".join(json.dumps(q) for q in queries) + "\n", encoding="utf-8")
        cfg_path.write_text(
            "model_name: intfloat/e5-small-v2\nmodel_key: e5-small\nmax_seq_length: 512\n"
            "batch_size: 32\nseed: 42\nchunks: " + str(c_path) + "\n",
            encoding="utf-8",
        )

        retriever = Retriever("e5-small", model=MockSentenceTransformer(mapping), cache=False)
        rec = ev.evaluate_model(
            label="baseline",
            queries_path=q_path,
            chunks_path=c_path,
            output_dir=out_dir,
            config_path=cfg_path,
            retriever=retriever,
        )

        csv_path = out_dir / "results_baseline.csv"
        assert csv_path.is_file()
        with csv_path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 2
        assert {"query_id", "rank", "top5_chunk_ids"} <= set(rows[0].keys())
        csv_ranks = [int(r["rank"]) for r in rows]
        assert csv_ranks == [1, 2]
        assert len(rows[0]["top5_chunk_ids"].split("|")) == 5

        # Metrics must agree exactly with per-query CSV ranks.
        assert math.isclose(rec["metrics"]["MRR"], sum(1.0 / r for r in csv_ranks) / len(csv_ranks))
        assert math.isclose(rec["metrics"]["Recall@1"], sum(r <= 1 for r in csv_ranks) / len(csv_ranks))
        assert (out_dir / "evaluation_summary.json").is_file()


def test_missing_checkpoint_path_raises_clear_error():
    assert ev.resolve_model_target("baseline", None, "intfloat/e5-small-v2") == "intfloat/e5-small-v2"
    assert ev.resolve_model_target("baseline", "intfloat/e5-small-v2", "intfloat/e5-small-v2") == "intfloat/e5-small-v2"
    assert ev.resolve_model_target("baseline", "BAAI/bge-small-en-v1.5", "intfloat/e5-small-v2") == "BAAI/bge-small-en-v1.5"
    try:
        ev.resolve_model_target("inbatch", "outputs/checkpoints/does_not_exist_model", "intfloat/e5-small-v2")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("Expected FileNotFoundError for missing local checkpoint")

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)