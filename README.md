# RAG technique : stratégies de négatifs (FastAPI)

Projet Deep Learning – Master ADIA – Université Ibnou Zohr (Pr. Anass Garbaz).

**Question de recherche** : fine-tuner un petit modèle d'embeddings (e5-small / bge-small) avec
des négatifs in-batch ou des hard negatives améliore-t-il le retrieval sur la documentation FastAPI ?

## Équipe et responsabilités
| Membre | Rôle | Notebook |
|---|---|---|
| Wafa Lotfy | Corpus & données | `01_corpus.ipynb` |
| Maryem Mahtaj | Paires (LLM) & baseline | `02_pairs.ipynb`, `03_baseline.ipynb` |
| Kamal Lotfi | Script commun & in-batch | `04_train_inbatch.ipynb` |
| Soufiane Tidrarini | Hard negatives | `05_train_hard.ipynb` |
| Ayoub Touabi | Test & évaluation | `06_eval.ipynb` |

Le plan détaillé (tâches, ordre, jalons) est dans `docs/Plan_de_projet_RAG.pdf`.

## Structure
- `data/raw` : documentation brute (non versionnée)
- `data/processed` : chunks, paires d'entraînement, jeu de test
- `src/` : config, métriques (et plus tard retrieval, évaluation)
- `notebooks/` : un notebook par personne pour éviter les conflits
- `outputs/` : figures et checkpoints
- `docs/` : plan de projet, déclaration IA, contributions

## Règles de travail
1. Chacun travaille dans **ses** fichiers. On ne modifie pas le fichier d'un autre sans le prévenir.
2. Chaque fichier partagé (voir le contrat de données dans le plan) garde les mêmes noms de champs.
3. Un message de commit clair à chaque envoi (ex. « W4 : split train/test par page »).
4. Aucune clé API dans le dépôt (secrets Colab).
5. Jeu de test gelé après validation : personne ne le modifie.

## Reproduire
1. Ouvrir `notebooks/00_setup.ipynb` dans Colab ou Kaggle (GPU T4).
2. Exécuter les cellules dans l'ordre. Seed fixée à 42.
