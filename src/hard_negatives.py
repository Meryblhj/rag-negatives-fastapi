"""Minage des hard negatives (tâche S1).

Réutilise src.retrieval.Retriever (M2, déjà indexé) : pour chaque question
d'entraînement, on cherche le top-k avec le modèle de base, on retire le bon
passage, et il reste les candidats les mieux classés — les hard negatives
candidats. Les règles pour écarter les faux négatifs (même section, score
trop proche du positif) sont la tâche S2, pas celle-ci : cette fonction ne
fait que le ranking brut.
"""
from src.retrieval import Retriever


def mine_hard_negatives(retriever: Retriever, queries, positive_ids, top_k: int = 20):
    """Pour chaque requête, renvoie les candidats hard negative bruts.

    queries      : liste de questions (sans préfixe ; Retriever l'ajoute).
    positive_ids : chunk_id du bon passage, un par requête (même longueur).
    top_k        : nombre de candidats hard negative renvoyés par question.

    Renvoie (candidate_ids, candidate_scores) : deux listes parallèles à
    `queries`, triées du plus proche au moins proche, positif exclu. Les
    candidats restants peuvent inclure de faux négatifs (S2 doit les filtrer
    avant la construction des paires en S3).
    """
    if len(queries) != len(positive_ids):
        raise ValueError("queries et positive_ids doivent avoir la même longueur")
    # +1 voisin cherché : le positif ressort souvent en tête et doit être retiré.
    ids, scores = retriever.search(queries, k=top_k + 1)
    out_ids, out_scores = [], []
    for cand_ids, cand_scores, pos in zip(ids, scores, positive_ids):
        kept = [(cid, s) for cid, s in zip(cand_ids, cand_scores) if cid != pos]
        out_ids.append([c for c, _ in kept][:top_k])
        out_scores.append([s for _, s in kept][:top_k])
    return out_ids, out_scores


def self_test():
    """Vérifie mine_hard_negatives() sans charger de modèle ni de poids réels."""

    class FakeRetriever:
        """Simule un Retriever déjà indexé sur un mini corpus synthétique."""

        def __init__(self, ids, score_rows):
            self.ids = ids
            self._score_rows = score_rows  # une ligne de scores par requête, même ordre que self.ids

        def search(self, queries, k=10):
            k = min(k, len(self.ids))
            out_ids, out_scores = [], []
            for row in self._score_rows:
                order = sorted(range(len(row)), key=lambda j: -row[j])[:k]
                out_ids.append([self.ids[j] for j in order])
                out_scores.append([row[j] for j in order])
            return out_ids, out_scores

    ids = ["a", "b", "c", "d", "e"]
    # Requête 1 : positif "a" en tête -> doit être retiré, "b" > "c" > ...
    # Requête 2 : positif "c" pas en tête -> "a" reste le mieux classé après retrait.
    scores = [
        [0.9, 0.8, 0.7, 0.6, 0.5],
        [0.95, 0.85, 0.9, 0.4, 0.3],
    ]
    retriever = FakeRetriever(ids, scores)
    cand_ids, cand_scores = mine_hard_negatives(
        retriever, queries=["q1", "q2"], positive_ids=["a", "c"], top_k=3
    )
    assert cand_ids[0] == ["b", "c", "d"], cand_ids[0]
    assert cand_ids[1] == ["a", "b", "d"], cand_ids[1]
    assert cand_scores[0] == [0.8, 0.7, 0.6]
    assert all(pos not in row for pos, row in zip(["a", "c"], cand_ids))

    # top_k plus grand que le nombre de candidats restants après retrait du positif.
    cand_ids2, cand_scores2 = mine_hard_negatives(
        retriever, queries=["q1"], positive_ids=["a"], top_k=10
    )
    assert cand_ids2[0] == ["b", "c", "d", "e"]
    assert len(cand_ids2[0]) == len(cand_scores2[0]) == 4

    try:
        mine_hard_negatives(retriever, queries=["q1", "q2"], positive_ids=["a"])
    except ValueError:
        pass
    else:
        raise AssertionError("Longueurs différentes acceptées à tort")

    print("src/hard_negatives.py self-test: OK (3 cas vérifiés)")


if __name__ == "__main__":
    self_test()
