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

Return only valid JSON, with no text before or after, in exactly this format:
{"queries": [{"style": "full_question", "query": "..."}, {"style": "keywords", "query": "..."}, {"style": "how_to", "query": "..."}]}

Passage:
"""
{chunk_text}
"""

## Exemple attendu

Passage : explique que `Query(max_length=50)` limite la longueur d'un paramètre de requête.

{"queries": [{"style": "full_question", "query": "How can I limit the length of a query parameter?"}, {"style": "keywords", "query": "query parameter max length validation"}, {"style": "how_to", "query": "how to reject query strings that are too long"}]}

## Justification des règles (pour le rapport)

- Styles variés : les vrais utilisateurs écrivent de plusieurs façons.
- Pas de copie : sinon le modèle apprend à retrouver des mots identiques, pas du sens.
- Question autonome : en recherche, le passage n'est pas visible au moment de la question.
- Meilleure réponse : évite les questions vagues, que l'on filtre ensuite en M4.
- Règle code : environ un tiers des chunks d'entraînement sont presque uniquement du code ; sans cette règle, le LLM poserait des questions sur des noms de variables que personne ne cherche.