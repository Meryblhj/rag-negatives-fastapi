"""Recherche sémantique (tâche M2) : encoder les chunks, similarité cosinus, top-k.

Ce module est réutilisé par :
  - M4  : filtrer les paires générées (le bon chunk ressort-il ?)       -> ranks_of()
  - S1  : trouver les hard negatives                                     -> search()
  - A4/A5 : évaluer baseline, in-batch et hard negatives                 -> search()

Exemple :
    from src.retrieval import Retriever, load_chunks
    r = Retriever("e5-small")              # ou "bge-small"
    r.index(load_chunks())                 # encode les 910 chunks (mis en cache)
    ids, scores = r.search(["how to limit a query parameter?"], k=10)

Pour un modèle fine-tuné, garder les préfixes du modèle de départ :
    Retriever("e5-small", model_name="outputs/checkpoints/model_inbatch")
"""
import hashlib
import json
from pathlib import Path

import numpy as np

from src.config import CHUNKS, MODELS, PASSAGE_PREFIX, QUERY_PREFIX, ROOT

CACHE_DIR = ROOT / ".cache" / "embeddings"      # dossier ignoré par git (.gitignore)


def load_chunks(path=CHUNKS):
    """Lit chunks.jsonl : liste de dictionnaires (chunk_id, page, section, text, split, ...)."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in lines if l.strip()]


def load_model(model_name: str, device=None):
    from sentence_transformers import SentenceTransformer   # import ici : module léger si non utilisé
    return SentenceTransformer(model_name, device=device)


class Retriever:
    def __init__(self, model_key: str = "e5-small", model=None, model_name: str = None,
                 device=None, batch_size: int = 32, cache: bool = True):
        """model_key : "e5-small" ou "bge-small" (choisit les préfixes de requête et de passage).
        model_name : nom Hugging Face ou chemin d'un modèle fine-tuné (défaut : le modèle de base).
        model      : modèle déjà chargé (pour les tests)."""
        if model_key not in MODELS:
            raise ValueError(f"model_key doit être l'une de {list(MODELS)}")
        self.model_key = model_key
        self.model_name = model_name or MODELS[model_key]
        self.model = model if model is not None else load_model(self.model_name, device)
        self.batch_size = batch_size
        # Le cache n'est sûr que pour un modèle de base figé (jamais pour un dossier fine-tuné).
        self.use_cache = cache and self.model_name in MODELS.values()
        self.ids, self.emb = [], None

    # ---------------------------------------------------------------- encodage
    def _encode(self, texts):
        vecs = self.model.encode(texts, batch_size=self.batch_size, normalize_embeddings=True,
                                 show_progress_bar=False, convert_to_numpy=True)
        return np.asarray(vecs, dtype=np.float32)

    def index(self, chunks):
        """Encode tous les chunks (avec le préfixe « passage » du modèle). Résultat mis en cache."""
        self.ids = [c["chunk_id"] for c in chunks]
        texts = [PASSAGE_PREFIX[self.model_key] + c["text"] for c in chunks]
        path = None
        if self.use_cache:
            h = hashlib.sha256((self.model_name + "\x00" + "\x00".join(texts)).encode("utf-8")).hexdigest()[:16]
            path = CACHE_DIR / f"{self.model_key}_{h}.npy"
            if path.exists():
                self.emb = np.load(path)
                return self
        self.emb = self._encode(texts)
        if path is not None:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            np.save(path, self.emb)
        return self

    def encode_queries(self, queries):
        return self._encode([QUERY_PREFIX[self.model_key] + q for q in queries])

    # ---------------------------------------------------------------- recherche
    def scores(self, queries):
        """Matrice (nb_requêtes x nb_chunks) des similarités cosinus."""
        if self.emb is None:
            raise RuntimeError("Appelle d'abord index(chunks).")
        return self.encode_queries(queries) @ self.emb.T       # vecteurs normalisés : produit = cosinus

    def search(self, queries, k: int = 10):
        """Renvoie (ids, scores) : pour chaque requête, les k chunk_id les plus proches (sans doublon)
        et leurs scores, du meilleur au moins bon."""
        s = self.scores(queries)
        k = min(k, s.shape[1])
        top = np.argpartition(-s, k - 1, axis=1)[:, :k]
        ids, sc = [], []
        for i in range(s.shape[0]):
            order = top[i][np.argsort(-s[i, top[i]])]
            ids.append([self.ids[j] for j in order])
            sc.append([float(s[i, j]) for j in order])
        return ids, sc

    def ranks_of(self, queries, gold_ids):
        """Rang (1 = meilleur) du bon chunk parmi TOUS les chunks, pour chaque requête.
        Sert au filtrage M4 : si le bon chunk est très mal classé, la question est suspecte."""
        s = self.scores(queries)
        pos = {cid: j for j, cid in enumerate(self.ids)}
        ranks = []
        for i, g in enumerate(gold_ids):
            ranks.append(int((s[i] > s[i, pos[g]]).sum()) + 1)
        return ranks
