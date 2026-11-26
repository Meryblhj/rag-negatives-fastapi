"""Test du prompt de génération sur 10 chunks (tâche M1).

Usage (PowerShell, depuis la racine du projet, venv activé) :
    $env:GEMINI_API_KEY = "ta_cle"        # ou GROQ_API_KEY pour Groq
    python scripts/prompt_test.py          # 1re fois : affiche les modèles disponibles
    $env:LLM_MODEL = "nom_du_modele"
    python scripts/prompt_test.py          # lance le test sur 10 chunks

Options : --dry-run (aucun appel réseau, pour vérifier que le script marche).
La clé API ne doit JAMAIS être écrite dans un fichier du dépôt.
"""
import json, os, re, random, sys, time, datetime
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data" / "chunks.jsonl"
PROMPT_MD = ROOT / "docs" / "prompt_generation.md"
OUT = ROOT / "docs" / "prompt_test_results.json"

PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()   # gemini | groq
MODEL = os.getenv("LLM_MODEL", "").strip()
TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.7"))
SEED = 42
PAUSE_S = 5          # pause entre deux appels (quotas gratuits par minute)
DRY = "--dry-run" in sys.argv

STYLES = {"full_question", "keywords", "how_to"}
FORBIDDEN = ["this text", "this passage", "the passage", "the code above", "the example", "the text above"]


# ----------------------------------------------------------------- données
def load_prompt() -> str:
    md = PROMPT_MD.read_text(encoding="utf-8")
    start = md.index("## Prompt") + len("## Prompt")
    end = md.index("## Exemple attendu")
    return md[start:end].strip()

def strip_anchors(text: str) -> str:
    return re.sub(r"\s*\{\s*#[^}]*\}", "", text)

def code_share(text: str) -> float:
    inside, code, total = False, 0, 0
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            inside = not inside
            continue
        if not line.strip():
            continue
        total += 1
        code += inside
    return code / total if total else 0.0

def pick_chunks():
    rows = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
    train = [r for r in rows if r["split"] == "train"]
    wc = lambda r: len(r["text"].split())
    texte = [r for r in train if code_share(r["text"]) < 0.2 and 100 <= wc(r) <= 250]
    code = [r for r in train if code_share(r["text"]) > 0.7 and wc(r) >= 60]
    court = [r for r in train if 30 <= wc(r) <= 60]
    rnd = random.Random(SEED)
    chosen = ([(r, "texte") for r in rnd.sample(texte, 4)]
              + [(r, "code") for r in rnd.sample(code, 4)]
              + [(r, "court") for r in rnd.sample(court, 2)])
    return chosen


# ----------------------------------------------------------------- appels LLM
def api_key() -> str:
    name = "GEMINI_API_KEY" if PROVIDER == "gemini" else "GROQ_API_KEY"
    key = os.getenv(name, "")
    if not key:
        sys.exit(f"Clé manquante. Dans PowerShell : $env:{name} = \"ta_cle\"")
    return key

def list_models():
    key = api_key()
    if PROVIDER == "gemini":
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
                         headers={"x-goog-api-key": key}, timeout=30)
        r.raise_for_status()
        return sorted(m["name"].replace("models/", "") for m in r.json().get("models", [])
                      if "generateContent" in m.get("supportedGenerationMethods", []))
    r = requests.get("https://api.groq.com/openai/v1/models",
                     headers={"Authorization": f"Bearer {key}"}, timeout=30)
    r.raise_for_status()
    return sorted(m["id"] for m in r.json().get("data", []))

def call_llm(prompt: str) -> str:
    if DRY:
        return json.dumps({"queries": [
            {"style": "full_question", "query": "How can I add extra responses to my API documentation?"},
            {"style": "keywords", "query": "openapi extra response status model"},
            {"style": "how_to", "query": "how to document another status code in the schema"}]})
    key = api_key()
    if PROVIDER == "gemini":
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                          headers={"x-goog-api-key": key},
                          json={"contents": [{"parts": [{"text": prompt}]}],
                                "generationConfig": {"temperature": TEMPERATURE,
                                                     "responseMimeType": "application/json"}},
                          timeout=90)
    else:
        r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                          headers={"Authorization": f"Bearer {key}"},
                          json={"model": MODEL, "temperature": TEMPERATURE,
                                "messages": [{"role": "user", "content": prompt}],
                                "response_format": {"type": "json_object"}},
                          timeout=90)
    if r.status_code == 429:
        sys.exit("Quota atteint (429). Attends quelques minutes ou passe au plan B (autre fournisseur / Qwen).")
    if not r.ok:
        sys.exit(f"Erreur {r.status_code} du fournisseur ({PROVIDER}, modèle {MODEL}) :\n{r.text[:600]}")
    data = r.json()
    if PROVIDER == "gemini":
        return data["candidates"][0]["content"]["parts"][0]["text"]
    return data["choices"][0]["message"]["content"]


# ----------------------------------------------------------------- contrôles automatiques
def words(s):  return re.findall(r"[a-z0-9_]+(?:[.\-][a-z0-9_]+)*", s.lower())

def ngrams(ws, n):  return {tuple(ws[i:i + n]) for i in range(len(ws) - n + 1)}

def check(passage: str, raw: str, kind: str) -> dict:
    res = {"json_valide": False, "trois_styles": False, "pas_de_copie": None, "autonome": None,
           "alertes": [], "queries": []}
    try:
        data = json.loads(re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip())
        queries = data["queries"]
        res["json_valide"] = True
    except Exception:
        res["alertes"].append("JSON invalide")
        return res
    res["queries"] = queries
    if queries == []:
        res["alertes"].append("liste vide (règle 7 respectée)")
        res["trois_styles"] = res["pas_de_copie"] = res["autonome"] = None
        return res
    by_style = {q.get("style"): q.get("query", "") for q in queries}
    res["trois_styles"] = set(by_style) == STYLES and len(queries) == 3
    if not res["trois_styles"]:
        res["alertes"].append(f"styles obtenus : {sorted(map(str, by_style))}")
    fq, kw, ht = by_style.get("full_question", ""), by_style.get("keywords", ""), by_style.get("how_to", "")
    if fq and not fq.strip().endswith("?"):  res["alertes"].append("full_question sans '?'")
    if kw and ("?" in kw or not 3 <= len(kw.split()) <= 7):
        res["alertes"].append("keywords : 3 à 7 mots sans '?' non respecté")
    if ht and not ht.lower().startswith(("how to", "how do i")):
        res["alertes"].append("how_to ne commence pas par 'how to' / 'how do I'")
    pg = ngrams(words(passage), 5)
    def sans_prefixe(qtxt):
        return re.sub(r"^\s*(how to|how do i)\s+", "", qtxt.strip(), flags=re.I)
    copies = [q["query"] for q in queries if ngrams(words(sans_prefixe(q.get("query", ""))), 5) & pg]
    res["pas_de_copie"] = not copies
    if copies: res["alertes"].append(f"copie ≥5 mots consécutifs : {copies}")
    bad = [q["query"] for q in queries if any(f in q.get("query", "").lower() for f in FORBIDDEN)]
    res["autonome"] = not bad
    if bad: res["alertes"].append(f"formule non autonome : {bad}")
    if kind == "code":
        tech = [q["query"] for q in queries if re.search(r"`|\b\w+_\w+\b|\bline \d+", q.get("query", ""))]
        if tech: res["alertes"].append(f"à relire (nom technique ?) : {tech}")
    return res


# ----------------------------------------------------------------- main
def main():
    if not DRY and not MODEL:
        print(f"Fournisseur : {PROVIDER}. Modèles disponibles avec ta clé :")
        for m in list_models():
            print("  -", m)
        print("\nChoisis-en un (vérifie dans la console du fournisseur qu'il est gratuit et ses quotas), puis :")
        print('  $env:LLM_MODEL = "nom_du_modele"   puis relance le script.')
        return
    prompt_tpl = load_prompt()
    results = []
    mark = lambda v: "—" if v is None else ("✅" if v else "❌")
    for i, (r, kind) in enumerate(pick_chunks(), 1):
        passage = strip_anchors(r["text"])
        prompt = prompt_tpl.replace("{chunk_text}", passage)
        raw = call_llm(prompt)
        c = check(passage, raw, kind)
        results.append({"n": i, "chunk_id": r["chunk_id"], "page": r["page"], "type": kind,
                        "words": len(r["text"].split()), "raw_output": raw, "checks": c})
        print(f"\n=== {i}/10  {r['chunk_id']}  ({kind}, {len(r['text'].split())} mots)  {r['page']}")
        print("Extrait :", passage[:160].replace("\n", " "), "...")
        for q in c["queries"]:
            print(f"   [{q.get('style')}] {q.get('query')}")
        for a in c["alertes"]:
            print("   ⚠", a)
        if not DRY and i < 10:
            time.sleep(PAUSE_S)
    meta = {"provider": PROVIDER, "model": MODEL or "dry-run", "temperature": TEMPERATURE,
            "date": datetime.date.today().isoformat(), "seed_tirage": SEED}
    OUT.write_text(json.dumps({"meta": meta, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n\n| # | chunk_id | Type | JSON valide | 3 styles | Pas de copie | Autonome | Problème observé |")
    print("|---|---|---|---|---|---|---|---|")
    for x in results:
        c = x["checks"]
        print(f"| {x['n']} | {x['chunk_id']} | {x['type']} | {mark(c['json_valide'])} | {mark(c['trois_styles'])} "
              f"| {mark(c['pas_de_copie'])} | {mark(c['autonome'])} | {'; '.join(c['alertes'])[:80]} |")
    print(f"\nRésultats enregistrés dans {OUT.relative_to(ROOT)}")
    print("Paramètres à noter dans le rapport :", meta)
    print("Les contrôles automatiques ne remplacent pas ta lecture : relis chaque question.")

if __name__ == "__main__":
    main()