#!/usr/bin/env python
"""Script d'entraînement COMMUN (tâche K1, Kamal Lotfi).

Un seul script, deux méthodes, même loss (MultipleNegativesRankingLoss) :
  --mode inbatch : (question, positif)                    -> négatifs = autres positifs du batch
  --mode hard    : (question, positif, hard negative)     -> idem + 1 hard negative par question

Tout le reste (config, seed, paires, validation, sampler) est identique.

Usage (depuis la racine du dépôt) :
    # K2 : test de fumée (50 paires les plus longues, 1 époque) -> mémoire, temps, sauvegarde
    python scripts/train.py --mode hard --smoke
    python scripts/train.py --mode inbatch --smoke

    # K3 / S4 : entraînements finaux avec config.yaml figé
    python scripts/train.py --mode inbatch
    python scripts/train.py --mode hard

    # Colab a coupé la session : reprendre depuis le dernier checkpoint
    python scripts/train.py --mode hard --resume

Sorties :
    <CKPT_DIR>/model_<mode>/             modèle final (CKPT_DIR = Drive sur Colab, cf. src/config.py)
    <CKPT_DIR>/run_model_<mode>/         checkpoints intermédiaires (reprise)
    outputs/logs/model_<mode>_*.json     logs de loss + infos du run (à committer, petits)
"""
import argparse
import json
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yaml

from src import train_data as td
from src.config import CKPT_DIR, MODELS, PASSAGE_PREFIX, QUERY_PREFIX, set_seed

REQUIRED = ["model_name", "epochs", "learning_rate", "batch_size", "max_seq_length", "seed"]


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mode", choices=["inbatch", "hard"], required=True)
    p.add_argument("--config", default=str(ROOT / "config.yaml"))
    p.add_argument("--smoke", action="store_true",
                   help="K2 : 50 paires les plus longues, 1 époque, sans validation, sortie model_smoke_<mode>")
    p.add_argument("--override", action="append", default=[], metavar="CLE=VALEUR",
                   help="remplace un réglage du config (ex. --override batch_size=16) ; pour K2 seulement")
    p.add_argument("--all-pairs", action="store_true",
                   help="in-batch sur TOUTES les paires de pairs_train.jsonl (ablation optionnelle)")
    p.add_argument("--name", default=None, help="nom du dossier modèle (défaut : model_<mode>)")
    p.add_argument("--resume", action="store_true", help="reprendre depuis le dernier checkpoint")
    p.add_argument("--force", action="store_true", help="écraser un modèle / des checkpoints existants")
    return p.parse_args()


def load_config(path, overrides):
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for item in overrides:
        key, _, val = item.partition("=")
        if key not in cfg:
            sys.exit(f"--override : clé inconnue '{key}'")
        cfg[key] = yaml.safe_load(val)
    missing = [k for k in REQUIRED if k not in cfg]
    if missing:
        sys.exit(f"config.yaml : champs manquants {missing}")
    key = cfg.get("model_key", "e5-small")
    if MODELS.get(key) != cfg["model_name"]:
        sys.exit(f"model_key '{key}' ne correspond pas à model_name '{cfg['model_name']}' (src/config.py)")
    cfg["model_key"] = key
    return cfg


def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def main():
    args = parse_args()
    cfg = load_config(args.config, args.override)
    if args.smoke:
        cfg.update(epochs=1, dev_fraction=0.0, logging_steps=1, save_steps=10**9)
    mode, key = args.mode, cfg["model_key"]
    args.force = args.force or args.smoke              # un test de fumée peut toujours être relancé
    name = args.name or (f"model_smoke_{mode}" if args.smoke else f"model_{mode}")
    final_dir, run_dir = CKPT_DIR / name, CKPT_DIR / f"run_{name}"
    log_dir = ROOT / "outputs" / "logs"
    print(f"Dossier des modèles : {CKPT_DIR}")
    if Path("/content").exists() and not str(CKPT_DIR).startswith("/content/drive"):
        print("ATTENTION : tu es sur Colab mais les checkpoints ne vont PAS sur Drive (perdus à la fin de la session). "
              "Monte Drive (drive.mount) avant de lancer.")
    log_dir.mkdir(parents=True, exist_ok=True)

    # ---- garde-fou : ne jamais écraser un modèle sur Drive par accident
    last_ckpt = None
    if args.force:
        for d in (final_dir, run_dir):
            shutil.rmtree(d, ignore_errors=True)
    elif args.resume:
        from transformers.trainer_utils import get_last_checkpoint
        last_ckpt = get_last_checkpoint(str(run_dir)) if run_dir.exists() else None
        print(f"Reprise depuis : {last_ckpt or 'aucun checkpoint trouvé (démarrage à zéro)'}")
    elif final_dir.exists() or (run_dir.exists() and any(run_dir.iterdir())):
        sys.exit(f"{final_dir} ou {run_dir} existe déjà. Utilise --resume (reprendre) ou --force (écraser).")

    # ---- données (fonctions pures, voir src/train_data.py)
    chunks = td.read_jsonl(ROOT / cfg["chunks"])
    chunks_by_id = {c["chunk_id"]: c for c in chunks}
    rows_inb = td.read_jsonl(ROOT / cfg["pairs_inbatch"])
    rows_hard = td.read_jsonl(ROOT / cfg["pairs_hard"])
    rows = td.select_pairs(mode, rows_inb, rows_hard, all_pairs=args.all_pairs)
    td.check_no_leak(rows, chunks_by_id)
    reference = td.select_pairs("hard", rows_inb, rows_hard)          # même dev pour les deux modes
    train_rows, dev_rows = td.split_dev(rows, chunks_by_id, reference, cfg["dev_fraction"], cfg["seed"])
    if args.smoke:
        train_rows = td.longest_pairs(train_rows, chunks_by_id, 50)
    with_neg = mode == "hard"
    print(f"[{name}] paires train = {len(train_rows)} | validation = {len(dev_rows)} | "
          f"positifs distincts = {len({r['positive_id'] for r in train_rows})}")

    # ---- imports lourds seulement maintenant
    import torch
    import transformers
    import sentence_transformers
    from datasets import Dataset
    from sentence_transformers import (SentenceTransformer, SentenceTransformerTrainer,
                                       SentenceTransformerTrainingArguments)
    from sentence_transformers.evaluation import InformationRetrievalEvaluator
    from sentence_transformers.losses import MultipleNegativesRankingLoss
    from sentence_transformers.training_args import BatchSamplers

    set_seed(cfg["seed"])
    use_cuda = torch.cuda.is_available()
    if not use_cuda:
        print("ATTENTION : pas de GPU détecté (Colab : Exécution > Modifier le type d'exécution > GPU T4).")

    model = SentenceTransformer(cfg["model_name"], device="cuda" if use_cuda else "cpu")
    model.max_seq_length = cfg["max_seq_length"]

    train_ds = Dataset.from_dict(td.to_columns(train_rows, chunks_by_id, QUERY_PREFIX[key],
                                               PASSAGE_PREFIX[key], with_neg))
    loss = MultipleNegativesRankingLoss(model, scale=cfg["scale"])

    evaluator = None
    if dev_rows:
        q, c, rel = td.build_ir_dev(dev_rows, chunks_by_id, QUERY_PREFIX[key], PASSAGE_PREFIX[key])
        evaluator = InformationRetrievalEvaluator(
            q, c, rel, name="dev", accuracy_at_k=[1, 5, 10], mrr_at_k=[10], ndcg_at_k=[10],
            precision_recall_at_k=[10], batch_size=64, show_progress_bar=False)

    targs = SentenceTransformerTrainingArguments(
        output_dir=str(run_dir),
        num_train_epochs=cfg["epochs"],
        per_device_train_batch_size=cfg["batch_size"],
        per_device_eval_batch_size=cfg["batch_size"],
        learning_rate=cfg["learning_rate"],
        warmup_ratio=cfg["warmup_ratio"],
        weight_decay=cfg["weight_decay"],
        fp16=bool(cfg["fp16"]) and use_cuda,
        bf16=False,
        batch_sampler=BatchSamplers.NO_DUPLICATES if cfg["batch_sampler"] == "no_duplicates"
        else BatchSamplers.BATCH_SAMPLER,
        seed=cfg["seed"],
        data_seed=cfg["seed"],
        eval_strategy="steps" if evaluator else "no",
        eval_steps=cfg["eval_steps"],
        eval_on_start=bool(evaluator),                 # point à l'étape 0 = modèle de base
        save_strategy="steps",
        save_steps=cfg["save_steps"],
        save_total_limit=cfg["save_total_limit"],
        logging_steps=cfg["logging_steps"],
        report_to="none",
        run_name=name,
    )
    trainer = SentenceTransformerTrainer(model=model, args=targs, train_dataset=train_ds,
                                         loss=loss, evaluator=evaluator)

    if use_cuda:
        torch.cuda.reset_peak_memory_stats()
    t0 = time.perf_counter()
    result = trainer.train(resume_from_checkpoint=last_ckpt)
    wall = time.perf_counter() - t0
    peak_mb = round(torch.cuda.max_memory_allocated() / 2**20) if use_cuda else None

    model.save(str(final_dir))
    dev_final = None
    if evaluator is not None:
        try:
            dev_final = {k: float(v) for k, v in evaluator(model).items()}
        except Exception as e:                          # la validation finale n'est pas critique
            print("Validation finale ignorée :", e)

    steps = trainer.state.global_step
    info = {
        "name": name, "mode": mode, "smoke": args.smoke, "all_pairs": args.all_pairs,
        "n_train_pairs": len(train_rows), "n_dev_pairs": len(dev_rows),
        "n_distinct_positives": len({r["positive_id"] for r in train_rows}),
        "steps": steps, "epochs": cfg["epochs"],
        "train_runtime_s": round(result.metrics.get("train_runtime", wall), 1),
        "wall_time_s": round(wall, 1),
        "sec_per_epoch": round(result.metrics.get("train_runtime", wall) / max(cfg["epochs"], 1), 1),
        "peak_gpu_memory_mb": peak_mb,
        "gpu": torch.cuda.get_device_name(0) if use_cuda else None,
        "final_train_loss": result.metrics.get("train_loss"),
        "dev_final": dev_final,
        "resumed_from": last_ckpt,
        "config": cfg, "overrides": args.override,
        "versions": {"python": platform.python_version(), "torch": torch.__version__,
                     "transformers": transformers.__version__,
                     "sentence_transformers": sentence_transformers.__version__},
        "git_commit": git_commit(),
    }
    final_dir.mkdir(parents=True, exist_ok=True)
    for d in (final_dir, log_dir):
        prefix = "" if d == final_dir else f"{name}_"
        (d / f"{prefix}run_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        (d / f"{prefix}train_log.json").write_text(
            json.dumps(trainer.state.log_history, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== Résumé ===")
    for k in ("n_train_pairs", "steps", "train_runtime_s", "sec_per_epoch", "peak_gpu_memory_mb", "final_train_loss"):
        print(f"{k:22s}: {info[k]}")
    print(f"modèle : {final_dir}\nlogs   : {log_dir}")


if __name__ == "__main__":
    main()
