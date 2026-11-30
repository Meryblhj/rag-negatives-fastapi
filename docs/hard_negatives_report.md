# Hard negatives (S1-S3) — Soufiane Tidrarini

## Méthode

1. **S1 — Minage brut** (`src/hard_negatives.py::mine_hard_negatives`) : pour chaque
   question de `pairs_train.jsonl` (M4, Maryem, 2084 paires), recherche du top-k
   des chunks TRAIN les plus proches avec `Retriever` (M2, Maryem), positif retiré.
2. **S2 — Filtrage des faux négatifs** (`filter_false_negatives`) : écarte, parmi
   les candidats, ceux qui sont probablement pertinents eux aussi :
   - **même page** que le positif (pas seulement même section) ;
   - **texte identique** au positif (chunks dupliqués ailleurs dans le corpus) ;
   - **score cosinus trop proche** de celui du positif (marge `score_margin`).
3. **S3 — Construction des paires** (`build_hard_pairs`) : garde, pour chaque
   question, le candidat restant le mieux classé comme `hard_negative_id` /
   `hard_negative_text`. Écrit `data/processed/pairs_train_hard.jsonl`.

## Justification des règles de filtrage

La règle "même page" (au lieu de "même section", prévue initialement dans le plan)
vient du retour de Maryem : sa relecture manuelle de 30 paires (M4) a montré que
**70 % seulement étaient correctes à cause des chunks voisins** -- une page entière
traite souvent le même sujet, pas seulement sa section. On l'a donc adoptée comme
règle de base, plus large et plus sûre.

La règle "texte identique" écarte les doublons exacts détectés par ailleurs
(`docs/quality_report.json` : 67 occurrences de chunks identiques) qui peuvent se
trouver sur une page différente du positif et échapperaient sinon à la règle "page".

## Modèle : passage de bge-small à e5-small

Première version : minage avec `bge-small` (mentionné par Maryem comme choix par
défaut, "à confirmer"), `top_k=100`, `score_margin=0.05` -> 1885/2084 paires (90 %).

Kamal a ensuite figé **`e5-small-v2`** dans `config.yaml` (K1, jalon J4) -- le
modèle réellement entraîné. Un minage cohérent doit utiliser le même modèle, donc
re-minage avec `e5-small`. **Premier essai avec le même `score_margin=0.05`
(repris tel quel) : effondrement à 660/2084 (32 %).**

Diagnostic (sur un échantillon de 200 paires, `top_k=100`) : l'écart de score entre
le positif et ses candidats est bien plus resserré avec e5-small qu'avec bge-small
(médiane de l'écart ≈ 0,021 contre un seuil fixé à 0,05 -- quasi tout est "trop
proche"). Les deux modèles produisent des similarités cosinus sur des échelles
différentes ; un seuil absolu ne se transpose pas d'un modèle à l'autre et doit
être recalibré pour chacun.

Recalibrage par balayage (`top_k=100`, e5-small) :

| `score_margin` | Paires avec hard negative |
|---|---|
| 0.05 (repris de bge-small, invalide) | 660 (32 %) |
| 0.02 | 1778 (85 %) |
| **0.015** | **1897 (91 %)** |
| 0.01 | 1990 (96 %, plus laxiste) |

**`score_margin=0.015` retenu** : couverture quasi identique au run bge-small
précédent (91 % contre 90,4 %), donc une sélectivité comparable entre les deux
expériences -- cohérence voulue plutôt que coïncidence.

## Hyperparamètre `top_k`

Choisi empiriquement (avec bge-small, avant le changement de modèle) en comparant
la couverture obtenue (paires avec au moins un hard negative valide) :

| `top_k` | Paires avec hard negative (bge-small, margin=0.05) |
|---|---|
| 20  | 1376 (66 %) |
| 50  | 1685 (81 %) |
| **100** | **1885 (90 %)** |

Gains décroissants (34 % → 19 % → 9,5 % de paires perdues) : au-delà de
`top_k=100` (déjà ~13 % des 776 chunks TRAIN), les candidats supplémentaires sont
de plus en plus loin dans le classement, donc de moins en moins "difficiles" --
ce qui irait à l'encontre du but des hard negatives. `top_k=100` conservé pour
e5-small (pas réévalué séparément, le compromis coverage/dureté ne dépend pas du
modèle d'embedding).

## Résultat retenu : modèle `e5-small`, `top_k=100`, `score_margin=0.015`

- `data/processed/pairs_train_hard.jsonl` : **1897 paires** (sur 2084 ; mêmes
  questions et positifs que `pairs_train.jsonl`, un hard negative en plus).
  Minées avec **e5-small**, le modèle réellement entraîné (`config.yaml`, Kamal).
- 187 paires (9,0 %) sans candidat valide après filtrage : écartées, pas
  remplacées par un hard negative de moindre qualité. Perte documentée, acceptée.
- Candidats écartés par règle (cumulés sur toutes les questions) :
  même page = 19 047, texte dupliqué = 0, score trop proche = 39 297.

## Leçon retenue

Le seuil `score_margin` d'une règle de filtrage par score n'est **pas portable
d'un modèle d'embedding à l'autre** : chaque modèle a sa propre échelle de
similarité cosinus. Si le modèle de minage change à nouveau (ou si Ayoub confirme
finalement bge-small après son test), refaire le diagnostic de distribution des
écarts de score avant de réutiliser un seuil déjà calibré pour un autre modèle.

## Contrôle manuel des faux négatifs (S2)

Échantillon de 30 exemples relus (un à un, requête + positif + hard negative
retenu) dans `docs/hard_negatives_review_sample.jsonl`, annotés avec
`is_false_negative` et comptés par `src.hard_negatives.count_true_false_negatives()`.

**Résultat : 1/30 vrai faux négatif (3,3 %).** Le seul cas trouvé : un candidat
quasi-identique au positif (même extrait de console, même URL locale
`http://127.0.0.1:8000`) -- un quasi-doublon que la règle "texte identique"
(comparaison exacte) ne détecte pas. Les 29 autres candidats sont des hard
negatives valides : sujet proche (même domaine FastAPI/Python, parfois même
page voisine déjà filtrée), mais ne répondent pas à la question posée.

Limite à déclarer (voir `docs/ai_usage.md`) : cette relecture a été faite avec
l'aide de Claude plutôt que par un membre de l'équipe seul -- à spot-checker
avant la soutenance.

## S4 — Entraînement avec les hard negatives

Config figée par Kamal (J4) : `e5-small-v2`, batch 32, 3 époques, lr 2e-5,
`max_seq_length` 512, seed 42, MNRL scale 20. 1742 paires d'entraînement /
155 de validation (split par page) -- cohérent avec les 1897 lignes de
`pairs_train_hard.jsonl` (1742 + 155 = 1897).

**`model_hard` déjà entraîné par Kamal sur Colab T4** (7064 Mo GPU, ~3 min pour
3 époques) : retenu comme modèle officiel pour le rapport, pas de ré-entraînement
en double (non-déterminisme GPU -> deux modèles légèrement différents sinon).
`pairs_train_hard.jsonl` ne doit plus être modifié à partir de maintenant (figé,
comme `config.yaml`).

Logs récupérés sur le Drive de Kamal (`outputs/logs/model_hard_run_info.json`,
`model_hard_train_log.json`) et courbes générées avec `scripts/plot_curves.py` ->
`docs/figures/`. `git_commit` du run (`2cdfff3`) confirme qu'il a bien entraîné
sur le `pairs_train_hard.jsonl` fusionné dans `main` (PR #3, e5-small).

**Résultat `model_hard`** (validation : 155 paires, pages jamais vues en train) :

| Méthode | Paires train | Étapes | Temps total (s) | s/époque | Mémoire GPU max (Mo) | Loss train finale | nDCG@10 validation |
|---|---|---|---|---|---|---|---|
| Hard negatives | 1742 | 165 | 186,0 | 62,0 | 7064 | 0,5574 | 0,7953 |

Autres métriques de validation : accuracy@1 = 0,594, accuracy@5 = 0,948,
accuracy@10 = 0,987, MRR@10 = 0,733.

## Aperçu précoce in-batch vs hard (PAS la comparaison S5 officielle)

Logs de `model_inbatch` (Kamal) également récupérés -- mêmes 1742 train /
155 validation, même config, même commit. `scripts/plot_curves.py` produit
maintenant le tableau et les courbes superposées :

| Méthode | Paires train | Étapes | Temps total (s) | s/époque | Mémoire GPU max (Mo) | Loss train finale | nDCG@10 validation |
|---|---|---|---|---|---|---|---|
| In-batch | 1742 | 165 | 107,4 | 35,8 | 3888 | 0,3651 | **0,8153** |
| Hard negatives | 1742 | 165 | 186,0 | 62,0 | 7064 | 0,5574 | 0,7953 |

**Sur cette validation, in-batch fait légèrement mieux que hard negatives**
(nDCG@10 : 0,815 contre 0,795), et coûte moins cher (107 s / 3,9 Go contre
186 s / 7,1 Go). La loss finale plus haute du mode hard est normale et pas
comparable directement (un candidat difficile de plus dans le softmax, voir
tâche K4) ; la comparaison valable est sur la métrique de validation.

**Ce résultat n'est pas encore le résultat final (S5).** Cette validation
vient de 155 paires tirées du TRAIN (seed 42, mêmes pages jamais entraînées
dessus) -- utile comme signal rapide, mais la comparaison qui compte est
celle d'Ayoub (A5) sur le vrai jeu de test gelé (J2), avec Recall@k/MRR/nDCG,
une fois les 3 modèles (baseline, in-batch, hard) évalués avec le même script.
Si ce résultat se confirme sur le test d'Ayoub, c'est un résultat acceptable
et à analyser normalement (faux négatifs restants, volume de paires hard
perdues -- 9 % sans candidat --, seuil `score_margin` à retravailler), pas un
échec : le plan le prévoit explicitement ("les hard negatives ne font pas
mieux -- c'est acceptable, le professeur note la démarche").

## Reproduire

```powershell
.venv\Scripts\python.exe scripts\build_hard_pairs.py --model e5-small --top-k 100 --score-margin 0.015
```
