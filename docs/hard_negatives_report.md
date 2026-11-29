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

Échantillon de 30 exemples à relire à la main dans
`docs/hard_negatives_review_sample.jsonl` (généré par
`sample_for_manual_review()` / `scripts/build_hard_pairs.py`, régénéré pour
e5-small). Chaque ligne a un champ `is_false_negative` à remplir ; une fois
annoté, `src.hard_negatives.count_true_false_negatives()` donne le chiffre pour
le rapport. **Relecture manuelle pas encore faite** -- à compléter avant la
rédaction finale.

## Reproduire

```powershell
.venv\Scripts\python.exe scripts\build_hard_pairs.py --model e5-small --top-k 100 --score-margin 0.015
```
