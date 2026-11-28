"""Configuration centrale : chemins, seed, modèles. Fonctionne en local, Colab et Kaggle."""
import os, sys, random
from pathlib import Path

IN_COLAB = "google.colab" in sys.modules or "COLAB_RELEASE_TAG" in os.environ or "COLAB_GPU" in os.environ  # vrai aussi dans `!python script.py`
IN_KAGGLE = os.path.exists("/kaggle/working")

if IN_COLAB:
    # Les checkpoints vont sur Google Drive pour survivre aux sessions
    CKPT_DIR = Path("/content/drive/MyDrive/rag_negatives/checkpoints")
elif IN_KAGGLE:
    CKPT_DIR = Path("/kaggle/working/checkpoints")
else:
    CKPT_DIR = Path(__file__).resolve().parents[1] / "outputs" / "checkpoints"

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_CLEANED = ROOT / "data" / "cleaned"
CHUNKS = ROOT / "data" / "chunks.jsonl"
DATA_PROC = ROOT / "data" / "processed"
FIG_DIR = ROOT / "outputs" / "figures"
CKPT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 42

# Modèles candidats (petits, compatibles T4 gratuit)
MODELS = {
    "e5-small": "intfloat/e5-small-v2",   # préfixes : "query: " / "passage: "
    "bge-small": "BAAI/bge-small-en-v1.5", # préfixe requête : "Represent this sentence for searching relevant passages: "
}
QUERY_PREFIX = {
    "e5-small": "query: ",
    "bge-small": "Represent this sentence for searching relevant passages: ",
}
PASSAGE_PREFIX = {"e5-small": "passage: ", "bge-small": ""}


def set_seed(seed: int = SEED):
    import numpy as np, torch
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
