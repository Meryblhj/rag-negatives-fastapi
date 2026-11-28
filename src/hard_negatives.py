"""Minage des hard negatives (tâches S1, S2 et S3).

Réutilise src.retrieval.Retriever (M2, déjà indexé) :
  - S1 mine_hard_negatives()    : top-k par question, positif retiré (ranking brut).
  - S2 positive_scores()        : score du positif, nécessaire pour la règle de seuil.
  - S2 filter_false_negatives() : écarte même section et score trop proche du positif.
  - S2 sample_for_manual_review() / count_true_false_negatives() : relecture à la
    main de 30 exemples et chiffre des vrais faux négatifs pour le rapport.
  - S3 build_hard_pairs()       : enchaîne S1+S2 sur pairs_train.jsonl (M4, Maryem)
    pour produire les lignes de pairs_train_hard.jsonl (contrat de données, page 6).

scripts/build_hard_pairs.py est le point d'entrée CLI : il attend pairs_train.jsonl
(jalon J3, pas encore livré) et ne fait rien en attendant -- voir ce script.
"""
import random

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


def positive_scores(retriever: Retriever, queries, positive_ids):
    """Score cosinus entre chaque question et son passage positif déjà indexé.

    Sert de référence pour la règle S2 "score presque égal à celui du positif" :
    un candidat dont le score s'en approche trop répond peut-être aussi à la
    question (faux négatif probable).
    """
    s = retriever.scores(queries)
    pos_index = {cid: j for j, cid in enumerate(retriever.ids)}
    return [float(s[i][pos_index[pid]]) for i, pid in enumerate(positive_ids)]


def filter_false_negatives(cand_ids, cand_scores, positive_ids, pos_scores, chunks_by_id,
                            score_margin: float = 0.05, exclude_same_page: bool = True,
                            exclude_duplicate_text: bool = True):
    """Tâche S2 : écarte les candidats probablement faux négatifs.

    Règle "page"      : écarte un candidat de la MÊME PAGE que le positif. D'après
    la relecture manuelle de Maryem (M4, 30 paires), seules 70 % sont correctes à
    cause des chunks voisins -- une page entière traite souvent le même sujet,
    pas seulement sa section.
    Règle "duplicate" : écarte un candidat dont le texte est identique à celui du
    positif (chunks dupliqués ailleurs dans le corpus, voir docs/quality_report.json).
    Règle "score"     : écarte un candidat dont le score est à moins de `score_margin`
    de celui du positif -- presque aussi pertinent que le "bon" passage.

    cand_ids/cand_scores/positive_ids/pos_scores : listes parallèles, une entrée
    par requête (sorties de mine_hard_negatives() et positive_scores()).
    chunks_by_id : dict chunk_id -> chunk (pour lire page/text ; voir load_chunks()).

    Renvoie (filtered_ids, filtered_scores, dropped) où `dropped` compte, par règle,
    combien de candidats ont été écartés (chiffres à citer dans le rapport).
    """
    filtered_ids, filtered_scores = [], []
    dropped = {"same_page": 0, "duplicate_text": 0, "score_margin": 0}
    for cids, cscores, pos_id, pos_score in zip(cand_ids, cand_scores, positive_ids, pos_scores):
        pos_chunk = chunks_by_id[pos_id]
        kept_ids, kept_scores = [], []
        for cid, score in zip(cids, cscores):
            cand_chunk = chunks_by_id[cid]
            if exclude_same_page and cand_chunk["page"] == pos_chunk["page"]:
                dropped["same_page"] += 1
                continue
            if exclude_duplicate_text and cand_chunk["text"] == pos_chunk["text"]:
                dropped["duplicate_text"] += 1
                continue
            if pos_score - score < score_margin:
                dropped["score_margin"] += 1
                continue
            kept_ids.append(cid)
            kept_scores.append(score)
        filtered_ids.append(kept_ids)
        filtered_scores.append(kept_scores)
    return filtered_ids, filtered_scores, dropped


def sample_for_manual_review(queries, positive_ids, cand_ids, chunks_by_id, n: int = 30, seed: int = 42):
    """Tire `n` triplets (question, positif, premier hard negative restant) pour la
    relecture manuelle S2 ("Relire 30 exemples à la main"). Chaque ligne est prête à
    annoter : remplir `is_false_negative` à True si le candidat répond lui aussi à la
    question. Utiliser ensuite count_true_false_negatives() sur les lignes annotées.
    """
    rows = [{"query": q, "positive_id": pos_id, "positive_text": chunks_by_id[pos_id]["text"],
             "candidate_id": cids[0], "candidate_text": chunks_by_id[cids[0]]["text"],
             "is_false_negative": None}
            for q, pos_id, cids in zip(queries, positive_ids, cand_ids) if cids]
    random.Random(seed).shuffle(rows)
    return rows[:n]


def count_true_false_negatives(reviewed_rows):
    """Une fois `sample_for_manual_review()` annoté à la main, compte les vrais faux
    négatifs : renvoie (nombre, total, taux) -- le chiffre attendu dans le rapport."""
    annotated = [r for r in reviewed_rows if r["is_false_negative"] is not None]
    if not annotated:
        raise ValueError("Aucune ligne annotée (is_false_negative est encore None partout)")
    n_true = sum(1 for r in annotated if r["is_false_negative"])
    return n_true, len(annotated), n_true / len(annotated)


def build_hard_pairs(pairs, chunks_by_id, retriever, top_k: int = 20, score_margin: float = 0.05,
                      exclude_same_page: bool = True, exclude_duplicate_text: bool = True,
                      on_empty: str = "skip"):
    """Tâche S3 : construit les lignes de pairs_train_hard.jsonl à partir du fichier
    figé de Maryem (jalon J3, M4) -- mêmes questions et mêmes positifs, avec un hard
    negative en plus (enchaîne S1 mine_hard_negatives() puis S2 filter_false_negatives()).

    pairs : lignes de pairs_train.jsonl (dicts avec au moins query, positive_id ;
            les autres champs, ex. pair_id/generator, sont conservés tels quels).
    chunks_by_id : dict chunk_id -> chunk (load_chunks()).
    retriever : Retriever déjà indexé -- sur les chunks TRAIN uniquement, jamais le
                test (règle d'or #2 du plan : le test est sacré).
    on_empty : "skip" ignore une paire sans candidat valide après filtrage (comptée
               dans stats), "raise" lève une erreur à la première rencontrée.

    Renvoie (hard_pairs, stats) : hard_pairs a les champs de `pairs` + hard_negative_id
    et hard_negative_text (contrat de données, page 6) ; stats résume les paires
    traitées/écartées (chiffres à citer dans le rapport, section S2/S3).
    """
    if on_empty not in ("skip", "raise"):
        raise ValueError("on_empty doit être 'skip' ou 'raise'")
    queries = [p["query"] for p in pairs]
    positive_ids = [p["positive_id"] for p in pairs]
    cand_ids, cand_scores = mine_hard_negatives(retriever, queries, positive_ids, top_k=top_k)
    pos_scores = positive_scores(retriever, queries, positive_ids)
    filt_ids, _, dropped = filter_false_negatives(
        cand_ids, cand_scores, positive_ids, pos_scores, chunks_by_id,
        score_margin=score_margin, exclude_same_page=exclude_same_page,
        exclude_duplicate_text=exclude_duplicate_text,
    )
    hard_pairs, n_without_candidate = [], 0
    for pair, ids_ in zip(pairs, filt_ids):
        if not ids_:
            n_without_candidate += 1
            if on_empty == "raise":
                raise ValueError(f"Aucun hard negative valide pour {pair.get('pair_id', pair['query'])!r}")
            continue
        hard_pairs.append({**pair, "hard_negative_id": ids_[0], "hard_negative_text": chunks_by_id[ids_[0]]["text"]})
    stats = {"n_pairs": len(pairs), "n_hard_pairs": len(hard_pairs),
              "n_without_candidate": n_without_candidate, **dropped}
    return hard_pairs, stats


def self_test():
    """Vérifie S1 et S2 sans charger de modèle ni de poids réels."""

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

        def scores(self, queries):
            return self._score_rows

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

    # --- S2 : positive_scores() lit directement la ligne/colonne du positif.
    pos_scores = positive_scores(retriever, queries=["q1", "q2"], positive_ids=["a", "c"])
    assert pos_scores == [0.9, 0.9]

    # --- S2 : filter_false_negatives() écarte même page, texte dupliqué, score trop proche.
    chunks_by_id = {
        "a": {"page": "p1", "text": "positif requête 1"},
        "b": {"page": "p1", "text": "voisin de a, même page : faux négatif probable"},
        "c": {"page": "p2", "text": "positif requête 2"},
        "d": {"page": "p3", "text": "vrai hard negative, autre sujet"},
        "e": {"page": "p4", "text": "positif requête 1"},  # doublon exact du texte de "a", autre page
    }
    cand_ids, cand_scores = mine_hard_negatives(retriever, ["q1"], ["a"], top_k=4)
    # candidats de q1 (positif a, score 0.9) : b(0.8) même page, c(0.7), d(0.6), e(0.5) doublon de a
    filt_ids, filt_scores, dropped = filter_false_negatives(
        cand_ids, cand_scores, ["a"], pos_scores[:1], chunks_by_id,
        score_margin=0.05, exclude_same_page=True, exclude_duplicate_text=True,
    )
    assert filt_ids == [["c", "d"]], filt_ids  # "b" (même page) et "e" (texte dupliqué) écartés
    assert dropped == {"same_page": 1, "duplicate_text": 1, "score_margin": 0}

    # Un seuil large écarte aussi les candidats encore trop proches du positif (0.9).
    filt_ids2, _, dropped2 = filter_false_negatives(
        cand_ids, cand_scores, ["a"], pos_scores[:1], chunks_by_id,
        score_margin=0.25, exclude_same_page=True, exclude_duplicate_text=True,
    )
    assert filt_ids2 == [["d"]], filt_ids2  # c(0.7) à moins de 0.25 de 0.9 ; d(0.6) passe
    assert dropped2 == {"same_page": 1, "duplicate_text": 1, "score_margin": 1}

    # --- S2 : échantillon de relecture manuelle + comptage des vrais faux négatifs.
    sample = sample_for_manual_review(["q1"], ["a"], filt_ids, chunks_by_id, n=30, seed=42)
    assert len(sample) == 1 and sample[0]["candidate_id"] == "c" and sample[0]["is_false_negative"] is None
    sample[0]["is_false_negative"] = False
    n_true, total, rate = count_true_false_negatives(sample)
    assert (n_true, total, rate) == (0, 1, 0.0)
    try:
        count_true_false_negatives([{"is_false_negative": None}])
    except ValueError:
        pass
    else:
        raise AssertionError("Échantillon non annoté accepté à tort")

    # --- S3 : build_hard_pairs() enchaîne S1+S2 et respecte le contrat de données.
    raw_pairs = [
        {"pair_id": "p1", "query": "q1", "positive_id": "a", "positive_text": chunks_by_id["a"]["text"],
         "generator": "gemini"},
        {"pair_id": "p2", "query": "q2", "positive_id": "c", "positive_text": chunks_by_id["c"]["text"],
         "generator": "gemini"},
    ]
    hard_pairs, stats = build_hard_pairs(raw_pairs, chunks_by_id, retriever, top_k=3, score_margin=0.05)
    assert len(hard_pairs) == 2
    assert hard_pairs[0]["hard_negative_id"] == "c" and hard_pairs[0]["pair_id"] == "p1"
    assert hard_pairs[0]["hard_negative_text"] == chunks_by_id["c"]["text"]
    assert hard_pairs[1]["positive_id"] == "c" and hard_pairs[1]["generator"] == "gemini"
    assert stats["n_pairs"] == 2 and stats["n_hard_pairs"] == 2 and stats["n_without_candidate"] == 0

    # Seuil si strict qu'aucun candidat ne survit -> "skip" compte, "raise" lève.
    starved, starved_stats = build_hard_pairs(raw_pairs, chunks_by_id, retriever, top_k=3,
                                               score_margin=10.0, on_empty="skip")
    assert starved == [] and starved_stats["n_without_candidate"] == 2
    try:
        build_hard_pairs(raw_pairs, chunks_by_id, retriever, top_k=3, score_margin=10.0, on_empty="raise")
    except ValueError:
        pass
    else:
        raise AssertionError("on_empty='raise' aurait dû lever une erreur")

    print("src/hard_negatives.py self-test: OK (S1 + S2 + S3 vérifiés)")


if __name__ == "__main__":
    self_test()
