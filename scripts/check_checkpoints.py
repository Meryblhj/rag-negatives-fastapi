#!/usr/bin/env python
"""Vérifie que les checkpoints fine-tunés locaux se chargent et produisent
des embeddings valides. Lecture seule, CPU uniquement, aucun téléchargement.

Usage (depuis la racine du projet) :
    python scripts/check_checkpoints.py

Chaque modèle est testé indépendamment : un échec sur l'un n'empêche pas
la vérification de l'autre. Le script retourne 0 si les deux passent, 1 sinon.
"""
import os
from pathlib import Path

# Doit être défini AVANT l'import de transformers / sentence-transformers
# pour empêcher toute tentative de téléchargement depuis Hugging Face.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

CHECKPOINTS = {
    "inbatch": ROOT / "from_models" / "model_inbatch",
    "hard":    ROOT / "from_models" / "model_hard",
}

SENTENCES = [
    "query: how do I limit the max length of a query parameter?",
    "passage: use Query(max_length=50) to limit the query parameter length",
]


def _embedding_dim(model):
    """Retourne la dimension d'embedding sans déclencher de FutureWarning."""
    if hasattr(model, "get_embedding_dimension"):
        return model.get_embedding_dimension()
    return model.get_sentence_embedding_dimension()


def check_one(label, path):
    """Charge un checkpoint et encode SENTENCES. Retourne True si tout est OK."""
    print(f"\n=== {label} : {path} ===")

    if not path.is_dir():
        print(f"  ERREUR : dossier introuvable ({path})")
        return False

    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        print(f"  ERREUR : sentence_transformers non installé ({exc})")
        return False

    try:
        model = SentenceTransformer(str(path), device="cpu")
    except Exception as exc:
        print(f"  ERREUR au chargement : {type(exc).__name__}: {exc}")
        return False

    dim = _embedding_dim(model)
    print(f"  Chargement : OK")
    print(f"  max_seq_length = {model.max_seq_length}")
    print(f"  Dimension = {dim}")

    try:
        embeddings = model.encode(
            SENTENCES,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
    except Exception as exc:
        print(f"  ERREUR à l'encodage : {type(exc).__name__}: {exc}")
        return False

    embeddings = np.asarray(embeddings, dtype=np.float32)
    finite = bool(np.isfinite(embeddings).all())
    norms = [round(float(np.linalg.norm(v)), 6) for v in embeddings]

    print(f"  shape = {embeddings.shape}")
    print(f"  dtype = {embeddings.dtype}")
    print(f"  finite = {finite}")
    print(f"  normes (attendu ~1.0) = {norms}")

    ok = (
        embeddings.shape == (len(SENTENCES), dim)
        and finite
        and all(abs(n - 1.0) < 1e-4 for n in norms)
    )
    print(f"  Résultat : {'OK' if ok else 'ANOMALIE (voir ci-dessus)'}")
    return ok


def main():
    print(f"Racine du projet : {ROOT}")
    print(f"Mode hors ligne : HF_HUB_OFFLINE={os.environ.get('HF_HUB_OFFLINE')}, "
          f"TRANSFORMERS_OFFLINE={os.environ.get('TRANSFORMERS_OFFLINE')}")

    results = {}
    for label, path in CHECKPOINTS.items():
        results[label] = check_one(label, path)

    print("\n=== Résumé ===")
    for label, ok in results.items():
        print(f"  {label:<8} : {'OK' if ok else 'ÉCHEC'}")

    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())