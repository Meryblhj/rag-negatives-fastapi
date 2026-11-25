# Prompt de génération des paires (M1)

Version 1 · Auteur : Maryem Mahtaj

## Prompt

You are helping build a training set for a search engine over the FastAPI documentation.
Below is one passage from the documentation. Write 3 different search queries that a
developer might type, such that this passage contains the answer.

Rules:
1. Write in English.
2. Use three different styles, one query per style:
   - "full_question": a complete question ending with a question mark.
   - "keywords": 3 to 6 keywords, no verb needed, no question mark.
   - "how_to": a request starting with "how to" or "how do I".
3. Do not copy phrases of more than 4 consecutive words from the passage. Rephrase.
4. Each query must make sense on its own. Never write "this text", "this passage",
   "the code above" or "the example".
5. The passage must be the best answer to each query, not just a related one.
6. If the passage is mostly code, write queries about the TASK the code solves
   (for example "how to create a JWT access token with an expiry time"), never about
   variable names, function names or line numbers.
7. If the passage has no useful information for a developer (only a banner, a list of
   links or a very short note), return {"queries": []}.

Return only valid JSON, with no text before or after, in exactly this format:
{"queries": [{"style": "full_question", "query": "..."}, {"style": "keywords", "query": "..."}, {"style": "how_to", "query": "..."}]}

Passage:
"""
{chunk_text}
"""

## Exemple attendu

Passage : explique que `Query(max_length=50)` limite la longueur d'un paramètre de requête.

{"queries": [{"style": "full_question", "query": "How can I limit the length of a query parameter?"}, {"style": "keywords", "query": "query parameter max length validation"}, {"style": "how_to", "query": "how to reject query strings that are too long"}]}

## Prétraitement du passage avant l'envoi au LLM

- Les ancres de titre de la forme `{ #...}` sont retirées avant l'envoi (elles sont présentes
  dans 480 des 763 chunks d'entraînement de 30 mots ou plus). Sans cela, le LLM peut en faire
  des requêtes que personne ne tape. Le chunk stocké dans `chunks.jsonl` n'est pas modifié.
- Les chunks de moins de 30 mots ne sont pas envoyés au LLM.
- Les chunks du jeu de test ne sont jamais envoyés (génération sur le split `train` uniquement).

## Justification des règles (pour le rapport)

- Styles variés : les vrais utilisateurs écrivent de plusieurs façons.
- Pas de copie : sinon le modèle apprend à retrouver des mots identiques, pas du sens.
  Un LLM compte mal les mots : cette règle est donc aussi vérifiée par code en M4.
- Question autonome : en recherche, le passage n'est pas visible au moment de la question.
- Meilleure réponse : évite les questions vagues, que l'on filtre ensuite en M4.
- Règle code : environ un tiers des chunks d'entraînement (33 %) sont majoritairement du code
  (plus de 70 % des lignes) ; sans cette règle, le LLM poserait des questions sur des noms de
  variables que personne ne cherche.
- Règle de sortie vide : évite d'inventer des questions sur un passage sans contenu utile.

## Test sur 10 chunks

Choisir 10 chunks du split `train` : 4 de texte, 4 majoritairement code, 2 courts.

| # | chunk_id | Type | JSON valide | 3 styles | Pas de copie | Autonome | Problème observé |
|---|---|---|---|---|---|---|---|
| 1 | | texte | | | | | |
| 2 | | texte | | | | | |
| 3 | | texte | | | | | |
| 4 | | texte | | | | | |
| 5 | | code | | | | | |
| 6 | | code | | | | | |
| 7 | | code | | | | | |
| 8 | | code | | | | | |
| 9 | | court | | | | | |
| 10 | | court | | | | | |

Décision : Version 1 conservée / Version 2 nécessaire (modifications : ...)

## Paramètres de génération (à remplir)

- LLM utilisé (nom + version) :
- Température :
- Date de génération :
- Chunks traités / paires obtenues :
- Plan B si quota atteint : Qwen 0,5B ou 1,5B sur Colab