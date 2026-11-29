"""Construit pairs_train_hard.jsonl (tâche S3) à partir de pairs_train.jsonl (M4, Maryem).

Enchaîne S1 (mine_hard_negatives) et S2 (filter_false_negatives) de src/hard_negatives.py
sur chaque paire figée : même question, même positif, un hard negative en plus. Écrit
aussi un échantillon de 30 lignes à relire à la main (règle S2) dans
docs/hard_negatives_review_sample.jsonl.

En attendant le jalon J3 (pairs_train.jsonl pas encore livré), ce script affiche un
message et ne fait rien -- squelette prêt à tourner tel quel dès que le fichier existe.

Usage (depuis la racine du dépôt, venv activé) :
    python scripts/build_hard_pairs.py
    python scripts/build_hard_pairs.py --model bge-small --top-k 100 --score-margin 0.05
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import DATA_PROC, MODELS, ROOT
from src.hard_negatives import build_hard_pairs, sample_for_manual_review
from src.retrieval import Retriever, load_chunks

PAIRS_TRAIN = DATA_PROC / "pairs_train.jsonl"        # M4, Maryem : figé au jalon J3
PAIRS_HARD = DATA_PROC / "pairs_train_hard.jsonl"    # cette tâche (S3)
REVIEW_SAMPLE = ROOT / "docs" / "hard_negatives_review_sample.jsonl"  # tâche S2


def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="e5-small", choices=list(MODELS),
                     help="e5-small par défaut : modèle figé par Kamal dans config.yaml (K1, jalon J4)")
    ap.add_argument("--top-k", type=int, default=100, help="candidats cherchés avant filtrage S2")
    ap.add_argument("--score-margin", type=float, default=0.015,
                     help="seuil 'score proche du positif' -- calibré par modèle, voir docs/hard_negatives_report.md "
                          "(e5-small a des scores bien plus resserrés que bge-small : 0.05 y était trop strict)")
    ap.add_argument("--no-page-rule", action="store_true", help="désactive la règle S2 'même page'")
    ap.add_argument("--no-duplicate-rule", action="store_true", help="désactive la règle S2 'texte dupliqué'")
    ap.add_argument("--review-n", type=int, default=30, help="taille de l'échantillon de relecture manuelle")
    args = ap.parse_args()

    if not PAIRS_TRAIN.exists():
        print(f"En attente de M4 (Maryem, jalon J3) : {PAIRS_TRAIN.relative_to(ROOT)} n'existe pas encore.\n"
              "Ce script ne fait rien tant que les paires d'entraînement ne sont pas figées.")
        return

    pairs = read_jsonl(PAIRS_TRAIN)
    chunks = load_chunks()
    chunks_by_id = {c["chunk_id"]: c for c in chunks}
    train_chunks = [c for c in chunks if c["split"] == "train"]
    print(f"{len(pairs)} paires chargées, index sur {len(train_chunks)} chunks TRAIN "
          f"(jamais le test -- règle d'or #2).")

    retriever = Retriever(args.model).index(train_chunks)
    hard_pairs, stats = build_hard_pairs(
        pairs, chunks_by_id, retriever, top_k=args.top_k, score_margin=args.score_margin,
        exclude_same_page=not args.no_page_rule, exclude_duplicate_text=not args.no_duplicate_rule,
    )
    write_jsonl(PAIRS_HARD, hard_pairs)
    print(f"{PAIRS_HARD.relative_to(ROOT)} : {len(hard_pairs)} paires écrites.")
    print("Stats :", json.dumps(stats, ensure_ascii=False))

    sample = sample_for_manual_review(
        [p["query"] for p in hard_pairs], [p["positive_id"] for p in hard_pairs],
        [[p["hard_negative_id"]] for p in hard_pairs], chunks_by_id, n=args.review_n,
    )
    write_jsonl(REVIEW_SAMPLE, sample)
    print(f"{REVIEW_SAMPLE.relative_to(ROOT)} : {len(sample)} lignes à annoter à la main "
          "(is_false_negative), puis src.hard_negatives.count_true_false_negatives().")


if __name__ == "__main__":
    main()
