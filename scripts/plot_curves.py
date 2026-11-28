#!/usr/bin/env python
"""Courbes d'entraînement et tableau temps / mémoire (tâche K4).

Lit outputs/logs/model_<mode>_train_log.json et _run_info.json (écrits par train.py)
et produit dans docs/figures/ :
  - loss_<mode>.png          courbe de loss de chaque modèle
  - loss_overlay.png         les deux courbes superposées (utile pour S5)
  - dev_<métrique>.png       métrique de validation au fil de l'entraînement
  - training_summary.md      tableau : paires, étapes, temps, mémoire GPU, loss finale, validation

Attention à la lecture : la loss du mode hard n'est PAS comparable directement à celle de
l'in-batch (le softmax contient un candidat difficile de plus, donc la loss est mécaniquement
plus haute). La comparaison juste se fait sur la métrique de validation / le jeu de test.

Usage : python scripts/plot_curves.py
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "outputs" / "logs"
FIGS = ROOT / "docs" / "figures"
MODES = {"inbatch": "In-batch", "hard": "Hard negatives"}
COLORS = {"inbatch": "#1f77b4", "hard": "#d62728"}
DEV_KEYS = ["eval_dev_cosine_ndcg@10", "eval_dev_cosine_mrr@10", "eval_dev_cosine_accuracy@1",
            "eval_dev_cosine_accuracy@5", "eval_dev_cosine_accuracy@10"]


def load(mode):
    log, info = LOGS / f"model_{mode}_train_log.json", LOGS / f"model_{mode}_run_info.json"
    if not (log.exists() and info.exists()):
        return None
    return json.loads(log.read_text(encoding="utf-8")), json.loads(info.read_text(encoding="utf-8"))


def series(history, key):
    pts = [(h["step"], h[key]) for h in history if key in h]
    return [p[0] for p in pts], [p[1] for p in pts]


def main():
    FIGS.mkdir(parents=True, exist_ok=True)
    runs = {m: r for m in MODES if (r := load(m))}
    if not runs:
        sys.exit("Aucun log trouvé dans outputs/logs/ : lance d'abord scripts/train.py.")

    for mode, (hist, _) in runs.items():
        x, y = series(hist, "loss")
        plt.figure(figsize=(6, 3.8))
        plt.plot(x, y, color=COLORS[mode], label=MODES[mode])
        plt.xlabel("étape d'entraînement"); plt.ylabel("loss (MNRL)")
        plt.title(f"Loss d'entraînement : {MODES[mode]}"); plt.grid(alpha=.3); plt.tight_layout()
        plt.savefig(FIGS / f"loss_{mode}.png", dpi=150); plt.close()

    if len(runs) == 2:
        plt.figure(figsize=(6.5, 4))
        for mode, (hist, _) in runs.items():
            x, y = series(hist, "loss")
            plt.plot(x, y, color=COLORS[mode], label=MODES[mode])
        plt.xlabel("étape d'entraînement"); plt.ylabel("loss (MNRL)")
        plt.title("Loss : in-batch vs hard negatives\n(non comparable en valeur absolue)")
        plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
        plt.savefig(FIGS / "loss_overlay.png", dpi=150); plt.close()

    for key in DEV_KEYS:
        if not any(series(h, key)[0] for h, _ in runs.values()):
            continue
        plt.figure(figsize=(6.5, 4))
        for mode, (hist, _) in runs.items():
            x, y = series(hist, key)
            if x:
                plt.plot(x, y, marker="o", color=COLORS[mode], label=MODES[mode])
        metric = key.replace("eval_dev_cosine_", "")
        plt.xlabel("étape d'entraînement"); plt.ylabel(metric)
        plt.title(f"Validation (pages d'entraînement mises de côté) : {metric}")
        plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
        plt.savefig(FIGS / f"dev_{metric.replace('@', '_at_')}.png", dpi=150); plt.close()

    rows = ["| Méthode | Paires train | Étapes | Temps total (s) | s / époque | Mémoire GPU max (Mo) | Loss train finale | nDCG@10 validation |",
            "|---|---|---|---|---|---|---|---|"]
    fmt = lambda v, nd=4: "n/a" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))
    for mode, (_, info) in runs.items():
        dev = (info.get("dev_final") or {}).get("dev_cosine_ndcg@10")
        rows.append(f"| {MODES[mode]} | {info['n_train_pairs']} | {info['steps']} | {info['train_runtime_s']} | "
                    f"{info['sec_per_epoch']} | {fmt(info['peak_gpu_memory_mb'])} | "
                    f"{fmt(info.get('final_train_loss'))} | {fmt(dev)} |")
    (FIGS / "training_summary.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(rows))
    print(f"\nFigures écrites dans {FIGS}")


if __name__ == "__main__":
    main()
