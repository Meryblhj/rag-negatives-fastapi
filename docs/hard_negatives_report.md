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

## Modèle et hyperparamètre `top_k`

Modèle de minage : `bge-small` (choix d'équipe, à confirmer par le test d'Ayoub ;
`Retriever` accepte aussi `e5-small` via `--model`).

`top_k` (nombre de candidats cherchés avant filtrage) a été choisi empiriquement,
en comparant la couverture obtenue (paires avec au moins un hard negative valide) :

| `top_k` | Paires avec hard negative | Sans candidat valide |
|---|---|---|
| 20  | 1376 (66 %) | 708 (34 %) |
| 50  | 1685 (81 %) | 399 (19 %) |
| **100** | **1885 (90 %)** | **199 (9,5 %)** |

Les gains sont décroissants (34 % → 19 % → 9,5 %) : au-delà de `top_k=100`
(déjà ~13 % des 776 chunks TRAIN), les candidats supplémentaires sont de plus en
plus loin dans le classement, donc de moins en moins "difficiles" -- ce qui irait
à l'encontre du but des hard negatives. **`top_k=100` est retenu** comme réglage
final, avec `score_margin=0.05` (valeur par défaut, voir
`scripts/build_hard_pairs.py --help`).

## Résultat retenu (`top_k=100`, `score_margin=0.05`)

- `data/processed/pairs_train_hard.jsonl` : **1885 paires** (sur 2084 ; mêmes
  questions et positifs que `pairs_train.jsonl`, un hard negative en plus).
- 199 paires (9,5 %) sans candidat valide après filtrage : écartées, pas remplacées
  par un hard negative de moindre qualité. Perte documentée, acceptée.
- Candidats écartés par règle (cumulés sur toutes les questions) :
  même page = 20 031, texte dupliqué = 0, score trop proche = 40 744.

## Contrôle manuel des faux négatifs (S2)

Échantillon de 30 exemples à relire à la main dans
`docs/hard_negatives_review_sample.jsonl` (généré par
`sample_for_manual_review()` / `scripts/build_hard_pairs.py`). Chaque ligne a un
champ `is_false_negative` à remplir ; une fois annoté,
`src.hard_negatives.count_true_false_negatives()` donne le chiffre pour le rapport.
**Relecture manuelle pas encore faite** -- à compléter avant la rédaction finale.

## Reproduire

```powershell
.venv\Scripts\python.exe scripts\build_hard_pairs.py --top-k 100 --score-margin 0.05
```
