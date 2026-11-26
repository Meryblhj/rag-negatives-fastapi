# Prompt de génération des paires (M1)

Version 2.1 · Auteur : Maryem Mahtaj · Versions 1 et 2 testées les 2026-11-25 et 2026-11-26 (voir « Historique des versions »)

## Prompt

You are helping build a training set for a search engine over the Python and FastAPI documentation.
Below is one passage from the documentation. Write 3 different search queries that a
developer might type, such that this passage contains the answer.

Rules:
1. Write in English.
2. Use three different styles, one query per style:
   - "full_question": a complete question ending with a question mark.
   - "keywords": 3 to 7 keywords, no verb needed, no question mark, including at least one
     term that is specific to this passage.
   - "how_to": a request starting with "how to" or "how do I".
3. Do not copy phrases of more than 4 consecutive words from the passage. Rephrase.
4. Each query must make sense on its own. Never write "this text", "this passage",
   "the code above" or "the example".
5. The passage must be the best answer to each query, not just a related one.
6. If the passage is mostly code, write queries about the TASK the code solves
   (for example "how to create a JWT access token with an expiry time"), never about
   variable names, function names or line numbers.
7. If the passage has no useful information for a developer (only a banner, a list of
   links, an introduction or transition sentence, or a very short note), return {"queries": []}.
8. Target the specific point of this passage. Other passages of the same page cover the same
   topic, so each query must include the precise detail (a parameter, a behavior, a condition,
   a version) that makes THIS passage the best answer, not only its general topic.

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
- Les chunks de moins de 40 mots ne sont pas envoyés au LLM : 12 chunks d'entraînement font entre 30 et 39 mots, ce sont surtout
  des phrases d'introduction ou de transition (le LLM n'a pas toujours respecté la règle 7 sur ce type de passage).
- Les chunks du jeu de test ne sont jamais envoyés (génération sur le split `train` uniquement).
- Le corpus contient aussi des pages de la doc Python (103 chunks) : le prompt parle donc de
  « Python and FastAPI documentation ».

## Justification des règles (pour le rapport)

- Styles variés : les vrais utilisateurs écrivent de plusieurs façons.
- Pas de copie : sinon le modèle apprend à retrouver des mots identiques, pas du sens.
  Un LLM compte mal les mots : cette règle est aussi vérifiée par code en M4.
- Question autonome : en recherche, le passage n'est pas visible au moment de la question.
- Meilleure réponse : évite les questions vagues, que l'on filtre ensuite en M4.
- Règle code : environ un tiers des chunks d'entraînement (33 %) sont majoritairement du code
  (plus de 70 % des lignes) ; sans cette règle, le LLM poserait des questions sur des noms de
  variables que personne ne cherche.
- Règle de sortie vide (7) : évite d'inventer des questions sur un passage sans contenu utile
  (bannière, introduction, transition).
- Règle du point précis (8), ajoutée après le test de la Version 1 : plusieurs chunks d'une même
  page traitent du même sujet ; sans détail précis, la question aurait plusieurs bonnes réponses
  et le positif ne serait plus « la meilleure réponse ».

## Historique des versions

**Version 1** (règles 1 à 7, la règle 7 ne mentionnait pas les introductions) : testée sur
10 chunks d'entraînement tirés avec la seed 42 (4 texte, 4 code, 2 courts).

Résultats : 10/10 JSON valides, 10/10 avec les 3 styles, aucune formule du type « this passage »,
et les requêtes sur les chunks de code portent bien sur la tâche et non sur des noms de fonctions.

Défauts observés, qui ont conduit à la Version 2 :
- Chunk 8 (server-sent events) : questions trop générales. Le passage porte sur le fait d'omettre
  le type de retour, mais les questions portent sur les SSE en général : plusieurs chunks de la
  page y répondent.
- Chunk 10 (introduction de la page sécurité) : passage d'introduction sans information
  précise, questions vagues, et une question reprend 5 mots consécutifs du passage.
- Chunk 2 : requête « keywords » un peu générique.
- Chunk 3 : alerte de copie due à un défaut du contrôle automatique (le numéro de version 0.110.0
  était coupé en 3 mots). Corrigé dans le script : fausse alerte.

Modifications de la Version 2 : règle 8 ajoutée, règle 7 étendue aux introductions, style
« keywords » avec un terme spécifique.

**Version 2** (ajout de la règle 8, règle 7 étendue, mot spécifique dans « keywords ») : même tirage
de 10 chunks, même modèle, 2026-11-26.

Résultats : 10/10 JSON valides, 10/10 avec les 3 styles. Les questions sont plus précises : le chunk 8
porte maintenant sur l'omission du type de retour avec EventSourceResponse, le chunk 2 sur `scope_str` et
l'en-tête WWW-Authenticate, le chunk 3 sur le changement de comportement de la version 0.110.0.

Défauts restants :
- 4 requêtes « keywords » sur 10 font 7 mots (la règle en demandait 6 au maximum) : l'ajout d'un terme
  spécifique les allonge. Une recherche par mots-clés de 7 mots reste réaliste.
- Chunk 10 (introduction de 35 mots) : le LLM n'a pas renvoyé une liste vide malgré la règle 7, et une
  requête reprend 5 mots consécutifs dont « how to add security to ».

**Version 2.1** (modifications sans nouvel appel au LLM) : limite du style « keywords » relevée à 7 mots
(prompt et contrôle automatique) ; seuil minimal de génération porté à 40 mots, ce qui écarte les chunks
d'introduction trop courts (12 chunks sur 776) ; les requêtes trop proches du passage seront traitées au
filtrage M4 (recouvrement de mots) plutôt que par le prompt, car un LLM compte mal les mots.

## Test sur 10 chunks : Version 1

Modèle : gemini-flash-lite-latest · température 0,7 · 2026-11-25 · tirage seed 42.

| # | chunk_id | Type | JSON valide | 3 styles | Pas de copie | Autonome | Problème observé |
|---|---|---|---|---|---|---|---|
| 1 | chunk_8c246b25b1e6 | texte | ✅ | ✅ | ✅ | ✅ | |
| 2 | chunk_82c9bf729e07 | texte | ✅ | ✅ | ✅ | ✅ | keywords un peu génériques |
| 3 | chunk_dd735d40725f | texte | ✅ | ✅ | ✅ | ✅ | fausse alerte de copie (numéro de version) |
| 4 | chunk_cbb01c065a09 | texte | ✅ | ✅ | ✅ | ✅ | |
| 5 | chunk_93fbc6d7a856 | code | ✅ | ✅ | ✅ | ✅ | |
| 6 | chunk_014ab91fd559 | code | ✅ | ✅ | ✅ | ✅ | |
| 7 | chunk_ad1b6587749f | code | ✅ | ✅ | ✅ | ✅ | plusieurs chunks de la page parlent de JWT et scopes (ambiguïté possible) |
| 8 | chunk_69050330c1c8 | code | ✅ | ✅ | ✅ | ✅ | questions trop générales (SSE) |
| 9 | chunk_3eb1c52a1cc9 | court | ✅ | ✅ | ✅ | ✅ | |
| 10 | chunk_6e151363b351 | court | ✅ | ✅ | ❌ | ✅ | introduction vague + copie de 5 mots |

## Test sur 10 chunks : Version 2

Modèle : gemini-flash-lite-latest · température 0,7 · 2026-11-26 · même tirage (seed 42).

| # | chunk_id | Type | JSON valide | 3 styles | Pas de copie | Autonome | Problème observé |
|---|---|---|---|---|---|---|---|
| 1 | chunk_8c246b25b1e6 | texte | ✅ | ✅ | ✅ | ✅ | |
| 2 | chunk_82c9bf729e07 | texte | ✅ | ✅ | ✅ | ✅ | amélioré : questions sur scope_str et WWW-Authenticate |
| 3 | chunk_dd735d40725f | texte | ✅ | ✅ | ✅ | ✅ | |
| 4 | chunk_cbb01c065a09 | texte | ✅ | ✅ | ✅ | ✅ | keywords de 7 mots ; questions centrées sur la dernière phrase (walkthrough) |
| 5 | chunk_93fbc6d7a856 | code | ✅ | ✅ | ✅ | ✅ | keywords de 7 mots |
| 6 | chunk_014ab91fd559 | code | ✅ | ✅ | ✅ | ✅ | |
| 7 | chunk_ad1b6587749f | code | ✅ | ✅ | ✅ | ✅ | |
| 8 | chunk_69050330c1c8 | code | ✅ | ✅ | ✅ | ✅ | corrigé : porte sur l'omission du type de retour ; noms techniques présents dans le texte du passage |
| 9 | chunk_3eb1c52a1cc9 | court | ✅ | ✅ | ✅ | ✅ | keywords de 7 mots |
| 10 | chunk_6e151363b351 | court | ✅ | ✅ | ❌ | ✅ | introduction : règle 7 non respectée ; copie de « how to add security to » |

Décision : Version 2.1 conservée pour la génération complète. Les cas résiduels (introductions, copies
proches) sont traités par le seuil de 40 mots et le filtrage M4.

## Paramètres de génération

- LLM utilisé : Gemini, alias `gemini-flash-lite-latest` (pour la génération finale, fixer un nom de
  modèle précis si possible : un alias « latest » peut changer de comportement)
- Température : 0,7
- Date des tests : 2026-11-25
- Quotas gratuits du modèle (requêtes par minute / par jour) : à noter
- Chunks traités / paires obtenues : à remplir après la génération complète
- Plan B si quota atteint : Groq, puis Qwen 0,5B ou 1,5B sur Colab
Température de génération : 0,3 ; deux exécutions à 0,7 ont donné des résultats différents (variance)

## Test final : Version 2.1, température 0,3

Modèle : gemini-flash-lite-latest · température 0,3 · 2026-11-26 · même tirage (seed 42).

| # | chunk_id | Type | JSON valide | 3 styles | Pas de copie | Autonome | Problème observé |
|---|---|---|---|---|---|---|---|
| 1 | chunk_8c246b25b1e6 | texte | ✅ | ✅ | ✅ | ✅ | |
| 2 | chunk_82c9bf729e07 | texte | ✅ | ✅ | ❌ | ✅ | copie de 5 mots : « in the WWW-Authenticate header » (terme technique) |
| 3 | chunk_dd735d40725f | texte | ✅ | ✅ | ✅ | ✅ | keywords de 9 mots |
| 4 | chunk_cbb01c065a09 | texte | ✅ | ✅ | ✅ | ✅ | |
| 5 | chunk_93fbc6d7a856 | code | ✅ | ✅ | ✅ | ✅ | |
| 6 | chunk_014ab91fd559 | code | ✅ | ✅ | ✅ | ✅ | |
| 7 | chunk_ad1b6587749f | code | ✅ | ✅ | ✅ | ✅ | keywords de 8 mots |
| 8 | chunk_69050330c1c8 | code | ✅ | ✅ | ✅ | ✅ | keywords de 8 mots |
| 9 | chunk_3eb1c52a1cc9 | court | ✅ | ✅ | ❌ | ✅ | copie de 5 mots : « avoid blocking the event loop » (expression technique) ; keywords de 8 mots |
| 10 | chunk_6e151363b351 | court | ✅ | — | — | — | liste vide : règle 7 respectée |

Température de génération retenue : 0,3. Les trois exécutions (2026-11-25 à 0,7, puis 2026-11-26 à 0,7 et à 0,3)
donnent des résultats différents : le LLM est variable. Les cas résiduels (keywords trop longs,
expressions techniques reprises du passage) sont traités au filtrage M4 par du code.