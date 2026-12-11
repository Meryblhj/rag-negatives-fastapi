"""Reusable full-corpus evaluation engine for A4/A5.

Evaluates pretrained and fine-tuned embedding models under identical conditions:
  - Complete chunk corpus (train + test) from data/chunks.jsonl
  - Exact model_key prefixes and max_seq_length from config.yaml
  - Deterministic full-corpus ranking with (-score, chunk_id) tie-breaking
  - Metrics via src.metrics.evaluate (Recall@1/5/10, full-corpus MRR, nDCG@10)
  - Per-query CSV output matching the PDF data contract (query_id, rank, top-5)

Usage (from repository root):
    python -m src.evaluate --label baseline
    python -m src.evaluate --label inbatch --model /path/to/model_inbatch
    python -m src.evaluate --all --inbatch-model /path/to/model_inbatch --hard-model /path/to/model_hard
"""
import argparse
import csv
import datetime
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import CHUNKS, CKPT_DIR, DATA_PROC, MODELS, set_seed
from src.metrics import evaluate as compute_metrics
from src.retrieval import Retriever, load_chunks

DEFAULT_CONFIG = ROOT / "config.yaml"
DEFAULT_QUERIES = DATA_PROC / "test_queries.jsonl"
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "evaluation"
REQUIRED_CONFIG_KEYS = ("model_name", "model_key", "max_seq_length", "batch_size", "seed", "chunks")


def load_eval_config(config_path: Path = DEFAULT_CONFIG) -> dict:
    if not config_path.is_file():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED_CONFIG_KEYS if k not in cfg]
    if missing:
        raise ValueError(f"Missing keys in {config_path}: {missing}")
    if cfg["model_key"] not in MODELS:
        raise ValueError(f"Unknown model_key {cfg['model_key']!r} in {config_path}")
    return cfg


def load_test_queries(queries_path: Path) -> list[dict]:
    if not queries_path.is_file():
        raise FileNotFoundError(f"Test queries file not found: {queries_path}")
    queries = []
    seen_ids = set()
    for lineno, raw in enumerate(queries_path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise ValueError(f"Expected JSON object on line {lineno} of {queries_path}")
        qid = row.get("query_id")
        qtext = row.get("query")
        gold = row.get("gold_chunk_id")
        if not isinstance(qid, str) or not qid.strip():
            raise ValueError(f"Missing/invalid query_id on line {lineno}")
        if not isinstance(qtext, str) or not qtext.strip():
            raise ValueError(f"Missing/invalid query on line {lineno}")
        if isinstance(gold, str):
            if not gold.strip():
                raise ValueError(f"Empty gold_chunk_id on line {lineno}")
        elif isinstance(gold, list) and gold and all(isinstance(g, str) and g.strip() for g in gold):
            pass
        else:
            raise ValueError(f"Missing/invalid gold_chunk_id on line {lineno}")
        if qid in seen_ids:
            raise ValueError(f"Duplicate query_id {qid!r} on line {lineno}")
        seen_ids.add(qid)
        queries.append(row)
    if not queries:
        raise ValueError(f"Test queries file is empty: {queries_path}")
    return queries


def validate_queries_against_chunks(queries: list[dict], chunks: list[dict]) -> None:
    if not queries:
        raise ValueError("Cannot evaluate on an empty query list")
    if not chunks:
        raise ValueError("Cannot evaluate against an empty chunk corpus")
    chunk_ids = {c["chunk_id"] for c in chunks}
    missing = []
    for q in queries:
        gold = q["gold_chunk_id"]
        gold_list = [gold] if isinstance(gold, str) else list(gold)
        for gid in gold_list:
            if gid not in chunk_ids:
                missing.append((q["query_id"], gid))
    if missing:
        raise ValueError(f"Missing gold chunk IDs in corpus: {missing[:5]}")


def rank_corpus(scores: np.ndarray, chunk_ids: list[str]) -> list[list[str]]:
    """Rank all corpus chunks deterministically by (-score, chunk_id)."""
    if scores.ndim != 2 or scores.shape[1] != len(chunk_ids):
        raise ValueError("Score matrix shape does not match chunk_ids length")
    ranked = []
    for row in scores:
        order = sorted(range(len(chunk_ids)), key=lambda j: (-float(row[j]), chunk_ids[j]))
        ranked.append([chunk_ids[j] for j in order])
    return ranked


def compute_gold_rank(ranked_ids: list[str], gold_chunk_id) -> int:
    gold_set = {gold_chunk_id} if isinstance(gold_chunk_id, str) else set(gold_chunk_id)
    for pos, cid in enumerate(ranked_ids, 1):
        if cid in gold_set:
            return pos
    raise ValueError(f"Gold chunk ID(s) {sorted(gold_set)} not found in ranked corpus")


def _looks_like_local_path(value: str) -> bool:
    if value in MODELS.values():
        return False
    p = Path(value)
    if p.exists() or (ROOT / p).exists():
        return True
    return (
        "\\" in value
        or value.startswith((".", "/", "~"))
        or p.drive != ""
        or value.count("/") >= 2
    )


def resolve_model_target(label: str, explicit_model: str | None, default_hf_model: str) -> str:
    if explicit_model:
        candidate = explicit_model
        p = Path(candidate)
        if not p.is_absolute() and (ROOT / p).exists():
            p = ROOT / p
        if _looks_like_local_path(candidate):
            if not p.exists():
                raise FileNotFoundError(
                    f"Model path for '{label}' does not exist: {p}. "
                    "Provide a valid checkpoint directory via --model / --inbatch-model / --hard-model."
                )
            if p.is_dir() and not any(p.iterdir()):
                raise FileNotFoundError(f"Model directory for '{label}' is empty: {p}")
            return str(p)
        return candidate

    if label == "baseline":
        return default_hf_model

    ckpt = CKPT_DIR / f"model_{label}"
    if not ckpt.is_dir() or not any(ckpt.iterdir()):
        raise FileNotFoundError(
            f"Checkpoint directory for '{label}' not found or empty at {ckpt}. "
            f"Mount Drive / download the checkpoint or pass --model (or --{label}-model) explicitly."
        )
    return str(ckpt)


def enforce_max_seq_length(model, max_seq_length: int) -> None:
    if hasattr(model, "max_seq_length"):
        model.max_seq_length = max_seq_length


def evaluate_retriever(
    retriever: Retriever,
    queries: list[dict],
    chunks: list[dict],
    max_seq_length: int = 512,
    ks: tuple[int, ...] = (1, 5, 10),
) -> dict:
    """Run deterministic full-corpus retrieval evaluation on an initialized Retriever."""
    validate_queries_against_chunks(queries, chunks)
    enforce_max_seq_length(retriever.model, max_seq_length)

    retriever.index(chunks)
    query_texts = [q["query"] for q in queries]
    score_matrix = retriever.scores(query_texts)
    ranked_all = rank_corpus(score_matrix, retriever.ids)

    gold_list = [q["gold_chunk_id"] for q in queries]
    metrics = compute_metrics(ranked_all, gold_list, ks=ks)

    pos_by_id = {cid: idx for idx, cid in enumerate(retriever.ids)}
    per_query = []
    for i, (q, ranked_ids) in enumerate(zip(queries, ranked_all)):
        rank = compute_gold_rank(ranked_ids, q["gold_chunk_id"])
        top5_ids = ranked_ids[:5]
        top5_scores = [round(float(score_matrix[i, pos_by_id[cid]]), 6) for cid in top5_ids]
        gold_str = q["gold_chunk_id"] if isinstance(q["gold_chunk_id"], str) else "|".join(q["gold_chunk_id"])
        per_query.append({
            "query_id": q["query_id"],
            "rank": rank,
            "top5_chunk_ids": "|".join(top5_ids),
            "gold_chunk_id": gold_str,
            "top5_scores": "|".join(f"{s:.6f}" for s in top5_scores),
            "query": q["query"],
        })

    return {
        "metrics": {k: float(v) for k, v in metrics.items()},
        "per_query": per_query,
        "n_queries": len(queries),
        "n_chunks": len(chunks),
    }


def write_results_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["query_id", "rank", "top5_chunk_ids", "gold_chunk_id", "top5_scores", "query"]
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _resolve_repo_path(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def evaluate_model(
    label: str,
    model_name_or_path: str | None = None,
    queries_path: Path | None = None,
    chunks_path: Path | None = None,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    config_path: Path = DEFAULT_CONFIG,
    device: str | None = None,
    batch_size: int | None = None,
    max_seq_length: int | None = None,
    model_key: str | None = None,
    cache: bool = True,
    retriever: Retriever | None = None,
) -> dict:
    cfg = load_eval_config(_resolve_repo_path(config_path))
    q_path = _resolve_repo_path(queries_path) if queries_path else DEFAULT_QUERIES
    c_path = _resolve_repo_path(chunks_path) if chunks_path else _resolve_repo_path(Path(cfg["chunks"]))
    out_dir = _resolve_repo_path(output_dir)

    key = model_key or cfg["model_key"]
    seq_len = max_seq_length if max_seq_length is not None else int(cfg["max_seq_length"])
    bs = batch_size if batch_size is not None else int(cfg["batch_size"])

    target = resolve_model_target(label, model_name_or_path, cfg["model_name"]) if retriever is None else retriever.model_name
    queries = load_test_queries(q_path)
    if not c_path.is_file():
        raise FileNotFoundError(f"Chunks file not found: {c_path}")
    chunks = load_chunks(c_path)
    validate_queries_against_chunks(queries, chunks)

    if retriever is None:
        set_seed(int(cfg["seed"]))
        retriever = Retriever(model_key=key, model_name=target, device=device, batch_size=bs, cache=cache)

    result = evaluate_retriever(retriever, queries, chunks, max_seq_length=seq_len)
    csv_path = out_dir / f"results_{label}.csv"
    write_results_csv(csv_path, result["per_query"])

    corpus_sha = hashlib.sha256(c_path.read_bytes()).hexdigest()
    queries_sha = hashlib.sha256(q_path.read_bytes()).hexdigest()
    record = {
        "label": label,
        "model": target,
        "model_key": key,
        "max_seq_length": seq_len,
        "batch_size": bs,
        "seed": int(cfg["seed"]),
        "n_queries": result["n_queries"],
        "n_chunks": result["n_chunks"],
        "chunks_path": str(c_path),
        "chunks_sha256": corpus_sha,
        "queries_path": str(q_path),
        "queries_sha256": queries_sha,
        "csv_path": str(csv_path),
        "evaluated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "metrics": result["metrics"],
    }

    summary_path = out_dir / "evaluation_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {"models": {}}
    summary["models"][label] = record
    summary["updated_at"] = record["evaluated_at"]
    write_json_atomic(summary_path, summary)
    return record


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--all", action="store_true", help="Evaluate baseline, inbatch, and hard under identical settings")
    p.add_argument("--label", default="baseline", help="Model label for single-model mode (writes results_<label>.csv)")
    p.add_argument("--model", default=None, help="HF model ID or local checkpoint directory for single-model mode")
    p.add_argument("--baseline-model", default=None, help="Override baseline model ID/path when using --all")
    p.add_argument("--inbatch-model", default=None, help="Checkpoint directory for inbatch when using --all")
    p.add_argument("--hard-model", default=None, help="Checkpoint directory for hard when using --all")
    p.add_argument("--queries", type=Path, default=DEFAULT_QUERIES, help="Test queries JSONL path")
    p.add_argument("--chunks", type=Path, default=None, help="Override corpus chunks JSONL path")
    p.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Shared config.yaml path")
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Directory for CSVs and summary JSON")
    p.add_argument("--device", default=None, help="Device override (e.g. cpu, cuda)")
    p.add_argument("--no-cache", action="store_true", help="Disable embedding cache for pretrained models")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = load_eval_config(_resolve_repo_path(args.config))

    if args.all:
        specs = [
            ("baseline", args.baseline_model),
            ("inbatch", args.inbatch_model),
            ("hard", args.hard_model),
        ]
        # Fail fast if any local checkpoint is missing before starting encoding.
        resolved = [(lbl, resolve_model_target(lbl, mod, cfg["model_name"])) for lbl, mod in specs]
    else:
        resolved = [(args.label, resolve_model_target(args.label, args.model, cfg["model_name"]))]

    for label, target in resolved:
        rec = evaluate_model(
            label=label,
            model_name_or_path=target,
            queries_path=args.queries,
            chunks_path=args.chunks,
            output_dir=args.output_dir,
            config_path=args.config,
            device=args.device,
            cache=not args.no_cache,
        )
        m = rec["metrics"]
        print(
            f"[{label}] ({target}) -> "
            f"R@1={m['Recall@1']:.4f}  R@5={m['Recall@5']:.4f}  R@10={m['Recall@10']:.4f}  "
            f"MRR={m['MRR']:.4f}  nDCG@10={m['nDCG@10']:.4f} | csv={rec['csv_path']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())