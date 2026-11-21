# Audit et refactorisation du corpus

> Les sections de refactorisation ci-dessous décrivent l'état initial de
> 923 chunks. La finalisation W5, en fin de document, constitue le bilan actuel.

## État initial constaté

Le projet existant a été réutilisé : 14 scripts Python de pipeline, trois
modules `src/`, un notebook de setup, le plan PDF, deux documents d'équipe,
neuf rapports et deux dossiers de sauvegarde partielle dans `data/`.

Les données réelles comprenaient 147 Markdown FastAPI, cinq HTML Python,
487 exemples `docs_src`, 152 documents nettoyés et 856 chunks
(691 train, 165 test). Les six exclusions donnaient 146 pages.

Git suivait le README, les dépendances, la configuration, les métriques, le
notebook, le PDF et les deux documents d'équipe. Les scripts et les données
nettoyées/chunks/rapports étaient non suivis ; les sources brutes étaient
ignorées. Aucun commit ou push n'a été effectué.

Les scripts d'origine échangeaient essentiellement des fichiers, sans imports
entre eux : extraction → nettoyage → résolution des exemples → corrections
des fences/bruit → chunks → split → contrôles. Plusieurs corrections exigeaient
une exécution manuelle après le nettoyage ; une relance pouvait donc réintroduire
les anomalies. Les anciens contrôles finaux affichaient certaines erreurs sans
faire échouer l'exécution et comptaient les triples backticks sans véritable
analyse des fences. Le split aléatoire par page seul laissait passer du contenu
répété.

Les sources et manifestes ont été inventoriés par chemin et empreinte.
Les scripts Python, configurations, notebook et documents texte ont été lus.
Le PDF est conservé comme livrable original ; son contenu n'a pas été extrait.

## Classement et regroupements

| Catégorie | Fichiers initiaux | Destination / décision |
|---|---|---|
| A — conserver et améliorer | `extract_docs.py` | extraction FastAPI/Python/docs_src et audit des manifestes |
| B — fusionner | `extract_python_docs.py`, `extract_code_examples.py`, `verify_sources.py`, `fix_manifest.py` | `extract_docs.py` ; les contrôles de manifestes ne fabriquent plus de dates de téléchargement |
| A — conserver et améliorer | `clean_docs.py` | nettoyage unique à partir des originaux |
| B — fusionner | `resolve_code_examples.py`, `filter_corpus_noise.py`, `fix_markdown_fences.py` | `clean_docs.py` ; code protégé, références séparées des fences dès leur création |
| A — conserver et améliorer | `create_chunks.py` | algorithmes de blocs et assemblage existants, tokenizer E5, découpage amélioré |
| B — fusionner | `split_train_test.py` | orchestration dans `create_chunks.py`, regroupement reproductible dans `quality.py` |
| B — fusionner | `final_quality_check.py`, `quality_cleaning.py`, `review_code_fragments.py` | `quality.py` ; contrôles sur tout le corpus et détails dans trois rapports |
| A — conserver | `src/`, notebook, PDF, contributions, déclaration IA | usages existants et étapes futures ; deux chemins de corpus ajoutés à la configuration |
| A — conserver | tous les originaux sous `data/raw/` | 641 fichiers inchangés, sans téléchargement |
| A — régénérer et garder | nettoyages et chunks | nouvelle sortie validée ; six exclusions inchangées |
| C — archiver | neuf anciens rapports CSV/JSON/TXT | remplacés par `cleaning_report.json`, `chunking_report.json`, `quality_report.json` |
| C — archiver | `data/backup_before_fence_fix/`, `data/backup_before_noise_filter/` | 113 copies intermédiaires, présentes dans la sauvegarde unique extérieure |

Les 11 scripts fusionnés et neuf anciens rapports ont été retirés du dossier
actif après comparaison exacte de leurs octets avec l'archive. Avec les copies
intermédiaires, 133 fichiers ont été archivés. Les cinq scripts actifs sont
`extract_docs.py`, `clean_docs.py`, `create_chunks.py`, `quality.py` et
`pipeline.py`. Aucun fichier source original n'a été supprimé.

## Sauvegarde vérifiée

Archive unique, créée avant modification, hors du projet :

```text
../rag-negatives-fastapi-before-refactor-20261119-234858.zip
```

Elle contient 940 fichiers initiaux et `BACKUP_SHA256.json`, sans environnement
virtuel, cache ou métadonnées Git. Taille : 2 130 394 octets. La lecture ZIP et
le SHA-256 de chaque entrée ont été vérifiés avant nettoyage, puis à nouveau
après celui-ci. Elle a été déplacée du dossier temporaire vers le dossier
utilisateur pour être conservée hors des fichiers temporaires. Tous les
fichiers retirés sont récupérables dans cette archive.

## Corrections intégrées

- BeautifulSoup pour les HTML ; conservation des titres, paragraphes et
  indentations des blocs de code.
- Fences analysées ligne par ligne, avec caractères et longueurs de fermeture ;
  fences adaptées si un exemple contient lui-même des backticks.
- Protection du code en bloc et inline contre le filtrage HTML décoratif.
- Conversion des directives API, admonitions et onglets ; conservation des
  noms des membres API, sans le YAML de présentation.
- Résolution vérifiée de 454 inclusions, depuis 487 exemples Python existants.
  Les chemins et options de présentation sont conservés dans le rapport.
- Remplacement Base64 limité aux grandes valeurs des variables ciblées ;
  zéro remplacement nécessaire dans ce corpus, cas couvert par régression.
- Chargement explicite du tokenizer BERT du modèle E5 : le cache local n'avait
  pas le fichier de configuration modèle attendu par AutoTokenizer avec la
  version de Transformers installée. Aucun tokenizer alternatif n'a été utilisé.
- Limite 480 tokens avec préfixe `passage: ` et tokens spéciaux inclus.
- Découpage AST privilégiant les instructions complètes, puis fins logiques ;
  métadonnées `block_id`, `part`, `parts`, `line_start`, `line_end`, `continued`.
- Reconstruction exacte du code et contrôle de conservation/ordre du contenu
  nettoyé, sans troncature silencieuse.
- Regroupement des pages liées par doublons avant le split, sans supprimer
  leurs contextes. Seed 42 ; 29 pages test atteignables avec ces familles.
- Contrôles bloquants, écritures par fichiers temporaires et remplacement.
- Dépendances limitées au code actuel et au notebook ; .gitignore complété
  pour environnements, caches, archives, sauvegardes et fichiers temporaires.

Le nouveau split modifie l'affectation de certaines pages. Il n'existait pas
de requêtes annotées ni d'autres annotations gelées dans les fichiers présents.
L'ancienne affectation reste dans la sauvegarde. À l'avenir, figer le corpus
avant de construire des annotations.

## Résultats et vérifications exécutées

| Vérification | Résultat |
|---|---|
| Compilation des cinq scripts et trois modules `src` | réussie |
| Imports des cinq modules du pipeline et métriques | réussis |
| Analyse syntaxique des 487 exemples Python | 487 réussites |
| Huit groupes de régressions intégrées | réussis |
| Pipeline complet, sans réseau ni entraînement | réussi |
| Relance complète et comparaison SHA-256 des 156 sorties | identiques |
| Conservation des 641 fichiers bruts | empreintes initiales inchangées |
| JSONL, champs, types, IDs, contenus non vides | valides |
| Documents/fences/continuité du code | aucune erreur détectée |
| Mots et tokens | maximum 300 mots, 480 tokens préfixe inclus |
| Pages communes train/test | 0 |
| Paires de pages répétées traversant les splits | 4 avant, 0 après selon les critères documentés |

Les tests intégrés couvrent le nettoyage idempotent et les balises légitimes
dans le code, BeautifulSoup et l'indentation, les fences variables/mal fermées,
le découpage de fonctions, les instructions multilignes, le Base64, les exemples
absents et le regroupement déterministe des doublons.

Résultat final : **152 documents, six exclusions, 146 pages, 923 chunks**.
Train : **117 pages / 789 chunks**. Test : **29 pages / 134 chunks**.
Les 993 blocs de code sont présents ; 59 blocs sont divisés avec continuité.
Les 15 groupes de chunks exacts, 27 paires presque identiques et 18 paires
de pages partageant des passages sont gardés. Les 23 petits chunks de moins
de 30 mots restent signalés pour revue.

Les pages OAuth2 Scopes, SQL Databases et Stream Data comportent respectivement
45, 50 et 25 chunks, tous train. Les doublons et fragments de ces pages sont
consultables dans les rapports et le JSONL.

## Limites et travail restant

Un extrait du code interne `fastapi/openapi/docs.py`, absent localement, est
signalé avec son chemin et sa plage dans `configure-swagger-ui`. Il n'a pas
été inventé. Les références `:::` ne remplacent pas de véritables docstrings.

La page `_llm-test`, principalement consacrée à la traduction, est conservée
pour maintenir les six exclusions. Les sources distantes historiques ne sont
pas épinglées à un commit ; les empreintes locales identifient l'état réel.
Aucun manifeste historique des exemples n'a été fabriqué.

Les seuils lexicaux ne prouvent pas l'absence de similarités sémantiques et les
petits extraits génériques peuvent se répéter. Une revue humaine est nécessaire.
Aucun entraînement, téléchargement de sources, exécution du notebook GPU,
validation du chemin d'acquisition réseau, résultat retrieval ou annotation
d'évaluation n'a été effectué ou inventé.

Commandes de relance et étapes futures : voir le README. Le jeu de test annoté
d'au moins 50 requêtes reste à construire séparément des paires train.

## Finalisation W5 — 20 novembre 2026

**Statut : terminé, avec une lacune documentaire bornée et signalée.**
L'extraction, le nettoyage global et le pipeline complet n'ont pas été relancés.
Seuls trois scripts existants ont été corrigés : `clean_docs.py`,
`create_chunks.py` et `quality.py`. Aucun nouveau script Python n'a été créé.

La sauvegarde vérifiée avant W5 est
`../rag-negatives-fastapi-before-w5.zip` : 163 fichiers,
avec manifeste SHA-256. Elle permet de retrouver exactement les 923 chunks.

### Décisions de revue

- `_llm-test` teste la traduction de la documentation, avec exemples inventés
  et consignes sur les prompts. Il n'enseigne pas l'usage de Python/FastAPI.
  Ses huit chunks train sont exclus : sept exclusions justifiées au total.
  Les fichiers brut et nettoyé sont conservés, sans suppression de source.
- Les doublons OAuth2, SQL Databases, Stream Data et les autres cas signalés
  proviennent de réutilisations d'exemples au fil des explications. Les
  14 groupes exacts (67 occurrences supplémentaires), 23 paires proches et
  18 paires de pages partageant des passages sont conservés pour leur contexte.
  Les doublons de chunks sont dans le train ; les passages de pages concernent
  14 paires train/train et quatre paires test/test, sans fuite détectée.
- Les 59 blocs divisés correspondent à 16 exemples distincts. Les fonctions,
  classes et instructions Python examinées restent lisibles sans être toutes
  exécutables indépendamment de leurs imports et définitions voisines.
  La filiation et les plages de lignes permettent de retrouver ce contexte.
- Cinq fragments contenant essentiellement une image Base64 n'apportaient
  aucune information sémantique utile. Le nettoyage des inclusions intervient
  désormais aussi après leur résolution : les cinq grandes valeurs sont
  remplacées par `<base64_image_data>`. L'image originale reste disponible
  dans `data/raw/docs_src/stream_data/tutorial002.py`. Les exemples normalisés
  sont destinés au retrieval et nécessitent l'original pour être exécutés.
- Les trois blocs de console divisés dans Modules et Exceptions avaient des
  sorties isolées de leur commande. Chaque fragment porte désormais un contexte
  explicite (`dir(sys)`, `dir(builtins)` ou l'exception de groupe), compté dans
  le budget. Une sortie de console n'est pas évaluée comme du Python exécutable.

### Référence Swagger absente

Le [code officiel FastAPI](https://raw.githubusercontent.com/fastapi/fastapi/master/fastapi/openapi/docs.py)
contient bien `swagger_ui_default_parameters`. Les numéros de lignes 9:24 du
Markdown historique sont décalés sur la branche actuelle : injecter ces lignes
à l'aveugle serait incorrect et mélangerait des versions.

L'impact est limité à l'absence de l'énumération des valeurs par défaut de
Swagger UI dans `how-to/configure-swagger-ui`. Les trois exemples locaux de
configuration et les explications sont présents. Le marqueur d'absence reste
explicite. Ne pas utiliser cette page seule pour annoter des questions exigeant
la liste exhaustive de ces valeurs. Cette lacune ne bloque pas les autres
questions de configuration ; aucun extrait n'a été inventé.

### Résultats finaux et tests exécutés

| Mesure | Résultat W5 |
|---|---:|
| Documents nettoyés conservés | 152 |
| Pages retenues / exclusions | 145 / 7 |
| Chunks | 910 |
| Train | 776 chunks / 116 pages |
| Test | 134 chunks / 29 pages |
| Blocs de code techniques conservés | 989 |
| Blocs divisés / fragments examinés | 59 / 145 |
| Fragments problématiques restants selon la revue | 0 |
| Chunks avec grande Base64 résiduelle | 0 |
| Fuites détectées selon les contrôles ci-dessous | 0 |
| Maximum mots / tokens, préfixe E5 inclus | 300 / 480 |

La baisse de 13 chunks correspond aux huit exclusions et aux cinq chunks
évités dans Stream Data (25 → 20). Modules et Exceptions restent à 18 et
16 chunks. Toutes les affectations des pages sont identiques à celles d'avant
W5. Tous les chunks hors de ces trois pages et de `_llm-test` sont identiques.
Le seul document nettoyé modifié est Stream Data ; les 641 fichiers bruts
restent inchangés.

Contrôles exécutés : les onze groupes de régression de `quality.py --self-test`,
le contrôle qualité complet, les imports et la syntaxe des scripts, les champs
JSONL, les budgets, les fences, la reconstruction exacte du code et la
conservation du contenu. La correction ciblée a été réappliquée : corpus et
rapports identiques par SHA-256. Deux exécutions du contrôle qualité produisent
le même rapport. Aucun fine-tuning ou test de performance retrieval n'a été lancé.

Aux contrôles existants (égalité exacte/normalisée, Jaccard ≥ 0,80 et fenêtres
de 50 mots) s'ajoutent les passages contenus dans des chunks différents
(au moins 25 5-grammes communs, couverture ≥ 0,80, chunks d'au moins 30 mots)
et les blocs de code identiques par espaces ou AST dès 20 mots. Aucun cas
inter-split n'a été détecté. Ces critères n'établissent pas l'indépendance
sémantique absolue et ne traitent pas les petits idiomes génériques comme
des fuites substantielles.

Revue de compréhension : examen des 16 exemples distincts, de leurs frontières,
des noms d'API/fonctions, des explications voisines et des contextes des
doublons signalés. Les vérifications automatiques complètent cette revue ;
elles ne remplacent pas une évaluation retrieval avec des requêtes annotées.

Pour revérifier W5 sans refaire le corpus :

```powershell
.\.venv\Scripts\python.exe scripts/quality.py --self-test
.\.venv\Scripts\python.exe scripts/quality.py
```

Le futur jeu d'au moins 50 requêtes annotées relève de l'évaluation suivante.
Aucun commit ni push n'a été effectué.

## Validation approfondie W1–W5 et réutilisation par l'équipe

**Conclusion : OUI AVEC RÉSERVES.** Le corpus peut être consommé directement
pour préparer les paires et l'entraînement. L'évaluation scientifique n'est
pas encore réalisée, et un clone du commit actuel ne contient pas le corpus
non suivi. La livraison des fichiers doit précéder son utilisation par Git.

Le JSONL n'a pas changé pendant cette validation :
`ce5ff211f3bc80555a88a5755367451a658e7156a5106fdcdccc983f580be38b`.
Il contient 910 chunks, 776 train / 134 test, sur 145 pages retenues.
Les 152 documents nettoyés et tous les originaux sont préservés.

### Tests réellement exécutés

| Test | Résultat | Preuve et limites |
|---|---|---|
| Consommateur indépendant en Python isolé, depuis un autre dossier | Réussi | Bibliothèque standard seule ; chargement des 910 enregistrements, champs et IDs ; 776/134 séparés sans W1–W5 |
| Schéma, chemins, splits et métadonnées invalides | Réussi | Rejet explicite des IDs répétés, traversal, lecteur Windows, split invalide, texte vide et filiation mal formée |
| Contrôle qualité complet relancé | Réussi | 989 blocs techniques conservés ; indentation, contenu, fences, limites et continuité sans erreur ; 59 blocs / 145 fragments |
| Cohérence des sections et des contenus | Réussi | Reconstruction indépendante identique des textes, sections et métadonnées ; les exemples complets réutilisés peuvent couvrir plus que le titre local |
| Doublons et fuites lexicales | Réussi | 14 groupes exacts, 67 répétitions supplémentaires, 23 paires proches conservés ; aucun cas inter-split au-dessus des seuils précédents ; sept petits blocs partagés signalés par l'audit complémentaire |
| Tokenizer E5 sur les 910 passages, préfixe inclus | Réussi | Maximum 480 tokens ; aucun changement avec troncature à 512 |
| Tokenizer BGE sur les 910 passages | Réussi | Maximum 478 tokens ; aucun changement avec troncature à 512 |
| Préfixes E5 et instruction BGE | Réussi | Configuration locale confrontée aux fiches officielles ; tokenisation des questions ; ne pas doubler prompt automatique et préfixe manuel |
| Paires et schéma des requêtes d'évaluation | Réussi | Quatre paires train et deux enregistrements test simulés, avec IDs contrôlés et questions disjointes ; zéro annotation réelle créée |
| Garde des in-batch negatives | Réussi | Batch de positifs distincts par ID/texte/famille ; batch volontairement répété rejeté |
| Préparation de candidats hard negatives | Réussi | Quatre candidats distincts, train seulement, hors de toutes les familles des positifs du batch ; non-pertinence non prouvée, revue humaine requise |
| Loss MNRL réelle, deux et trois colonnes | Réussi | Datasets → tenseurs E5 → encodeur synthétique minuscule → loss finie ; aucun optimizer ni mise à jour de poids |
| Préparation du vrai SentenceTransformerTrainer | Réussi | Quatre paires simulées, modèle BoW/Dense synthétique, DataLoader et calcul de loss réels ; aucun appel à `train()` |
| Index vectoriel et correspondance des IDs | Réussi | FAISS IndexFlatIP(384), quatre vecteurs synthétiques déterministes, insertion/recherche ; aucune mesure de qualité sémantique E5/BGE |
| Métriques multi-positifs et seuils K | Réussi | Recall, MRR@K, nDCG@K comparés à des calculs manuels ; anciennes entrées simples compatibles ; erreurs de forme rejetées |
| Douze groupes de régression existants enrichis | Réussi | `quality.py --self-test`, incluant les nouvelles métriques multi-positifs |
| Pipeline complet dans une copie temporaire | Réussi | Les 910 chunks et 152 documents nettoyés reconstruits sont identiques octet par octet ; racine active intacte |
| Reconstruction sans JSONL initial | Réussi | La copie temporaire récupère exactement le JSONL à partir de la partition sauvegardée |
| Copie des fichiers destinés à Git, sans sources brutes | Réussi | Consommateur isolé et `quality.py --corpus-only` réussis ; copie incluant les fichiers non ignorés encore non suivis |
| Disponibilité du corpus dans le commit actuel | Échec | `git ls-files --error-unmatch data/chunks.jsonl` échoue : le corpus n'est pas encore dans l'index Git |
| Dépendances installées | Réussi | Imports et `pip check` ; versions principales alignées et épinglées dans requirements |
| Inférence avec les poids E5/BGE préentraînés | Non testé | Aucun poids dans le cache standard ; seul le tokenizer BGE a été téléchargé |
| Fine-tuning et qualité de retrieval dense | Non testé | Les tests synthétiques prouvent les interfaces, pas une performance ou une convergence |
| Évaluation sur au moins 50 vraies requêtes | Non testé | Le jeu annoté reste à construire ; les simulations ne sont pas une évaluation |
| Exécution native Linux et installation vierge | Non testé | Tests Windows 3.14.0 ; chemins POSIX relatifs contrôlés, sans environnement Linux disponible |

Le tokenizer E5 est épinglé au commit
`ffb93f3bd4047442299a41ebb6fa998a38507c52`. Le tokenizer BGE testé vient du commit
`5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` : quatre fichiers, 943 395 octets,
aucun poids. SHA-256 du `tokenizer.json` BGE :
`d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66`.
Ces tokenizers produisent chacun 314 occurrences `[UNK]` dans 114 chunks,
notamment des emojis et des caractères d'arborescence. Il s'agit d'une limite
de représentation, distincte d'une troncature ou d'une suppression de texte.

Environnement testé : Python 3.14.0 ; Transformers 5.23.0 ; Sentence
Transformers 6.3.0 ; BeautifulSoup 4.15.0 ; NumPy 2.5.5 ; PyTorch 2.15.0 ;
Datasets 5.2.0 ; Accelerate 1.16.0. FAISS CPU 1.16.0 est une dépendance
optionnelle présente pour le test, pas une obligation de lecture du corpus.
Les versions épinglées exigent au minimum Python 3.12 à cause de NumPy ; les
dépendances transitives et les variantes CUDA ne constituent pas un verrou
complet. Aucun nouvel environnement ni poids n'a été installé.

### Erreurs réelles découvertes et corrigées

| Gravité initiale | Cause, impact et preuve | Correction et test |
|---|---|---|
| Élevé | `src.metrics` ne reconnaissait pas une collection d'IDs pertinents : le cas `[b,a]` avec gold `{a,b}` rendait tous les scores nuls ; longueurs différentes silencieusement tronquées par `zip` | Support des gold simples/multiples, Recall fractionnaire, MRR@K et nDCG@K ; validation des formes et doublons ; tests manuels et régressions réussis |
| Moyen | Sentence Transformers installé en 6.3.0, mais requirements exigeait `<6` ; environnement validé différent de celui réinstallé par un membre | Versions principales alignées ; extras `train`, Datasets et Accelerate déclarés ; vrai Trainer préparé sans entraînement et `pip check` réussi |
| Moyen | La seed seule ne décrit plus la partition après l'exclusion W5 ; supprimer le JSONL pouvait provoquer un nouveau tirage | Récupération de la partition dans `chunking_report.json` si le JSONL manque ; reconstruction temporaire strictement identique |
| Moyen | Ancien contrôle complet dépendant des sources ignorées par Git ; pas de contrôle spécifique de la livraison ; provenance des manifestes absente du rapport partagé | Lecteur `load_corpus`, option `--corpus-only`, validation des chemins/filiations et empreinte du corpus ; manifestes d'origine conservés dans le rapport sans inventer de commits ou de dates |

Les cinq scripts actifs restent les mêmes. Les modifications portent sur
`create_chunks.py`, `quality.py`, `extract_docs.py`, le module existant
`src/metrics.py`, les dépendances, le README et les rapports/documents existants.
Les scripts d'intégration et toutes les paires simulées restent temporaires,
hors de la livraison. Aucun document technique n'a été retiré ou réécrit.

### Risques restants, preuves et actions

| Gravité | Risque / cause | Impact, preuve et test | Action requise |
|---|---|---|---|
| Critique pour la livraison par Git | Corpus et scripts encore non suivis | Le clone du commit actuel n'a pas `data/chunks.jsonl` ; commande Git en échec malgré l'absence d'exclusion | Après validation, ajouter et vérifier les fichiers de livraison avant le commit ; aucune opération Git d'écriture réalisée ici |
| Critique pour une conclusion scientifique | Au moins 50 requêtes réelles et qrels absents | Aucune évaluation indépendante possible aujourd'hui ; deux simulations explicitement marquées ne satisfont pas cette exigence | Faire annoter/revoir les questions de test à l'étape suivante, sans réutiliser les questions train |
| Élevé | Faux négatifs dans les batchs et dans le minage | 67 répétitions exactes et nombreux sujets liés ; la simulation naïve proposait aussi deux fois un même candidat négatif | Dédupliquer/pondérer, imposer des batchs sans positifs répétés/quasi-doublons, exclure tous les positifs du batch et revoir les hard negatives ; le test corrigé le démontre sans garantir leur non-pertinence |
| Élevé pour une affirmation de généralisation sur contenu inédit | Petits blocs recopiés sous les anciens seuils | Sept blocs exacts inter-split : une route FastAPI de 15 mots partagée entre Path Params et OpenTelemetry, plus six petits exemples/configurations/commandes ; l'audit supplémentaire les liste | Ne pas qualifier cette route de texte inédit ; écarter les questions fondées uniquement sur cet extrait, ou déclarer le recouvrement et annoter toutes les réponses pertinentes ; pas de nouvelle partition silencieuse |
| Élevé si non figé | Univers de recherche ou qrels incomplets | Les résultats sur 134 et 910 candidats mesurent des tâches différentes ; un passage train peut aussi répondre à une question issue du test | Figer l'univers, annoter tous ses passages pertinents et garder les mêmes questions/candidats pour les trois stratégies |
| Moyen | Inférence E5/BGE non exécutée | Tokenisation compatible et loss/Trainer synthétiques testés ; poids absents, aucun résultat dense disponible | Charger une révision précise des poids dans l'environnement de l'équipe et exécuter une petite baseline avant le fine-tuning |
| Moyen | Versions historiques FastAPI non identifiées et sources brutes non versionnées | URLs mouvantes, 487 exemples sans manifeste historique ; hashes locaux et manifeste conservés ; HTML Python identifié 3.15.2 | Conserver la copie brute et ses empreintes ; partager une archive si l'on doit reconstruire les sources, ne pas prétendre les réacquérir exactement via `master` |
| Moyen | Installation Linux/CUDA et dépendances transitives non validées | Tests Windows seulement ; versions principales fixées, pas de nouvelle installation | Faire le test de chargement dans Colab/Linux utilisé par le groupe et enregistrer le gel complet de cet environnement |
| Faible à moyen selon les requêtes | `[UNK]`, fragments dépendants du contexte et répétitions pédagogiques | 314 occurrences `[UNK]`, surtout symboles/emoji ; 145 fragments lisibles mais parfois non exécutables seuls | Conserver page/section/filiation ; vérifier les questions touchant les symboles et ne pas ajouter de contexte hors budget |
| Faible et localisé | Tableau des valeurs par défaut Swagger absent | Une référence interne manquante, trois exemples présents ; impact vérifié dans la revue W5 | Écarter les questions exigeant une liste exhaustive non fournie, ou compléter depuis une version amont identifiée |

### Protocole d'évaluation à faire valider

Le protocole principal proposé indexe les **910 passages** et utilise des
questions rédigées depuis les pages test, sans les exploiter pour apprendre,
miner ou choisir les hyperparamètres. Indexer les passages test à l'inférence
est nécessaire à cette tâche et ne constitue pas à lui seul une fuite.
Des passages train qui répondent aussi à une question test doivent figurer
dans les qrels pertinents : les laisser comme faux distracteurs pénaliserait
des réponses correctes. La séparation des pages ne prouve pas l'indépendance
sémantique de toutes les questions futures ; la vérifier lors de leur rédaction.

L'alternative à **134 passages test seulement** est une évaluation fermée,
plus petite, avec moins de distracteurs. Elle ne doit pas être comparée
directement à une recherche sur 910 candidats. L'univers, les qrels, le modèle,
le pooling, les préfixes, les révisions et les budgets doivent être identiques
entre baseline et modèles fine-tunés. Les réglages se font sur un ensemble de
développement tiré du train, pas sur les annotations test.

### Avant commit et push, après validation de l'utilisateur

1. Examiner puis ajouter explicitement le JSONL, les cinq scripts, les nettoyages,
   les rapports/manifeste de partition, README, métriques et dépendances ;
   vérifier le contenu réellement prévu pour le commit.
2. Conserver l'empreinte du corpus et les notices ci-dessous ; confirmer la
   licence que le groupe souhaite appliquer à son propre code, sans confondre
   celle-ci avec les licences des sources.
3. Vérifier l'absence de `.venv`, `.cache`, sauvegardes, fichiers simulés et clés.
   Les données nécessaires à l'utilisation sont non ignorées ; l'archive brute
   et les caches restent hors Git.
4. Valider le protocole et planifier les 50 annotations réelles. Elles ne sont
   pas une condition pour livrer W1–W5, mais sont indispensables avant toute
   comparaison scientifique. Aucun score ou entraînement n'a été inventé.

Le README fournit le contrat de données, la lecture indépendante, les commandes
Windows/Linux et les limites de compatibilité. Aucun commit ni push effectué.

L'audit supplémentaire sous le seuil de 20 mots est une découverte de cette
validation, et non une preuve rétroactive que tous les recouvrements étaient
absents. Le JSONL et la partition ont été conservés ; l'interprétation
scientifique et le contrôle des futures annotations doivent tenir compte des
sept cas. Les contrôles lexicaux ne peuvent pas certifier à eux seuls qu'une
future question test n'a pas d'équivalent sémantique dans les paires train.

## Préparation de la livraison GitHub, sans mise en index

Branche vérifiée : `feature/wafa-corpus-data`. L'index est vide. Avant cette
préparation, cinq fichiers suivis sont modifiés et 162 fichiers sont non suivis,
soit 167 chemins à proposer pour le prochain commit. Cinq autres fichiers
déjà suivis restent inchangés : le plan PDF, les documents IA/contributions,
le notebook de setup et `src/__init__.py`. La livraison complète comporte
donc 172 fichiers. Aucun `git add`, commit, push ou retrait de fichier exécuté.

Le minimum pour ouvrir les données est `data/chunks.jsonl` avec un lecteur
JSON standard. La livraison recommandée joint les 152 documents nettoyés,
les cinq scripts, le manifeste de partition, les trois rapports, les
dépendances, le README, les métriques et les notices de licence présentes ici.
Les sept documents exclus du chunking restent conservés pour la traçabilité ;
ils ne sont pas réintroduits dans les 910 chunks.

Aucun fichier indispensable n'est ignoré : `.gitignore` n'a pas été modifié
pendant cette préparation. Les protections des étapes précédentes sont
conservées. Sont hors livraison : `.venv/`, `.cache/` (dont le tokenizer BGE),
les caches Python, `data/raw/` et ses 641 fichiers, les checkpoints/figures,
les sauvegardes, fichiers temporaires et simulations. Les deux sauvegardes
principales et les tests temporaires sont hors de la racine du dépôt.

Volume contrôlé : environ 4,2 Mo non compressés pour les 172 fichiers ; le
plus gros fichier est le JSONL (1 542 692 octets). Aucun fichier n'atteint
2 Mo et aucun recours à Git LFS n'est nécessaire pour ces fichiers. Le volume
concerne l'arbre proposé, pas les environnements ignorés ni tout l'historique Git.

Contrôles de publication : recherche de clés privées, formats usuels de
jetons GitHub/OpenAI/AWS/Google/Slack, URLs contenant des identifiants et chemins
de comptes locaux. Aucun secret utilisateur détecté. Les douze affectations
de secrets signalées appartiennent aux exemples OAuth2 officiels et sont
présentes dans les sources brutes ; les adresses du corpus utilisent les
domaines d'exemple. Le PDF est le plan académique déjà suivi : ses métadonnées
et flux de texte ont été inspectés ; aucune clé privée ni chemin personnel
détecté. Le notebook ne contient ni sortie exécutée ni pièce jointe.
Les noms de l'équipe/professeur et les crédits des auteurs sont des éléments
du projet, conservés. Deux chemins absolus de sauvegardes ont été remplacés
dans cet audit par des références relatives hors dépôt.

Les tests de sécurité sont des détections de motifs et une revue des alertes,
pas une preuve universelle d'absence de secrets. Aucun fichier personnel
étranger au projet n'est inclus dans la liste ci-dessous.

Réserves à livrer avec les données : sept petits extraits communs aux splits,
dont une route complète de 15 mots ; 67 répétitions exactes pouvant créer des
faux négatifs ; nécessité de revoir les hard negatives. Le protocole sur
910 candidats proposé dans le README reste à valider par le groupe, avec
un jeu d'au moins 50 vraies requêtes et des qrels complets. Une évaluation sur
134 candidats mesurerait une autre tâche. Ces points ne sont pas résolus
par la préparation Git et ne justifient aucune modification silencieuse du corpus.

## Mentions de licence des sources redistribuées

Les notices officielles ci-dessous accompagnent les extraits de documentation
et de code. FastAPI est distribué sous MIT ; la documentation Python sous
PSF License Version 2 et ses exemples de code également sous Zero-Clause BSD.
Elles ne choisissent pas la licence du code original du groupe.
Les droits et mentions des sources restent applicables à leurs extraits.

Résumé des transformations : conversion HTML/Markdown en texte structuré,
suppression d'éléments de présentation, résolution d'inclusions locales,
normalisation des grandes valeurs Base64, découpage en passages et ajout de
métadonnées/splits. Les fichiers bruts sont conservés sans modification.


### FastAPI - MIT

[Official source](https://raw.githubusercontent.com/fastapi/fastapi/master/LICENSE)

```text
The MIT License (MIT)

Copyright (c) 2018 Sebastián Ramírez

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```


### Python - PSF License Version 2

[Official source](https://docs.python.org/3/license.html#python-software-foundation-license-version-2)

```text
PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2
1. This LICENSE AGREEMENT is between the Python Software Foundation ("PSF"), and
   the Individual or Organization ("Licensee") accessing and otherwise using this
   software ("Python") in source or binary form and its associated documentation.

2. Subject to the terms and conditions of this License Agreement, PSF hereby
   grants Licensee a nonexclusive, royalty-free, world-wide license to reproduce,
   analyze, test, perform and/or display publicly, prepare derivative works,
   distribute, and otherwise use Python alone or in any derivative
   version, provided, however, that PSF's License Agreement and PSF's notice of
   copyright, i.e., "Copyright © 2001 Python Software Foundation; All Rights
   Reserved" are retained in Python alone or in any derivative version
   prepared by Licensee.

3. In the event Licensee prepares a derivative work that is based on or
   incorporates Python or any part thereof, and wants to make the
   derivative work available to others as provided herein, then Licensee hereby
   agrees to include in any such work a brief summary of the changes made to Python.

4. PSF is making Python available to Licensee on an "AS IS" basis.
   PSF MAKES NO REPRESENTATIONS OR WARRANTIES, EXPRESS OR IMPLIED.  BY WAY OF
   EXAMPLE, BUT NOT LIMITATION, PSF MAKES NO AND DISCLAIMS ANY REPRESENTATION OR
   WARRANTY OF MERCHANTABILITY OR FITNESS FOR ANY PARTICULAR PURPOSE OR THAT THE
   USE OF PYTHON WILL NOT INFRINGE ANY THIRD PARTY RIGHTS.

5. PSF SHALL NOT BE LIABLE TO LICENSEE OR ANY OTHER USERS OF PYTHON
   FOR ANY INCIDENTAL, SPECIAL, OR CONSEQUENTIAL DAMAGES OR LOSS AS A RESULT OF
   MODIFYING, DISTRIBUTING, OR OTHERWISE USING PYTHON, OR ANY DERIVATIVE
   THEREOF, EVEN IF ADVISED OF THE POSSIBILITY THEREOF.

6. This License Agreement will automatically terminate upon a material breach of
   its terms and conditions.

7. Nothing in this License Agreement shall be deemed to create any relationship
   of agency, partnership, or joint venture between PSF and Licensee.  This License
   Agreement does not grant permission to use PSF trademarks or trade name in a
   trademark sense to endorse or promote products or services of Licensee, or any
   third party.

8. By copying, installing or otherwise using Python, Licensee agrees
   to be bound by the terms and conditions of this License Agreement.
```


### Python examples - Zero-Clause BSD

[Official source](https://docs.python.org/3/license.html#zero-clause-bsd-license-for-code-in-the-python-documentation)

```text
ZERO-CLAUSE BSD LICENSE FOR CODE IN THE PYTHON DOCUMENTATION
Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY
AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
PERFORMANCE OF THIS SOFTWARE.
```


## Liste exacte des 167 chemins proposés pour le prochain commit

Les 152 chemins de nettoyages correspondent exactement aux clés `pages` de
`docs/cleaning_report.json`. Les cinq fichiers déjà suivis et inchangés
ne demandent aucune mise en index supplémentaire.

```text
.gitignore
README.md
data/chunks.jsonl
data/cleaned/fastapi/_llm-test.txt
data/cleaned/fastapi/advanced/additional-responses.txt
data/cleaned/fastapi/advanced/additional-status-codes.txt
data/cleaned/fastapi/advanced/advanced-dependencies.txt
data/cleaned/fastapi/advanced/advanced-python-types.txt
data/cleaned/fastapi/advanced/async-tests.txt
data/cleaned/fastapi/advanced/behind-a-proxy.txt
data/cleaned/fastapi/advanced/custom-response.txt
data/cleaned/fastapi/advanced/dataclasses.txt
data/cleaned/fastapi/advanced/events.txt
data/cleaned/fastapi/advanced/generate-clients.txt
data/cleaned/fastapi/advanced/index.txt
data/cleaned/fastapi/advanced/json-base64-bytes.txt
data/cleaned/fastapi/advanced/middleware.txt
data/cleaned/fastapi/advanced/openapi-callbacks.txt
data/cleaned/fastapi/advanced/openapi-webhooks.txt
data/cleaned/fastapi/advanced/opentelemetry.txt
data/cleaned/fastapi/advanced/path-operation-advanced-configuration.txt
data/cleaned/fastapi/advanced/request-body-limits.txt
data/cleaned/fastapi/advanced/response-change-status-code.txt
data/cleaned/fastapi/advanced/response-cookies.txt
data/cleaned/fastapi/advanced/response-directly.txt
data/cleaned/fastapi/advanced/response-headers.txt
data/cleaned/fastapi/advanced/security/http-basic-auth.txt
data/cleaned/fastapi/advanced/security/index.txt
data/cleaned/fastapi/advanced/security/oauth2-scopes.txt
data/cleaned/fastapi/advanced/settings.txt
data/cleaned/fastapi/advanced/stream-data.txt
data/cleaned/fastapi/advanced/strict-content-type.txt
data/cleaned/fastapi/advanced/sub-applications.txt
data/cleaned/fastapi/advanced/templates.txt
data/cleaned/fastapi/advanced/testing-dependencies.txt
data/cleaned/fastapi/advanced/testing-events.txt
data/cleaned/fastapi/advanced/testing-websockets.txt
data/cleaned/fastapi/advanced/using-request-directly.txt
data/cleaned/fastapi/advanced/websockets.txt
data/cleaned/fastapi/advanced/wsgi.txt
data/cleaned/fastapi/agent-banner.txt
data/cleaned/fastapi/ai-development.txt
data/cleaned/fastapi/alternatives.txt
data/cleaned/fastapi/async.txt
data/cleaned/fastapi/benchmarks.txt
data/cleaned/fastapi/contributing.txt
data/cleaned/fastapi/editor-support.txt
data/cleaned/fastapi/environment-variables.txt
data/cleaned/fastapi/external-links.txt
data/cleaned/fastapi/fastapi-cli.txt
data/cleaned/fastapi/fastapi-people.txt
data/cleaned/fastapi/features.txt
data/cleaned/fastapi/help-fastapi.txt
data/cleaned/fastapi/history-design-future.txt
data/cleaned/fastapi/how-to/authentication-error-status-code.txt
data/cleaned/fastapi/how-to/conditional-openapi.txt
data/cleaned/fastapi/how-to/configure-swagger-ui.txt
data/cleaned/fastapi/how-to/custom-docs-ui-assets.txt
data/cleaned/fastapi/how-to/custom-request-and-route.txt
data/cleaned/fastapi/how-to/extending-openapi.txt
data/cleaned/fastapi/how-to/general.txt
data/cleaned/fastapi/how-to/graphql.txt
data/cleaned/fastapi/how-to/index.txt
data/cleaned/fastapi/how-to/migrate-from-pydantic-v1-to-pydantic-v2.txt
data/cleaned/fastapi/how-to/separate-openapi-schemas.txt
data/cleaned/fastapi/how-to/testing-database.txt
data/cleaned/fastapi/index.txt
data/cleaned/fastapi/management.txt
data/cleaned/fastapi/newsletter.txt
data/cleaned/fastapi/project-generation.txt
data/cleaned/fastapi/python-types.txt
data/cleaned/fastapi/reference/apirouter.txt
data/cleaned/fastapi/reference/background.txt
data/cleaned/fastapi/reference/dependencies.txt
data/cleaned/fastapi/reference/encoders.txt
data/cleaned/fastapi/reference/exceptions.txt
data/cleaned/fastapi/reference/fastapi.txt
data/cleaned/fastapi/reference/httpconnection.txt
data/cleaned/fastapi/reference/index.txt
data/cleaned/fastapi/reference/middleware.txt
data/cleaned/fastapi/reference/openapi/docs.txt
data/cleaned/fastapi/reference/openapi/index.txt
data/cleaned/fastapi/reference/openapi/models.txt
data/cleaned/fastapi/reference/parameters.txt
data/cleaned/fastapi/reference/request.txt
data/cleaned/fastapi/reference/response.txt
data/cleaned/fastapi/reference/responses.txt
data/cleaned/fastapi/reference/security/index.txt
data/cleaned/fastapi/reference/sse.txt
data/cleaned/fastapi/reference/staticfiles.txt
data/cleaned/fastapi/reference/status.txt
data/cleaned/fastapi/reference/templating.txt
data/cleaned/fastapi/reference/testclient.txt
data/cleaned/fastapi/reference/uploadfile.txt
data/cleaned/fastapi/reference/websockets.txt
data/cleaned/fastapi/release-notes.txt
data/cleaned/fastapi/translation-banner.txt
data/cleaned/fastapi/translations.txt
data/cleaned/fastapi/tutorial/background-tasks.txt
data/cleaned/fastapi/tutorial/bigger-applications.txt
data/cleaned/fastapi/tutorial/body-fields.txt
data/cleaned/fastapi/tutorial/body-multiple-params.txt
data/cleaned/fastapi/tutorial/body-nested-models.txt
data/cleaned/fastapi/tutorial/body-updates.txt
data/cleaned/fastapi/tutorial/body.txt
data/cleaned/fastapi/tutorial/cookie-param-models.txt
data/cleaned/fastapi/tutorial/cookie-params.txt
data/cleaned/fastapi/tutorial/cors.txt
data/cleaned/fastapi/tutorial/debugging.txt
data/cleaned/fastapi/tutorial/dependencies/classes-as-dependencies.txt
data/cleaned/fastapi/tutorial/dependencies/dependencies-in-path-operation-decorators.txt
data/cleaned/fastapi/tutorial/dependencies/dependencies-with-yield.txt
data/cleaned/fastapi/tutorial/dependencies/global-dependencies.txt
data/cleaned/fastapi/tutorial/dependencies/index.txt
data/cleaned/fastapi/tutorial/dependencies/sub-dependencies.txt
data/cleaned/fastapi/tutorial/encoder.txt
data/cleaned/fastapi/tutorial/extra-data-types.txt
data/cleaned/fastapi/tutorial/extra-models.txt
data/cleaned/fastapi/tutorial/first-steps.txt
data/cleaned/fastapi/tutorial/frontend.txt
data/cleaned/fastapi/tutorial/handling-errors.txt
data/cleaned/fastapi/tutorial/header-param-models.txt
data/cleaned/fastapi/tutorial/header-params.txt
data/cleaned/fastapi/tutorial/index.txt
data/cleaned/fastapi/tutorial/metadata.txt
data/cleaned/fastapi/tutorial/middleware.txt
data/cleaned/fastapi/tutorial/path-operation-configuration.txt
data/cleaned/fastapi/tutorial/path-params-numeric-validations.txt
data/cleaned/fastapi/tutorial/path-params.txt
data/cleaned/fastapi/tutorial/query-param-models.txt
data/cleaned/fastapi/tutorial/query-params-str-validations.txt
data/cleaned/fastapi/tutorial/query-params.txt
data/cleaned/fastapi/tutorial/request-files.txt
data/cleaned/fastapi/tutorial/request-form-models.txt
data/cleaned/fastapi/tutorial/request-forms-and-files.txt
data/cleaned/fastapi/tutorial/request-forms.txt
data/cleaned/fastapi/tutorial/response-model.txt
data/cleaned/fastapi/tutorial/response-status-code.txt
data/cleaned/fastapi/tutorial/schema-extra-example.txt
data/cleaned/fastapi/tutorial/security/first-steps.txt
data/cleaned/fastapi/tutorial/security/get-current-user.txt
data/cleaned/fastapi/tutorial/security/index.txt
data/cleaned/fastapi/tutorial/security/oauth2-jwt.txt
data/cleaned/fastapi/tutorial/security/simple-oauth2.txt
data/cleaned/fastapi/tutorial/server-sent-events.txt
data/cleaned/fastapi/tutorial/sql-databases.txt
data/cleaned/fastapi/tutorial/static-files.txt
data/cleaned/fastapi/tutorial/stream-json-lines.txt
data/cleaned/fastapi/tutorial/testing.txt
data/cleaned/fastapi/virtual-environments.txt
data/cleaned/python/classes.txt
data/cleaned/python/data_structures.txt
data/cleaned/python/exceptions.txt
data/cleaned/python/functions.txt
data/cleaned/python/modules.txt
docs/audit_refactorisation.md
docs/chunking_report.json
docs/cleaning_report.json
docs/quality_report.json
requirements.txt
scripts/clean_docs.py
scripts/create_chunks.py
scripts/extract_docs.py
scripts/pipeline.py
scripts/quality.py
src/config.py
src/metrics.py
```
