"""Binary-relevance retrieval metrics, with one or several gold chunk IDs per query.

Strings remain supported for the original single-positive notebook. Multiple
positives must be a nonempty collection of IDs. Duplicate retrieved IDs and
mismatched query counts are rejected rather than producing misleading scores.
"""
import math


def _validated(ranked, gold, k=None):
    if k is not None and (isinstance(k, bool) or not isinstance(k, int) or k < 1):
        raise ValueError("k must be a positive integer")
    if not gold or len(ranked) != len(gold):
        raise ValueError("ranked and gold must have the same nonzero query count")
    rows = []
    for retrieved, relevant in zip(ranked, gold):
        if isinstance(retrieved, str):
            raise ValueError("Each ranking must be a sequence of chunk IDs")
        retrieved = list(retrieved)
        relevant = [relevant] if isinstance(relevant, str) else list(relevant)
        if not relevant or any(not isinstance(x, str) or not x for x in retrieved + relevant):
            raise ValueError("Gold and ranking IDs must be nonempty strings; gold cannot be empty")
        if len(retrieved) != len(set(retrieved)):
            raise ValueError("A ranking must not contain duplicate chunk IDs")
        rows.append((retrieved, set(relevant)))
    return rows


def recall_at_k(ranked, gold, k: int) -> float:
    rows = _validated(ranked, gold, k)
    return sum(len(set(r[:k]) & g) / len(g) for r, g in rows) / len(rows)


def mrr(ranked, gold, k=None) -> float:
    rows = _validated(ranked, gold, k)
    return sum(next((1.0 / (i + 1) for i, x in enumerate(r[:k]) if x in g), 0.0)
               for r, g in rows) / len(rows)


def mrr_at_k(ranked, gold, k: int) -> float:
    return mrr(ranked, gold, k)


def ndcg_at_k(ranked, gold, k: int) -> float:
    rows = _validated(ranked, gold, k)
    total = 0.0
    for r, g in rows:
        dcg = sum(1.0 / math.log2(i + 2) for i, x in enumerate(r[:k]) if x in g)
        ideal = sum(1.0 / math.log2(i + 2) for i in range(min(k, len(g))))
        total += dcg / ideal
    return total / len(rows)


def evaluate(ranked, gold, ks=(1, 5, 10)) -> dict:
    out = {f"Recall@{k}": recall_at_k(ranked, gold, k) for k in ks}
    out.update({f"MRR@{k}": mrr_at_k(ranked, gold, k) for k in ks})
    out.update({f"nDCG@{k}": ndcg_at_k(ranked, gold, k) for k in ks})
    # Keep the original notebook's keys for compatibility.
    out["MRR"] = mrr(ranked, gold)
    out["nDCG@10"] = ndcg_at_k(ranked, gold, 10)
    return out
