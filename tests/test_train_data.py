"""Tests de src/train_data.py (sans torch) : python -m pytest tests/ ou python tests/test_train_data.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import train_data as td

CH = {c["chunk_id"]: c for c in td.read_jsonl(ROOT / "data" / "chunks.jsonl")}
INB = td.read_jsonl(ROOT / "data" / "processed" / "pairs_train.jsonl")
HARD = td.read_jsonl(ROOT / "data" / "processed" / "pairs_train_hard.jsonl")
page = lambda r: CH[r["positive_id"]]["page"]


def test_same_pairs_both_modes():
    a, b = td.select_pairs("inbatch", INB, HARD), td.select_pairs("hard", INB, HARD)
    assert [r["pair_id"] for r in a] == [r["pair_id"] for r in b]
    assert [r["query"] for r in a] == [r["query"] for r in b]


def test_all_pairs_is_superset():
    assert len(td.select_pairs("inbatch", INB, HARD, all_pairs=True)) == len(INB) > len(HARD)


def test_no_leak_real_data():
    td.check_no_leak(td.select_pairs("hard", INB, HARD), CH)


def test_leak_is_detected():
    test_chunk = next(c for c in CH.values() if c["split"] == "test")
    bad = [dict(HARD[0], hard_negative_id=test_chunk["chunk_id"])]
    try:
        td.check_no_leak(bad, CH)
    except ValueError:
        return
    raise AssertionError("la fuite n'a pas été détectée")


def test_dev_split_identical_and_disjoint_by_page():
    ref = td.select_pairs("hard", INB, HARD)
    tr_h, dv_h = td.split_dev(ref, CH, ref, 0.08, 42)
    inb = td.select_pairs("inbatch", INB, HARD)
    tr_i, dv_i = td.split_dev(inb, CH, ref, 0.08, 42)
    assert [r["pair_id"] for r in dv_h] == [r["pair_id"] for r in dv_i]
    assert [r["pair_id"] for r in tr_h] == [r["pair_id"] for r in tr_i]
    assert {page(r) for r in tr_h}.isdisjoint({page(r) for r in dv_h})
    assert 0.04 < len(dv_h) / len(ref) < 0.20 and len(tr_h) + len(dv_h) == len(ref)


def test_columns_and_prefixes():
    rows = td.select_pairs("hard", INB, HARD)[:5]
    c = td.to_columns(rows, CH, "query: ", "passage: ", True)
    assert set(c) == {"anchor", "positive", "negative"}
    assert all(x.startswith("query: ") and not x.startswith("query: query:") for x in c["anchor"])
    assert all(x.startswith("passage: ") for x in c["positive"] + c["negative"])
    assert set(td.to_columns(rows, CH, "", "", False)) == {"anchor", "positive"}


def test_ir_dev_uses_train_chunks_only():
    ref = td.select_pairs("hard", INB, HARD)
    _, dev = td.split_dev(ref, CH, ref, 0.08, 42)
    q, corpus, rel = td.build_ir_dev(dev, CH, "query: ", "passage: ")
    assert len(corpus) == sum(c["split"] == "train" for c in CH.values())
    assert all(next(iter(v)) in corpus for v in rel.values()) and len(q) == len(dev)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK ", n)
