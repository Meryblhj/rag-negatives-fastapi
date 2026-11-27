"""Génération des paires (question, passage) avec un LLM : tâche M3.

Lit les chunks du split `train` (40 mots ou plus), envoie chacun au LLM avec le prompt de
docs/prompt_generation.md, et enregistre le résultat dans data/processed/pairs_raw.jsonl
(une ligne par chunk, sauvegardée immédiatement).

Le script REPREND tout seul : les chunks déjà traités sont ignorés. Si le quota est atteint
ou si le PC s'éteint, il suffit de le relancer plus tard.

Usage (PowerShell, depuis la racine du projet, venv activé) :
    $env:GEMINI_API_KEY = "ta_cle"
    $env:LLM_MODEL = "gemini-3.5-flash-lite"
    python scripts/generate_pairs.py --limit 5          # petit test
    python scripts/generate_pairs.py --max-calls 450    # génération (limite par jour)

Variables facultatives : LLM_PROVIDER (gemini|groq), LLM_TEMPERATURE (0.3), LLM_RPM (15).
La clé API ne doit JAMAIS être écrite dans un fichier du dépôt.
"""
import argparse, datetime, json, os, random, re, sys, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data" / "chunks.jsonl"
PROMPT_MD = ROOT / "docs" / "prompt_generation.md"
OUT = ROOT / "data" / "processed" / "pairs_raw.jsonl"
OUT_DRY = ROOT / "data" / "processed" / "pairs_raw_dryrun.jsonl"

MIN_WORDS = 40
SEED = 42
STYLES = {"full_question", "keywords", "how_to"}

PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()
MODEL = os.getenv("LLM_MODEL", "").strip()
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))
RPM = float(os.getenv("LLM_RPM", "15"))          # requêtes par minute autorisées
MIN_INTERVAL = 60.0 / RPM * 1.2                    # marge de 20 %


# ------------------------------------------------------------------ outils
def load_prompt() -> str:
    md = PROMPT_MD.read_text(encoding="utf-8")
    start = md.index("## Prompt") + len("## Prompt")
    return md[start:md.index("## Exemple attendu")].strip()

def strip_anchors(text: str) -> str:
    return re.sub(r"\s*\{\s*#[^}]*\}", "", text)

def api_key() -> str:
    name = "GEMINI_API_KEY" if PROVIDER == "gemini" else "GROQ_API_KEY"
    key = os.getenv(name, "")
    if not key:
        sys.exit(f'Clé manquante. Dans PowerShell : $env:{name} = "ta_cle"')
    return key

def parse_queries(raw: str):
    """Renvoie la liste des requêtes, ou None si le format est invalide."""
    try:
        data = json.loads(re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip())
        queries = data["queries"]
        if not isinstance(queries, list):
            return None
        for q in queries:
            if q.get("style") not in STYLES or not str(q.get("query", "")).strip():
                return None
        return [{"style": q["style"], "query": q["query"].strip()} for q in queries]
    except Exception:
        return None


# ------------------------------------------------------------------ appel LLM
FAKE_COUNTER = {"n": 0}

def call_once(prompt: str, dry: bool):
    """Un appel. Renvoie (code_http, texte, modele_reel, message)."""
    if dry:
        FAKE_COUNTER["n"] += 1
        fake = {"queries": [
            {"style": "full_question", "query": f"How can I do thing number {FAKE_COUNTER['n']}?"},
            {"style": "keywords", "query": f"fake keywords {FAKE_COUNTER['n']} example"},
            {"style": "how_to", "query": f"how to do fake thing {FAKE_COUNTER['n']}"}]}
        return 200, json.dumps(fake), "dry-run", ""
    key = api_key()
    try:
        if PROVIDER == "gemini":
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                headers={"x-goog-api-key": key},
                json={"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"temperature": TEMPERATURE,
                                           "responseMimeType": "application/json"}},
                timeout=90)
        else:
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": MODEL, "temperature": TEMPERATURE,
                      "messages": [{"role": "user", "content": prompt}],
                      "response_format": {"type": "json_object"}},
                timeout=90)
    except requests.RequestException as e:
        return 0, "", "", f"erreur réseau : {e}"
    if r.status_code != 200:
        return r.status_code, "", "", r.text[:300]
    data = r.json()
    try:
        if PROVIDER == "gemini":
            return 200, data["candidates"][0]["content"]["parts"][0]["text"], data.get("modelVersion", ""), ""
        return 200, data["choices"][0]["message"]["content"], data.get("model", ""), ""
    except (KeyError, IndexError):
        return 200, "", "", f"réponse sans texte (bloquée ?) : {str(data)[:300]}"


class QuotaStop(Exception):
    pass

class FatalError(Exception):
    pass


def call_with_retries(prompt: str, dry: bool, counter: dict):
    """Gère les erreurs temporaires. Compte chaque appel dans counter['calls']."""
    waits_429, waits_5xx = [65, 120], [10, 30, 60]
    while True:
        counter["calls"] += 1
        code, text, real, msg = call_once(prompt, dry)
        if code == 200:
            return text, real, msg
        if code == 429:
            if not waits_429:
                raise QuotaStop("Quota atteint (par minute ou par jour).")
            w = waits_429.pop(0)
            print(f"   429 (quota). Pause de {w} s puis nouvel essai...")
            time.sleep(w)
            continue
        if code == 0 or code >= 500:
            if not waits_5xx:
                raise FatalError(f"Le fournisseur ne répond pas ({code}) : {msg}")
            w = waits_5xx.pop(0)
            print(f"   Erreur temporaire ({code}). Pause de {w} s puis nouvel essai...")
            time.sleep(w)
            continue
        raise FatalError(f"Erreur {code} du fournisseur ({PROVIDER}, modèle {MODEL}) :\n{msg}")


# ------------------------------------------------------------------ main
def read_rows(path: Path):
    rows = []
    if path.exists():
        for l in path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                rows.append(json.loads(l))
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="traiter au plus N nouveaux chunks")
    ap.add_argument("--max-calls", type=int, default=450, help="nombre maximum d'appels API pour cette exécution")
    ap.add_argument("--dry-run", action="store_true", help="aucun appel réseau (test du script)")
    args = ap.parse_args()
    dry = args.dry_run
    out = OUT_DRY if dry else OUT
    if not dry and not MODEL:
        sys.exit('Modèle manquant. Dans PowerShell : $env:LLM_MODEL = "gemini-3.5-flash-lite"')

    rows = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    todo_all = [r for r in rows if r["split"] == "train" and len(r["text"].split()) >= MIN_WORDS]
    random.Random(SEED).shuffle(todo_all)      # ordre mélangé : un arrêt en cours de route reste représentatif
    done_ids = {r["chunk_id"] for r in read_rows(out) if r["status"] in ("ok", "empty")}
    todo = [r for r in todo_all if r["chunk_id"] not in done_ids]
    print(f"Chunks train de {MIN_WORDS} mots ou plus : {len(todo_all)} | déjà traités : {len(done_ids)} | restants : {len(todo)}")
    if args.limit is not None:
        todo = todo[:args.limit]
    if not todo:
        print("Rien à faire."); summary(out); return

    prompt_tpl = load_prompt()
    out.parent.mkdir(parents=True, exist_ok=True)
    counter = {"calls": 0}
    last_call = 0.0
    t0 = time.time()
    stopped = None
    n_new = 0
    for i, r in enumerate(todo, 1):
        if counter["calls"] >= args.max_calls:
            stopped = f"Limite de {args.max_calls} appels atteinte pour cette exécution."
            break
        passage = strip_anchors(r["text"])
        prompt = prompt_tpl.replace("{chunk_text}", passage)
        row = {"chunk_id": r["chunk_id"], "page": r["page"], "status": None, "queries": [], "raw": "",
               "provider": PROVIDER, "model_requested": MODEL or "dry-run", "model_actual": "",
               "temperature": TEMPERATURE, "date": datetime.datetime.now().isoformat(timespec="seconds")}
        try:
            for attempt in (1, 2):                       # 2e essai seulement si le JSON est invalide
                if not dry:
                    wait = MIN_INTERVAL - (time.time() - last_call)
                    if wait > 0:
                        time.sleep(wait)
                text, real, msg = call_with_retries(prompt, dry, counter)
                last_call = time.time()
                row["raw"], row["model_actual"] = text, real
                queries = parse_queries(text)
                if queries is not None:
                    row["queries"] = queries
                    row["status"] = "ok" if queries else "empty"
                    break
                row["status"] = "invalid_json"
        except QuotaStop as e:
            stopped = str(e)
            break
        except FatalError as e:
            stopped = f"ARRÊT : {e}"
            break
        with out.open("a", encoding="utf-8") as f:       # sauvegarde immédiate
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        n_new += 1
        elapsed = time.time() - t0
        eta = elapsed / n_new * (len(todo) - n_new) / 60
        print(f"[{n_new}/{len(todo)}] {r['chunk_id']}  {row['status']:<12} {len(row['queries'])} requêtes"
              f"  | appels : {counter['calls']} | reste ≈ {eta:.0f} min")
    if stopped:
        if stopped.startswith("ARRÊT"):
            print(f"\n{stopped}\nCorrige ce problème puis relance : le progrès est sauvegardé, le script reprendra là où il s'est arrêté.")
        else:
            print(f"\n{stopped}\nLe progrès est sauvegardé. Relance le script plus tard (demain si c'est le quota par jour) : il reprendra là où il s'est arrêté.")
    summary(out)

def summary(out: Path):
    last = {}
    for r in read_rows(out):
        last[r["chunk_id"]] = r                          # la dernière ligne de chaque chunk fait foi
    ok = [r for r in last.values() if r["status"] == "ok"]
    print("\n--- Bilan (fichier", out.relative_to(ROOT), ")---")
    print("chunks ok :", len(ok), "| listes vides :", sum(r["status"] == "empty" for r in last.values()),
          "| JSON invalides :", sum(r["status"] == "invalid_json" for r in last.values()))
    print("paires (requêtes) obtenues :", sum(len(r["queries"]) for r in ok))
    models = sorted({r["model_actual"] for r in last.values() if r["model_actual"]})
    print("modèle(s) réellement utilisé(s) :", models)

if __name__ == "__main__":
    main()
