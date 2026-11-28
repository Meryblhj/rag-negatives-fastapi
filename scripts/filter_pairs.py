"""Filtrage des paires générées (tâche M4) : pairs_raw.jsonl -> pairs_train.jsonl.

Ce script n'utilise AUCUN modèle : il tourne sur ton PC (Python simple). Il a besoin des fichiers
data/processed/pairs_ranks_<modèle>.csv produits par le notebook Colab (baseline) sur le pairs_raw COMPLET.

Règles (la première règle qui s'applique écarte la paire) :
  not_train        le chunk n'est pas du split train (sécurité)
  non_autonome     la question contient « this passage », « the example »...
  copie_longue     la question recopie 8 mots consécutifs ou plus du passage
  copie_proportion la question est recopiée à plus de 70 % (suite de 5 mots ou plus)
  keywords_long    requête « keywords » de plus de 10 mots
  doublon          même question pour plusieurs chunks différents (ambiguë)
  egal_test        question identique à une question du jeu de test (si le fichier existe)
  rang_trop_bas    le bon chunk est classé au-delà du rang 50 (par TOUS les modèles disponibles)
On ne retire PAS les questions de rang 2 à 50 : ce sont les plus utiles pour apprendre.

Usage (depuis la racine du projet) :
    python scripts/filter_pairs.py
    python scripts/filter_pairs.py --rank-max 50 --rank-mode all --sample 30
"""
import argparse, csv, datetime, json, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data" / "chunks.jsonl"
PROC = ROOT / "data" / "processed"
RAW = PROC / "pairs_raw.jsonl"
TEST_Q = PROC / "test_queries.jsonl"
OUT = PROC / "pairs_train.jsonl"
DROPPED = PROC / "pairs_dropped.csv"
SAMPLE = PROC / "pairs_check_sample.csv"
REPORT = ROOT / "docs" / "pairs_filter_report.json"

FORBIDDEN = ["this text", "this passage", "the passage", "the code above", "the example", "the text above"]
COPY_MAX, COPY_RATIO, KW_MAX = 8, 0.70, 10


def read_jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]

def strip_anchors(t):
    return re.sub(r"\s*\{\s*#[^}]*\}", "", t)

def words(s):
    return re.findall(r"[a-z0-9_]+(?:[.\-][a-z0-9_]+)*", s.lower())

def norm_query(q):
    return " ".join(words(q))

def ngrams(ws, n):
    return {tuple(ws[i:i + n]) for i in range(len(ws) - n + 1)}

def longest_common_run(qw, pw):
    for n in range(min(len(qw), 20), 0, -1):
        if ngrams(qw, n) & ngrams(pw, n):
            return n
    return 0

def without_prefix(q):
    return re.sub(r"^\s*(how to|how do i)\s+", "", q.strip(), flags=re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rank-max", type=int, default=50)
    ap.add_argument("--rank-mode", choices=["all", "any"], default="all",
                    help="all : écarter seulement si le rang est trop bas pour TOUS les modèles ; any : pour au moins un")
    ap.add_argument("--sample", type=int, default=30, help="nombre de paires à relire à la main")
    ap.add_argument("--strict", action="store_true", help="écarter aussi les paires dont le rang est inconnu")
    args = ap.parse_args()

    chunks = {c["chunk_id"]: c for c in read_jsonl(CHUNKS)}
    last = {}
    for row in read_jsonl(RAW):
        last[row["chunk_id"]] = row                     # la dernière ligne de chaque chunk fait foi
    ok_rows = [r for r in last.values() if r["status"] == "ok"]

    # --- rangs (un fichier par modèle)
    ranks = {}                                           # modèle -> {(chunk_id, query): rang}
    for p in sorted(PROC.glob("pairs_ranks_*.csv")):
        model = p.stem.replace("pairs_ranks_", "")
        with p.open(encoding="utf-8", newline="") as f:
            ranks[model] = {(r["chunk_id"], r["query"]): int(r["rank"]) for r in csv.DictReader(f)}
    print("Fichiers de rangs trouvés :", list(ranks) or "AUCUN (règle rang_trop_bas désactivée)")

    # --- table des paires brutes
    pairs = []
    for r in ok_rows:
        for q in r["queries"]:
            pairs.append({"chunk_id": r["chunk_id"], "style": q["style"], "query": q["query"],
                          "generator": r.get("model_actual") or r.get("model_requested", "")})
    print(f"Paires brutes : {len(pairs)} (issues de {len(ok_rows)} chunks)")

    # --- questions identiques sur plusieurs chunks
    owners = defaultdict(set)
    for p in pairs:
        owners[norm_query(p["query"])].add(p["chunk_id"])
    ambiguous = {k for k, v in owners.items() if len(v) > 1}
    test_norm = set()
    if TEST_Q.exists():
        test_norm = {norm_query(t["query"]) for t in read_jsonl(TEST_Q)}
        print(f"Jeu de test trouvé : {len(test_norm)} questions (contrôle de fuite actif)")

    kept, dropped, seen_in_chunk = [], [], set()
    no_rank = 0
    for p in pairs:
        c = chunks.get(p["chunk_id"])
        q, nq = p["query"], norm_query(p["query"])
        passage = strip_anchors(c["text"]) if c else ""
        reason = None
        if c is None or c["split"] != "train":
            reason = "not_train"
        elif any(f in q.lower() for f in FORBIDDEN):
            reason = "non_autonome"
        else:
            qw, pw = words(without_prefix(q)), words(passage)
            run = longest_common_run(qw, pw)
            if run >= COPY_MAX:
                reason = "copie_longue"
            elif qw and run >= 5 and run / len(qw) >= COPY_RATIO:
                reason = "copie_proportion"
            elif p["style"] == "keywords" and len(q.split()) > KW_MAX:
                reason = "keywords_long"
            elif nq in ambiguous:
                reason = "doublon"
            elif nq in test_norm:
                reason = "egal_test"
        rk = {m: d.get((p["chunk_id"], q)) for m, d in ranks.items()}
        if reason is None and ranks:
            known = [v for v in rk.values() if v is not None]
            if not known:
                no_rank += 1
                if args.strict:
                    reason = "rang_inconnu"
            else:
                bad = [v > args.rank_max for v in known]
                if (all(bad) if args.rank_mode == "all" else any(bad)):
                    reason = "rang_trop_bas"
        if reason is None:                               # même question répétée dans le même chunk : on garde la première
            key = (p["chunk_id"], nq)
            if key in seen_in_chunk:
                reason = "doublon"
            seen_in_chunk.add(key)
        p.update({"rank": rk, "reason": reason, "run": None})
        (dropped if reason else kept).append(p)

    # --- écriture de pairs_train.jsonl
    with OUT.open("w", encoding="utf-8") as f:
        for i, p in enumerate(kept, 1):
            row = {"pair_id": f"p{i:06d}", "query": p["query"], "positive_id": p["chunk_id"],
                   "positive_text": chunks[p["chunk_id"]]["text"], "generator": p["generator"],
                   "style": p["style"]}
            for m, v in p["rank"].items():
                row[f"rank_{m}"] = v
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with DROPPED.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reason", "chunk_id", "style", "query"] + [f"rank_{m}" for m in ranks])
        for p in dropped:
            w.writerow([p["reason"], p["chunk_id"], p["style"], p["query"]] + [p["rank"].get(m) for m in ranks])

    # --- échantillon à relire à la main (M4 : vérifier 30 paires)
    rnd = random.Random(42)
    sample = rnd.sample(kept, min(args.sample, len(kept)))
    with SAMPLE.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair_check", "chunk_id", "style", "query", "extrait_du_chunk", "bonne_paire (oui/non)", "remarque"])
        for i, p in enumerate(sample, 1):
            ex = " ".join(strip_anchors(chunks[p["chunk_id"]]["text"]).split())[:300]
            w.writerow([i, p["chunk_id"], p["style"], p["query"], ex, "", ""])

    # --- rapport
    by_reason = Counter(p["reason"] for p in dropped)
    rep = {"date": datetime.date.today().isoformat(),
           "parametres": {"rank_max": args.rank_max, "rank_mode": args.rank_mode, "copy_max_mots": COPY_MAX,
                          "copy_ratio": COPY_RATIO, "keywords_max_mots": KW_MAX, "modeles_rangs": list(ranks)},
           "chunks_ok": len(ok_rows), "paires_brutes": len(pairs), "paires_gardees": len(kept),
           "paires_ecartees": len(dropped), "ecartees_par_regle": dict(by_reason),
           "gardees_par_style": dict(Counter(p["style"] for p in kept)),
           "chunks_avec_au_moins_une_paire": len({p["chunk_id"] for p in kept}),
           "paires_sans_rang_connu": no_rank}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")

    print(f"\n=== Résultat : {len(kept)} paires gardées sur {len(pairs)} ({len(dropped)} écartées) ===")
    for k, v in by_reason.most_common():
        print(f"  {k:<18} {v:>5}  ({v / len(pairs):.1%})")
    print("Gardées par style :", dict(Counter(p['style'] for p in kept)))
    print("Chunks avec au moins une paire :", rep["chunks_avec_au_moins_une_paire"], "/", len(ok_rows))
    if ranks and no_rank:
        print(f"⚠ {no_rank} paires sans rang connu : relance le notebook Colab (baseline) avec le pairs_raw complet.")
    print(f"\nFichiers : {OUT.relative_to(ROOT)} | {DROPPED.relative_to(ROOT)} | {SAMPLE.relative_to(ROOT)} | {REPORT.relative_to(ROOT)}")
    print("À toi : ouvre pairs_check_sample.csv et remplis la colonne « bonne_paire » pour les 30 paires.")


if __name__ == "__main__":
    main()
