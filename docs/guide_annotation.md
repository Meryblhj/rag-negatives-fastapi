# Guide d'annotation du jeu de test (A1)

Ce guide définit le protocole de rédaction, de contrôle et de validation du jeu de test avant son gel au jalon **J2**.  
Pour distinguer l'origine des règles : **[Plan]** désigne une exigence de `docs/Plan_de_projet_RAG.pdf`, **[Code]** une convention du dépôt existant (`config.yaml`, `scripts/`, `src/`) et **[Reco]** une recommandation méthodologique.

## 1. Objectif

- **[Plan]** Évaluer de manière indépendante trois configurations — baseline sans fine-tuning, fine-tuning *in-batch* et fine-tuning *hard negatives* — sur des pages jamais vues à l'entraînement.
- **[Plan]** Rédiger les questions **à la main** sans utiliser le LLM qui a généré les paires d'entraînement, afin d'éviter un biais de style ou de distribution en faveur des modèles fine-tunés.

## 2. Qu'est-ce qu'une bonne question de test ?

- **[Reco]** **Langue uniforme :** rédiger toutes les questions en **anglais**, conformément à la langue de la documentation Python/FastAPI et au modèle configuré (`config.yaml` / `src/config.py`), en gardant une langue homogène sur tout le jeu de test.
- **[Plan]** **Volume cible :** rédiger environ **60 questions** candidates pour pouvoir écarter les cas ambigus après relecture tout en conservant **au moins 50 questions** validées.
- **[Plan / Reco]** **Réalisme et précision :** formuler un besoin concret de développeur (tâche, comportement d'API, paramètre, erreur), suffisamment précis pour appeler une réponse ciblée (éviter les questions vagues de type *"What is FastAPI?"*).
- **[Plan / Reco]** **Autonomie et vérifiabilité :** la question doit être compréhensible sans voir le passage (proscrire *"this passage"*, *"the code above"*, *"the example"*) et trouver une réponse directe dans le texte.
- **[Plan / Reco]** **Reformulation sans interdire les termes techniques :** ne pas recopier de longues phrases ou séquences mot pour mot du passage source afin de tester la recherche sémantique ; l'emploi de la terminologie technique normale (noms de classes, paramètres, méthodes, concepts HTTP/FastAPI) reste autorisé.

## 3. Sélection du passage de référence (`gold_chunk_id`) et contrat de données

- **[Plan]** **Séparation stricte par page :** les questions doivent provenir uniquement des passages issus des pages `TEST`, identifiés dans `data/chunks.jsonl` par `split == "test"`.
- **[Code / Reco]** Ne pas piocher directement dans `data/cleaned/`, qui conserve aussi des pages exclues du corpus de recherche ; vérifier chaque passage directement dans `data/chunks.jsonl`.
- **[Plan]** **Univers de recherche complet :** à l'évaluation, la recherche s'effectue sur **l'ensemble des chunks** de `data/chunks.jsonl` (`train` + `test`), et non sur les seuls chunks `test`.
- **[Plan / Code]** **Chemin et contrat de données (`data/processed/test_queries.jsonl`) :** le fichier est attendu dans `data/processed/test_queries.jsonl` par `scripts/baseline_retrieval.py` et `scripts/filter_pairs.py`, au format JSONL (UTF-8) avec exactement les quatre champs du plan (sans jamais inventer de `chunk_id`) :

```json
{"query_id": "q001", "query": "<question en anglais>", "gold_chunk_id": "<chunk_id_exact>", "annotator": "Ayoub"}
```

## 4. Gestion des passages multiples pertinents

- **[Plan / Code]** Le contrat de données du plan prévoit un unique `gold_chunk_id` par question (et `scripts/baseline_retrieval.py` lit directement `t["gold_chunk_id"]`), même si `src/metrics.py` accepte techniquement une collection d'identifiants. Le schéma ne doit **pas** être modifié sans accord explicite de toute l'équipe.
- **[Reco]** **Règle pratique :** privilégier des questions auxquelles **un seul chunk** répond clairement et complètement. Si plusieurs chunks (`train` ou `test`) répondent tout aussi bien à une question candidate :
  1. ne pas choisir un `gold_chunk_id` arbitrairement ;
  2. signaler le cas pour revue : soit préciser la question pour cibler le détail propre au chunk `test`, soit l'écarter, soit soumettre le cas à décision collective avant le gel **J2**.

## 5. Contrôle qualité, vigilance corpus et anti-fuite (avant J2)

- **[Reco]** **Limites signalées dans le dépôt (`README.md`, `docs/audit_refactorisation.md`) :** lors de la rédaction en A2, vérifier dans `data/chunks.jsonl` et `docs/quality_report.json` que les questions ne reposent pas exclusivement sur : (a) de courts blocs de code partagés entre plusieurs pages/splits, (b) l'extrait interne marqué indisponible localement dans `configure-swagger-ui`, ou (c) des fragments de code dépendants d'un autre chunk ou riches en symboles produisant des tokens `[UNK]`.
- **[Plan / Code]** **Contrôles bloquants avant le gel (tâche A3) :**
  - chaque `gold_chunk_id` existe dans `data/chunks.jsonl` et possède `split == "test"` ;
  - chaque `query_id` et chaque `query` (normalisée) sont uniques dans `test_queries.jsonl` ;
  - la question est claire, autonome, en anglais et répondue par le chunk annoté ;
  - **[Plan]** **zéro fuite :** aucune question de test ne figure (à l'identique, après normalisation ou par forte proximité) dans les paires déjà générées (`pairs_raw.jsonl`, `pairs_train.jsonl`, `pairs_train_hard.jsonl`), et aucun chunk `split == "test"` n'y apparaît comme positif ou négatif.

## 6. Relecture indépendante (≥ 20 questions)

- **[Plan]** Un autre membre de l'équipe relit indépendamment **au moins 20 questions** avant le gel **J2**.
- **[Reco]** **Procédure :** le relecteur vérifie la clarté et le réalisme de la question, contrôle dans `data/chunks.jsonl` que le `gold_chunk_id` répond bien à la demande et vérifie l'absence d'un autre passage manifestement équivalent ou de recopie excessive.
- **[Reco]** **Résolution des désaccords :** reformuler et re-valider si le problème vient de la formulation ; **écarter la question** si une ambiguïté ou un chevauchement multi-passages persiste (grâce à la marge de ~60 questions rédigées pour ≥ 50 retenues). Une fois gelé en **J2**, le fichier ne doit plus être modifié **[Plan]**.