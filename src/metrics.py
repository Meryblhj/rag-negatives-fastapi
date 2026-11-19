"""Métriques de retrieval : Recall@k, MRR, nDCG@k (un seul passage pertinent par requête)."""
import math
from typing import List


def recall_at_k(ranked: List[List[str]], gold: List[str], k: int) -> float:
    return sum(g in r[:k] for r, g in zip(ranked, gold)) / len(gold)


def mrr(ranked: List[List[str]], gold: List[str]) -> float:
    total = 0.0
    for r, g in zip(ranked, gold):
        if g in r:
            total += 1.0 / (r.index(g) + 1)
    return total / len(gold)


def ndcg_at_k(ranked: List[List[str]], gold: List[str], k: int) -> float:
    total = 0.0
    for r, g in zip(ranked, gold):
        if g in r[:k]:
            total += 1.0 / math.log2(r.index(g) + 2)
    return total / len(gold)


def evaluate(ranked, gold, ks=(1, 5, 10)) -> dict:
    out = {f"Recall@{k}": recall_at_k(ranked, gold, k) for k in ks}
    out["MRR"] = mrr(ranked, gold)
    out["nDCG@10"] = ndcg_at_k(ranked, gold, 10)
    return out
