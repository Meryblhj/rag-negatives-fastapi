"""Baseline de recherche (tâches M2 et M5) : modèles d'embeddings SANS entraînement.

Étapes :
  1. encode les chunks avec chaque modèle (e5-small, bge-small), résultat mis en cache ;
  2. petit test de bon sens sur 3 questions écrites à la main ;
  3. si data/processed/pairs_raw.jsonl existe : vérifie si les questions générées retrouvent
     leur chunk (aperçu du filtre M4) et écrit data/processed/pairs_ranks_<modèle>.csv ;
  4. si data/processed/test_queries.jsonl existe (jeu de test d'Ayoub) : calcule la vraie baseline
     (Recall@1/5/10, MRR, nDCG@10) et l'écrit dans docs/baseline_results.json.

Usage (depuis la racine du projet, venv activé) :
    python scripts/baseline_retrieval.py                  # les deux modèles
    python scripts/baseline_retrieval.py --models e5-small
"""
import argparse, csv, datetime, json, sys, time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import DATA_PROC, MODELS, ROOT
from src.metrics import evaluate
from src import retrieval
from src.retrieval import Retriever, load_chunks

PAIRS_RAW = DATA_PROC / "pairs_raw.jsonl"
TEST_QUERIES = DATA_PROC / "test_queries.jsonl"
SMOKE = ["How do I limit the length of a query parameter?",
         "how to protect an endpoint with OAuth2 scopes",
         "how to run blocking code without blocking the event loop"]


def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]

def short(c):
    first = c["text"].strip().split("\n")[0][:70]
    return f'{c["page"]} | {first}'

def stats_from_ranks(ranks):
    n = len(ranks)
    return {"n": n,
            "Recall@1": sum(r <= 1 for r in ranks) / n, "Recall@5": sum(r <= 5 for r in ranks) / n,
            "Recall@10": sum(r <= 10 for r in ranks) / n, "MRR": sum(1 / r for r in ranks) / n}

def fmt(d):
    return "  ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in d.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    args = ap.parse_args()

    chunks = load_chunks()
    by_id = {c["chunk_id"]: c for c in chunks}
    print(f"{len(chunks)} chunks chargés (train : {sum(c['split'] == 'train' for c in chunks)}, "
          f"test : {sum(c['split'] == 'test' for c in chunks)})")
    results = {}

    for key in args.models:
        print(f"\n================ {key} ({MODELS[key]}) ================")
        t0 = time.time()
        r = Retriever(key).index(chunks)
        print(f"Chunks encodés en {time.time() - t0:.0f} s (le 2e lancement utilise le cache).")

        print("\n-- Test de bon sens (3 questions) --")
        ids, scores = r.search(SMOKE, k=3)
        for q, row, sc in zip(SMOKE, ids, scores):
            print(f"Q : {q}")
            for cid, s in zip(row, sc):
                print(f"    {s:.3f}  {short(by_id[cid])}")

        # --- aperçu du filtre M4 : les questions générées retrouvent-elles leur chunk ?
        if PAIRS_RAW.exists():
            last = {}
            for row in read_jsonl(PAIRS_RAW):
                last[row["chunk_id"]] = row
            items = [(q["query"], q["style"], cid) for cid, row in last.items() if row["status"] == "ok"
                     for q in row["queries"]]
            if items:
                ranks = r.ranks_of([i[0] for i in items], [i[2] for i in items])
                print(f"\n-- Questions générées ({len(items)}) : le bon chunk est-il retrouvé ? --")
                print("Toutes :", fmt(stats_from_ranks(ranks)))
                per = defaultdict(list)
                for (q, st, cid), rk in zip(items, ranks):
                    per[st].append(rk)
                for st, rks in sorted(per.items()):
                    print(f"{st:<14}", fmt(stats_from_ranks(rks)))
                out = DATA_PROC / f"pairs_ranks_{key}.csv"
                with out.open("w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["chunk_id", "style", "rank", "query"])
                    for (q, st, cid), rk in zip(items, ranks):
                        w.writerow([cid, st, rk, q])
                print(f"Détail par question : {out.relative_to(ROOT)}")
        else:
            print("\n(pairs_raw.jsonl absent : lance d'abord scripts/generate_pairs.py)")

        # --- vraie baseline sur le jeu de test d'Ayoub
        if TEST_QUERIES.exists():
            tq = read_jsonl(TEST_QUERIES)
            ranked, _ = r.search([t["query"] for t in tq], k=10)
            res = evaluate(ranked, [t["gold_chunk_id"] for t in tq], ks=(1, 5, 10))
            results[key] = {"model": MODELS[key], "n_queries": len(tq), **res}
            print(f"\n-- BASELINE sur le jeu de test ({len(tq)} requêtes) --")
            print(json.dumps(res, indent=1))
        else:
            print("\n(Jeu de test d'Ayoub absent : la baseline officielle sera calculée quand il sera gelé, jalon J2.)")

    if results:
        out = ROOT / "docs" / "baseline_results.json"
        out.write_text(json.dumps({"date": datetime.date.today().isoformat(), "results": results},
                                  indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"\nRésultats enregistrés dans {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
