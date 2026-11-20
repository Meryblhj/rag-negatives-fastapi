# Fine-tuning d'embeddings : Python / FastAPI

Projet universitaire de Deep Learning — Master ADIA, Université Ibnou Zohr
(Pr. Anass Garbaz). Comparer les embeddings zero-shot, le fine-tuning avec
négatifs in-batch et le fine-tuning avec hard negatives, sur un même protocole
de recherche documentaire. Le modèle principal est `intfloat/e5-small-v2`.

Le dépôt contient la préparation du corpus. Aucun entraînement, score de
retrieval ou jeu de requêtes annotées n'est présenté comme déjà réalisé.

## Architecture

```text
scripts/
  extract_docs.py     # audit local ; téléchargement optionnel des sources manquantes
  clean_docs.py       # HTML/Markdown, bruit, directives, exemples docs_src
  create_chunks.py    # structure, budgets, continuité du code, split par familles de pages
  quality.py          # validation, doublons, fuites, tests de régression intégrés
  pipeline.py         # exécution locale dans le bon ordre
data/
  raw/               # sources originales et 487 exemples Python ; ignorés par Git
  cleaned/           # 152 documents structurés
  chunks.jsonl       # corpus avec métadonnées et splits
docs/
  cleaning_report.json
  chunking_report.json
  quality_report.json
  audit_refactorisation.md
  Plan_de_projet_RAG.pdf
  ai_usage.md
  contributions.md
src/                 # configuration et métriques des futurs essais
notebooks/
  00_setup.ipynb      # préparation Colab/Kaggle et essais de chargement des modèles
requirements.txt
```

Les cinq scripts constituent le pipeline. Les trois modules `src/` sont
conservés pour le notebook existant et les expériences futures. Le plan PDF
et les documents d'équipe sont préservés.

## Installation et exécution sous Windows

Pour l'environnement complet épinglé : Python 3.12 ou ultérieur ; validation
effectuée sous Windows avec Python 3.14.0. L'ouverture du JSONL seul ne nécessite
que la bibliothèque standard. Depuis la racine du dépôt, dans PowerShell :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Le pipeline utilise uniquement les fichiers locaux et le tokenizer en cache.
Pour une nouvelle machine, télécharger une seule fois les petits fichiers
du tokenizer, sans charger les poids du modèle :

```powershell
.\.venv\Scripts\python.exe -c "from transformers import BertTokenizer; BertTokenizer.from_pretrained('intfloat/e5-small-v2', revision='ffb93f3bd4047442299a41ebb6fa998a38507c52')"
```

Puis, pour vérifier la livraison sans sources brutes :

```powershell
.\.venv\Scripts\python.exe scripts/quality.py --corpus-only
.\.venv\Scripts\python.exe scripts/quality.py --self-test
```

Les chemins sont calculés depuis les fichiers Python, indépendamment du dossier
courant. Pour reconstruire W1–W5, il faut d'abord récupérer la copie complète
de `data/raw/`, puis lancer `scripts/pipeline.py`. Les étapes peuvent aussi
être exécutées séparément, dans cet ordre :

```powershell
.\.venv\Scripts\python.exe scripts/extract_docs.py
.\.venv\Scripts\python.exe scripts/clean_docs.py
.\.venv\Scripts\python.exe scripts/create_chunks.py
.\.venv\Scripts\python.exe scripts/quality.py
```

La première commande vérifie les sources sans les modifier. Pour reconstruire un
corpus sur une autre machine, fournir la même copie de `data/raw/` et comparer
ses empreintes avec `docs/quality_report.json`. Les sources originales venaient
de branches / versions de documentation mouvantes ; les manifestes ne permettent
pas de retrouver à eux seuls exactement leur ancien état distant.

Pour acquérir volontairement de nouvelles sources manquantes :

```powershell
.\.venv\Scripts\python.exe scripts/extract_docs.py --download-missing --fastapi-ref COMMIT_FASTAPI
```

Remplacer `COMMIT_FASTAPI` par une référence précise, idéalement un SHA immuable.
Cette commande télécharge une archive FastAPI et les pages Python manquantes ;
elle ne remplace pas les originaux existants. La lancer dans un corpus partiel
peut mélanger des versions. Ce chemin réseau n'a pas été exécuté pendant l'audit.

Dépendances du corpus : BeautifulSoup et Transformers. NumPy, PyTorch et
Sentence Transformers restent déclarés pour le notebook existant. Les extras
`train`, Datasets et Accelerate sont déclarés pour préparer le Trainer.
Les clients LLM et FAISS restent optionnels. Les versions principales sont
épinglées à celles testées ; ce fichier n'est pas un verrou transitif complet.

## Utiliser la livraison sans relancer W1–W5

Le fichier indispensable est `data/chunks.jsonl` : **776 passages train et
134 passages test**. Il se lit sans GPU, sans tokenizer, sans source brute et
sans exécuter le pipeline. Livrer aussi `docs/chunking_report.json` (partition
et familles), `docs/quality_report.json` (empreintes et provenance), ce README
et les mentions de licence dans `docs/audit_refactorisation.md`.
`data/cleaned/` est recommandé pour retrouver les blocs complets ;
`line_start` et `line_end` sont relatifs au bloc original, pas au fichier entier.

```python
import json
from pathlib import Path

corpus_path = Path("data/chunks.jsonl")  # ou un chemin absolu fourni par le membre
chunks = [json.loads(line) for line in corpus_path.read_text(encoding="utf-8").splitlines()]
by_id = {c["chunk_id"]: c for c in chunks}
train = [c for c in chunks if c["split"] == "train"]
test = [c for c in chunks if c["split"] == "test"]
assert len(by_id) == 910 and len(train) == 776 and len(test) == 134
```

Pour un contrôle de la livraison avec le tokenizer E5 en cache, sans sources
brutes ni modification des sorties :

```powershell
.\.venv\Scripts\python.exe scripts/quality.py --corpus-only
```

Sous Linux, les commandes équivalentes utilisent `python3` et
`.venv/bin/python`. Les chemins stockés sont POSIX relatifs. L'exécution native
Linux et une installation vierge n'ont pas été testées ; une copie de la
livraison sans `data/raw/` a été testée sous Windows depuis un autre dossier.

Le corpus et les cinq scripts sont actuellement **non suivis par Git**, mais
non ignorés. Un clone du commit actuel ne les récupère pas. Après validation
du groupe, les inclure explicitement dans le futur commit avec les rapports,
les documents et les changements de `src/`. Ne pas ajouter `.cache/`, `.venv/`,
les sauvegardes ni les sources brutes par accident.

La préparation de livraison a vérifié les 167 chemins à ajouter ou actualiser
sur la branche `feature/wafa-corpus-data`. Leur liste exhaustive figure à la
fin de `docs/audit_refactorisation.md`, avec les exclusions et les contrôles de
publication. Les cinq autres fichiers déjà suivis restent inchangés. Le corpus
est prêt à être livré avec ses réserves, sans changement des 910 chunks ; aucune
commande de mise en index, commit ou push n'a été exécutée lors de cette préparation.

Pour entraîner, conserver les IDs et la provenance dans les fichiers de paires,
puis fournir au Trainer uniquement les colonnes textuelles `anchor`, `positive`
et éventuellement `negative` : les IDs ne sont pas des textes d'entraînement.
Utiliser uniquement le train pour les positifs et le minage. Dédupliquer ou
pondérer les positifs identiques ; éviter deux questions avec le même positif
dans un batch MNRL. Une politique conservatrice place une seule page/famille
de quasi-doublons par batch. Les négatifs doivent exclure tous les positifs
du batch, les doublons et leurs familles. Un voisin similaire reste un
**candidat** hard negative jusqu'à vérification humaine de sa non-pertinence.

## Contrat du modèle et de l'évaluation

Les textes sont compatibles avec les tokenizers E5 et BGE testés sur les
910 passages : maxima 480 et 478 tokens respectivement, aucune troncature
à 512. Le tokenizer BGE seul a été récupéré (943 395 octets), à la révision
`5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` ; aucun poids n'a été téléchargé.
Les tokenizers produisent 314 occurrences `[UNK]` dans 114 chunks, notamment
des emojis et caractères d'arborescence. Les textes originaux sont conservés.

Respecter les conventions officielles [E5](https://huggingface.co/intfloat/e5-small-v2)
et [BGE](https://huggingface.co/BAAI/bge-small-en-v1.5) :

- E5 : `query: ` pour les questions, `passage: ` pour positifs, négatifs et index.
- BGE : `Represent this sentence for searching relevant passages: ` pour les
  questions de retrieval ; aucun préfixe sur les passages.
- Charger l'architecture de pooling du modèle publié et fixer
  `model.max_seq_length = 512`. Ajouter le préfixe une seule fois, par exemple
  avec `model.encode(texts, prompt=prefix, normalize_embeddings=True)`.
  Ne pas cumuler préfixe manuel et prompt automatique.
- Retester les budgets si l'on ajoute page/section au texte. Le contrôle actuel
  porte sur `text` avec le seul préfixe prévu, pas sur un enrichissement arbitraire.
- Les deux modèles et les sources sont anglais : figer aussi la langue des
  questions. Aucune qualité multilingue n'a été mesurée.

Les poids E5/BGE ne sont pas disponibles dans le cache local standard. Leur
inférence et la qualité du retrieval dense sont **non testées**. Le test de
Trainer/MNRL et d'index FAISS utilise des modèles/vecteurs synthétiques et ne
constitue pas une baseline zero-shot ni un résultat de fine-tuning.

Le futur `data/queries_test.jsonl` (non créé ici) peut contenir `query_id`,
`query`, `source_page`, `relevant_chunk_ids` (liste non vide) et l'identifiant
de version du corpus. Il faut au moins 50 vraies questions revues, distinctes
des questions train ; les deux questions simulées du test temporaire ne sont
pas des annotations. Vérifier à la génération les IDs, les recouvrements de
questions, leur proximité sémantique et leur provenance.

Pour le protocole principal proposé, chercher dans **les 910 passages** avec
des questions élaborées depuis les pages test. Les passages train servent
aussi de candidats ; s'ils répondent à une question test, les annoter également
comme pertinents. Indexer le texte test à l'inférence n'est pas, à lui seul,
une fuite : interdire son utilisation pour ajuster les poids, générer les
paires, miner les négatifs ou choisir des paramètres via les annotations test.

Une recherche limitée aux **134 passages test** mesure une tâche fermée plus
restreinte, avec moins de distracteurs. Elle est possible mais ses scores ne
sont pas comparables à ceux obtenus sur 910 candidats. Figer l'univers avant
l'annotation et garder exactement le même pour zero-shot, in-batch et hard
negatives. Prévoir un ensemble de développement issu du train pour le réglage.

`src.metrics.evaluate` accepte un ID ou une collection d'IDs pertinents par
question et renvoie Recall@K, MRR@K et nDCG@K binaires. Recall mesure la fraction
des passages pertinents retrouvés, pas seulement la présence d'un succès.
Les anciennes clés `MRR` et `nDCG@10` restent disponibles. Les métriques ont été
testées sur des exemples calculables à la main, sans score attribué au modèle.

## Contrat des données et reproductibilité

Chaque ligne de `data/chunks.jsonl` contient :

- `chunk_id` : SHA-256 tronqué de la page et de la position, déterministe.
- `page` : chemin relatif POSIX sous `data/cleaned/`.
- `section` : titres des sections représentées.
- `text` : texte structuré et blocs Markdown.
- `split` : `train` ou `test`.
- `code_fragments` : identifiant du bloc original, numéro et nombre de fragments,
  plages de lignes, indicateur de continuité et contexte des sorties de console.

Un changement du corpus peut modifier la position des chunks : figer ensemble
le JSONL, les rapports et les annotations avant toute expérience.

Les sorties annotées de console restent des sorties, sans obligation d'être
du Python exécutable isolément.

Les budgets sont de **300 mots et 480 tokens**, tokens spéciaux et préfixe E5
`passage: ` inclus. Le préfixe est compté mais n'est pas enregistré dans
`text` ; l'ajouter lors de l'encodage. Les grands blocs privilégient les limites
des fonctions/classes/instructions, puis les fins d'instructions logiques.
Un fragment peut nécessiter le contexte des fragments voisins. Une ligne trop
longue entraîne une erreur explicite, jamais une troncature silencieuse.

Seed **42**, cible **20 % des pages** en test. Les composantes de pages liées par
des répétitions restent ensemble. W5 préserve les affectations existantes ; un
conflit ou une nouvelle page exige une revue explicite. Le taux de chunks test peut différer de
20 %. La répétition est recherchée par égalité exacte, normalisation des espaces
et de la casse, Jaccard de 5-grammes de mots ≥ 0,80 pour les chunks d'au moins
30 mots, et fenêtres identiques de 50 mots dans les pages complètes.
Un contrôle complémentaire recherche les passages contenus dans des chunks
différents (au moins 25 5-grammes communs et couverture ≥ 0,80) ainsi que le code
identique normalisé par espaces et AST, à partir de 20 mots.
Les doublons sont conservés avec leur contexte. Ces contrôles lexicaux ne
garantissent pas l'indépendance sémantique.

La validation approfondie a aussi trouvé **sept petits blocs de code exacts
communs aux splits**, sous le seuil précédent de 20 mots. Six sont des
commandes/configurations ou exemples génériques ; le septième est une route
FastAPI complète de 15 mots, commune à Path Params et OpenTelemetry. Ils sont
maintenant listés dans `cross_split_extended_audit.short_shared_code`.
La partition reste inchangée. Ne pas traiter une question sur cette route
recopiée comme un test de contenu inédit : l'écarter de ce sous-ensemble ou
signaler explicitement le recouvrement et annoter toutes les réponses pertinentes.

Les sept exclusions sont désormais (la septième a été justifiée pendant W5) :

```text
fastapi/release-notes.txt
fastapi/external-links.txt
fastapi/fastapi-people.txt
fastapi/how-to/testing-database.txt
fastapi/newsletter.txt
fastapi/help-fastapi.txt
fastapi/_llm-test.txt
```

Les originaux et les pages nettoyées correspondantes restent présents.

## Résultats locaux du contrôle qualité

| Mesure | Référence initiale | W5 validé |
|---|---:|---:|
| Documents nettoyés | 152 | 152 |
| Documents exclus | 6 | 7 |
| Pages utilisées | 146 | 145 |
| Chunks | 856 | 910 |
| Chunks train / test | 691 / 165 | 776 / 134 |
| Pages train / test | 117 / 29 | 116 / 29 |
| Paires de pages répétées traversant les splits, selon les critères ci-dessus | 4 | 0 |

W5 passe de 923 à 910 chunks : huit chunks de traduction exclus et cinq
chunks inutiles évités après normalisation des inclusions Base64. Seules
Stream Data, Modules et Exceptions ont été redécoupées ; le seul document
nettoyé modifié est Stream Data. Aucun original n'a été supprimé.

Le nombre de chunks change avec la conservation des titres et des références
aux exemples, le découpage structurel et le budget incluant le préfixe E5.
Aucun nombre cible de chunks n'a été imposé.

Les rapports de nettoyage confirment 487 fichiers Python locaux, **454 inclusions docs_src
résolues**, 989 blocs de code techniques conservés, dont 59 divisés avec continuité.
Les 487 exemples passent l'analyse syntaxique Python. Maximum observé :
300 mots et 480 tokens. Aucun chunk vide, ID dupliqué, délimiteur déséquilibré,
contenu nettoyé perdu/réordonné ou fuite détectée au-dessus des seuils
principaux. Les sept petits extraits communs décrits plus haut restent une
réserve explicite pour les futures annotations.
Les 641 fichiers bruts restent identiques à la sauvegarde initiale.

Les 14 groupes de chunks exactement identiques (67 occurrences supplémentaires),
23 paires presque identiques et 18 paires de pages partageant des fenêtres de
50 mots sont conservés. Les 15 chunks de moins de 30 mots sont signalés, pas
supprimés. Les pages OAuth2 Scopes, SQL Databases et Stream Data sont contrôlées
avec les mêmes règles et placées en train dans ce split.

Douze groupes de tests de régression passent via `quality.py --self-test`.
Le pipeline complet avait été testé pendant la refactorisation. W5 relance
les contrôles existants et une correction ciblée, sans réexécuter l'extraction
ou le pipeline complet. Les autres chunks et toutes les affectations des pages
sont inchangés. La correction est idempotente et le rapport est reproductible.
Les contrôles s'arrêtent avec une erreur si une contrainte
structurelle, de budget, de continuité ou de split échoue.

## Rapports et limites connues

- `cleaning_report.json` : statistiques et chemins/options des 454 inclusions.
  Les indications `ln[]` et `hl[]` sont conservées dans le rapport ; le code
  complet est inclus pour préserver le contexte ; les grandes valeurs Base64
  sont remplacées par un marqueur explicite, avec originaux conservés.
- `chunking_report.json` : blocs divisés, plages de lignes, familles et pages test.
- `quality_report.json` : statistiques, empreintes des sources et du tokenizer,
  doublons détaillés, erreurs et limites.

Un extrait `../../fastapi/openapi/docs.py ln[9:24] hl[18:24]` référencé dans
`how-to/configure-swagger-ui` n'existe pas localement. Son chemin et sa plage
restent visibles avec la mention « Source excerpt unavailable locally » ;
le contenu n'a pas été inventé. La vérification du
[code officiel](https://raw.githubusercontent.com/fastapi/fastapi/master/fastapi/openapi/docs.py)
confirme le symbole `swagger_ui_default_parameters`, avec des lignes décalées.
La lacune concerne l'énumération des valeurs par défaut ; les trois exemples
locaux de configuration restent disponibles. Ne pas construire une vérité
terrain exhaustive sur ces valeurs à partir de cette seule page.
Les directives `:::` deviennent des références
API et listes de membres, sans prétendre extraire les docstrings absentes.

`fastapi/_llm-test.txt` contient des tests de traduction et des exemples
artificiels, sans objectif d'apprentissage de l'API. W5 exclut ses huit chunks
de la recherche, tout en gardant les fichiers brut et nettoyé. Les exemples docs_src
n'avaient pas de manifeste de téléchargement : leurs empreintes sont
enregistrées sans inventer de date ou de commit source.

La revue W5 des 16 exemples distincts divisés valide 59 blocs / 145 fragments :
les instructions Python restent lisibles ; les sorties de console portent
la commande qui les produit. Aucun fragment problématique ne reste selon
cette revue, qui ne constitue pas une mesure de performance retrieval.
Les doublons de chunks exacts et proches sont des réutilisations pédagogiques
au sein du train. Les passages communs aux pages concernent 14 paires train/train
et quatre paires test/test ; aucune de ces paires ne traverse les ensembles.
Ce bilan des passages longs ne supprime pas les sept recouvrements courts.
Lors de la génération des paires d'entraînement, éviter de surpondérer les
67 répétitions exactes. Pour l'évaluation, annoter tous les passages pertinents
si plusieurs répondent à une même question.
Les exemples avec marqueur Base64 nécessitent le fichier brut pour être exécutés.
Le notebook de setup charge des modèles et
peut nécessiter des téléchargements ; il n'a pas été exécuté pendant cet audit.
Le PDF du plan est préservé, sans extraction de son contenu.

## Suite des expériences

1. Valider puis figer le corpus, ses empreintes et ses splits.
2. Générer les paires avec un LLM à partir de pages train uniquement ; conserver
   modèle, prompt, provenance, chunk positif et paramètres de génération.
3. Préparer au moins **50 requêtes annotées d'évaluation**, distinctes des
   questions train, à partir de pages test. Revoir manuellement leur pertinence.
4. Mesurer la baseline zero-shot E5, avec `query: ` et `passage: `.
5. Comparer in-batch et hard negatives avec les mêmes paires et le même protocole.
   Extraire les hard negatives du train, sans utiliser les annotations test.
6. Rapporter Recall@k, MRR et nDCG avec les métriques existantes, en documentant
   le budget, les seeds et les limites.

## Équipe et Git

| Membre | Responsabilité prévue |
|---|---|
| Wafa Lotfy | Corpus et données |
| Maryem Mahtaj | Paires LLM et baseline |
| Kamal Lotfi | Code commun et in-batch |
| Soufiane Tidrarini | Hard negatives |
| Ayoub Touabi | Test et évaluation |

Compléter `docs/contributions.md` et `docs/ai_usage.md` avec les contributions
réelles. Les environnements, caches, sauvegardes et sources brutes sont ignorés
par Git ; les nettoyages, le JSONL et les rapports restent partageables.
Aucun commit ni push n'a été effectué.

Les notices MIT de FastAPI et PSF / Zero-Clause BSD de Python sont reproduites
avec leurs sources officielles dans `docs/audit_refactorisation.md`. Elles
accompagnent les extraits redistribués et ne définissent pas la licence du
code original du groupe, qui reste à choisir collectivement.
