"""Préparation des données d'entraînement (tâche K1, Kamal Lotfi).

Fonctions pures : aucun import de torch / sentence-transformers, donc testables
partout (voir tests/test_train_data.py). Elles garantissent la règle d'or n°1 :
in-batch et hard negatives utilisent exactement les mêmes paires, le même jeu de
validation et le même ordre ; seule la colonne « negative » change.
"""
import json
import random
from pathlib import Path


def read_jsonl(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in lines if l.strip()]


def select_pairs(mode, rows_inbatch, rows_hard, all_pairs=False):
    """Choisit les paires d'entraînement.

    - mode "hard"    : les paires de pairs_train_hard.jsonl (1 hard negative chacune).
    - mode "inbatch" : par défaut, seulement les paires qui existent AUSSI dans le
      fichier hard (même questions, mêmes positifs). pairs_train.jsonl en contient
      davantage (les paires sans hard negative valide ont été écartées côté hard) :
      sans ce filtre, les deux modèles ne verraient pas les mêmes données.
      all_pairs=True entraîne sur toutes les paires (ablation optionnelle, à
      présenter comme telle dans le rapport).
    """
    hard_by_id = {r["pair_id"]: r for r in rows_hard}
    if mode == "hard":
        rows = list(rows_hard)
    elif mode == "inbatch":
        rows = list(rows_inbatch) if all_pairs else [r for r in rows_inbatch if r["pair_id"] in hard_by_id]
    else:
        raise ValueError("mode doit être 'inbatch' ou 'hard'")
    for r in rows:   # même question, même positif dans les deux fichiers
        h = hard_by_id.get(r["pair_id"])
        if h is not None and (h["query"] != r["query"] or h["positive_id"] != r["positive_id"]):
            raise ValueError(f"Incohérence entre les deux fichiers de paires pour {r['pair_id']}")
    return sorted(rows, key=lambda r: r["pair_id"])


def check_no_leak(rows, chunks_by_id):
    """Règle d'or n°2 : aucun chunk TEST ne doit servir à l'entraînement (positif ou négatif)."""
    bad = []
    for r in rows:
        for field in ("positive_id", "hard_negative_id"):
            cid = r.get(field)
            if cid is None:
                continue
            if cid not in chunks_by_id:
                bad.append((r["pair_id"], field, "chunk inconnu"))
            elif chunks_by_id[cid]["split"] != "train":
                bad.append((r["pair_id"], field, f"split={chunks_by_id[cid]['split']}"))
    if bad:
        raise ValueError(f"FUITE ou incohérence : {len(bad)} cas, ex. {bad[:3]}")


def split_dev(rows, chunks_by_id, reference_rows, dev_fraction, seed):
    """Met de côté un petit jeu de validation, séparé PAR PAGE (pas par paire).

    Les pages de validation sont choisies sur reference_rows (= les paires hard),
    avec la seed : le jeu de validation est donc identique pour in-batch et hard.
    Les pages sont tirées au hasard jusqu'à couvrir ~dev_fraction des paires.
    Renvoie (train_rows, dev_rows).
    """
    if dev_fraction <= 0:
        return list(rows), []
    page_of = lambda r: chunks_by_id[r["positive_id"]]["page"]
    count = {}
    for r in reference_rows:
        count[page_of(r)] = count.get(page_of(r), 0) + 1
    pages = sorted(count)
    random.Random(seed).shuffle(pages)
    target, dev_pages, total = dev_fraction * len(reference_rows), set(), 0
    for p in pages:
        if total >= target:
            break
        dev_pages.add(p)
        total += count[p]
    train = [r for r in rows if page_of(r) not in dev_pages]
    dev = [r for r in rows if page_of(r) in dev_pages]
    return train, dev


def longest_pairs(rows, chunks_by_id, n):
    """Les n paires les plus longues : test de mémoire GPU dans le pire cas (K2)."""
    def size(r):
        s = len(chunks_by_id[r["positive_id"]]["text"])
        if r.get("hard_negative_id"):
            s += len(chunks_by_id[r["hard_negative_id"]]["text"])
        return s
    return sorted(rows, key=size, reverse=True)[:n]


def to_columns(rows, chunks_by_id, query_prefix, passage_prefix, with_negative):
    """Colonnes texte pour le Trainer : anchor, positive, (negative).

    Les préfixes sont ajoutés ICI, une seule fois (jamais en plus via `prompts=`).
    Les textes viennent de chunks.jsonl (source de vérité), pas des copies des paires.
    """
    cols = {"anchor": [], "positive": []}
    if with_negative:
        cols["negative"] = []
    for r in rows:
        cols["anchor"].append(query_prefix + r["query"])
        cols["positive"].append(passage_prefix + chunks_by_id[r["positive_id"]]["text"])
        if with_negative:
            cols["negative"].append(passage_prefix + chunks_by_id[r["hard_negative_id"]]["text"])
    return cols


def build_ir_dev(dev_rows, chunks_by_id, query_prefix, passage_prefix):
    """Évaluateur de validation : questions dev -> tous les chunks TRAIN (jamais le test)."""
    queries = {r["pair_id"]: query_prefix + r["query"] for r in dev_rows}
    corpus = {cid: passage_prefix + c["text"] for cid, c in chunks_by_id.items() if c["split"] == "train"}
    relevant = {r["pair_id"]: {r["positive_id"]} for r in dev_rows}
    return queries, corpus, relevant
