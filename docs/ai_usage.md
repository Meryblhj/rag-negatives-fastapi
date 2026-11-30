# Déclaration d'usage de l'IA (obligatoire dans le rapport)

| Outil | Usage | Par qui |
|---|---|---|
| Claude | Explication du sujet, aide au code, relecture | (à compléter) |
| LLM de génération (Gemini / Groq / Qwen) | Génération des paires (question, passage) | (à compléter) |

## Génération des paires par LLM
- LLM utilisé : 
- Prompt exact : 
- Nombre d'exemples générés : 
- Plan B si quota atteint : Qwen 0.5B/1.5B en local sur Colab

## Relecture manuelle des hard negatives (S2, Soufiane)
- Outil : Claude (assistant de code), utilisé pour juger si le candidat retenu
  comme hard negative répond lui aussi à la question (relecture des 30 exemples
  de `docs/hard_negatives_review_sample.jsonl`, un à un, avec justification).
- Résultat : **1/30 vrai faux négatif (3,3 %)** -- exemple où le candidat partage
  un extrait de console quasi identique au positif (même URL locale), un
  quasi-doublon de texte que la règle automatique "texte identique" (exacte)
  n'a pas détecté.
- Limite déclarée : jugement automatisé, pas celui d'un membre de l'équipe.
  À relire/valider par un humain avant la soutenance (le professeur peut poser
  des questions individuelles sur cette partie).
