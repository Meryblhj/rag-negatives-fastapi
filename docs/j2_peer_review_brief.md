# Brief de relecture indépendante — Jeu de test J2

**Projet :** RAG technique et stratégies de négatifs — Master ADIA, Université Ibnou Zohr (Pr. Anass Garbaz).
**Jalon concerné :** J2 — jeu de test gelé.
**Rédacteur :** Ayoub Touabi (responsable test & évaluation).
**Document lié :** `docs/guide_annotation.md`, section 6.

---

## 1. Objectif de cette relecture

Le plan du professeur exige qu'**au moins 20 questions** du jeu de test soient
relues indépendamment par un autre membre de l'équipe avant le gel J2. Cette
relecture protège le projet contre trois risques :

1. Des questions ambiguës (plusieurs passages valides) qui fausseraient la
   mesure du retrieval pour tous les modèles.
2. Des passages « gold » qui ne répondent pas réellement à la question posée.
3. Une fuite involontaire entre l'entraînement et le test.

Le jeu de test gelé servira à comparer **la baseline, le modèle in-batch et le
modèle hard negatives** sur les mêmes 910 chunks. Un jeu de test biaisé invalide
toute la comparaison. C'est pourquoi la relecture doit être faite **par un humain
qui ne connaît pas le passage gold proposé**.

**Note de transparence IA.** Les questions candidates ont été rédigées **avec
assistance IA** — voir `docs/ai_usage.md` (brouillon assisté par Claude, distinct
du LLM utilisé pour générer les paires d'entraînement). Elles **ne sont pas**
des questions indépendamment rédigées par un humain. **Ayoub est responsable**
de leur relecture, de leur édition et de l'approbation de leur formulation finale ;
il doit pouvoir expliquer, pour chaque question retenue, pourquoi elle est claire
et réaliste. La relecture demandée dans ce brief ne remplace pas cette
responsabilité — elle la complète.

---

## 2. Rôle du relecteur

Vous êtes relecteur indépendant. Vous ne réécrivez pas les questions : vous les
**jugez**. Pour chacune, vous produisez un verdict et un commentaire court.

Vous recevez dans un premier temps :

- `docs/j2_peer_review_brief.md` (ce document)
- `docs/j2_peer_review_questions.md` — **21 questions seules**, sans le passage gold.

Vous ne recevez **pas** tout de suite :

- `docs/j2_peer_review_key.md` — contient le `gold_chunk_id`, la page et un extrait
  du passage proposé. **Ne l'ouvrez pas** avant d'avoir rempli le tableau des
  verdicts initiaux.

Après avoir noté votre jugement initial sur les 21 questions, vous ouvrez la clé
et vérifiez que le passage proposé répond bien à la question. Vous complétez alors
la colonne « commentaire » pour chaque cas que vous jugez utile.

Le nombre minimum imposé est de 20 questions relues ; les 21 fournies en contiennent
une de marge. Si une question vous semble à écarter, ne la remplacez pas — notez-la
et laissez la marge au rédacteur.

Votre verdict est un signal de qualité, pas une décision finale. Chaque verdict
`AMBIGUOUS` ou `WRONG-GOLD` que vous rendez sera **investigué par Ayoub** et
discuté au niveau équipe avant décision (voir §7). Aucun de vos verdicts n'est
ignoré en silence.

---

## 3. Procédure (dans cet ordre strict)

**Étape 1 — Lecture à l'aveugle.**
Ouvrez uniquement `j2_peer_review_questions.md`. Pour chaque question, lisez la
formulation et demandez-vous si un développeur qui lit uniquement la doc FastAPI
ou Python pourrait y répondre. Écrivez votre verdict (voir §5) et un commentaire
de 1 à 2 phrases. **Ne consultez pas la clé.**

**Étape 2 — Vérification du passage gold.**
Ouvrez `j2_peer_review_key.md`. Pour chaque question, lisez le passage gold proposé
et vérifiez dans le corpus (`data/chunks.jsonl`) qu'il répond bien à la question.
Si un **autre passage** répond aussi bien ou mieux, notez-le : c'est le cas le plus
utile à signaler.

**Étape 3 — Remplissage des tableaux finaux.**
Le tableau **8.1** (verdicts initiaux) est rempli pendant l'étape 1, **avant**
d'ouvrir la clé. Le tableau **8.2** (vérification du passage gold) est rempli
après l'étape 2. **Ne modifiez pas** vos verdicts initiaux après avoir vu la
clé : consignez vos nuances dans le tableau 8.2 seulement. Ayoub documente
ensuite la décision finale de l'équipe dans les notes de revue partagées
(voir §7), pas dans ces tableaux.

---

## 4. Critères pour juger la question

Une bonne question de test (voir `docs/guide_annotation.md`, sections 2 et 3) :

- est rédigée **en anglais**, cohérente avec la langue de la doc et du modèle ;
- est **réaliste** : un développeur la poserait telle quelle, pas une question
  d'examen vague du type « What is FastAPI? » ;
- est **autonome** : elle ne contient ni « this passage », ni « the code above »,
  ni « the example », ni aucune référence déictique au texte ;
- est **précise** : elle appelle une réponse ciblée (une fonction, un paramètre,
  un comportement, un cas particulier) ;
- n'est **pas une recopie** de phrases du passage — l'usage de termes techniques
  (noms de classes, paramètres) reste autorisé ;
- a une **réponse directe et complète** dans le passage gold proposé.

Signalez immédiatement toute question qui ne respecte pas un de ces critères.

---

## 5. Catégories de verdict (à utiliser exactement)

| Verdict | Signification |
|---|---|
| **OK** | Question claire, autonome, en anglais ; le passage gold y répond directement. |
| **AMBIGUOUS** | Un autre passage du corpus répond aussi bien ou mieux ; ou la question est trop vague ; ou elle peut être interprétée de plusieurs façons. |
| **WRONG-GOLD** | Le passage gold ne répond pas à la question, ou seulement partiellement. |
| **SUGGESTED REFORMULATION** | Le concept de la question est bon, mais la formulation est à améliorer ; proposer une version reformulée. |

Un verdict `OK` signifie « je valide » : le rédacteur conservera la question,
sous réserve des conditions de gel J2 (§9.1). Un verdict différent déclenche
l'investigation décrite au §7.

---

## 6. Identifier un autre passage valide

Quand vous soupçonnez qu'un autre passage du corpus répond aussi bien à la question :

1. Notez le `chunk_id` ou au moins la page et la section dans la colonne
   « Alternative relevant chunk (if any) » du tableau 8.2.
2. Indiquez si le passage alternatif **remplace** le gold ou **complète** la
   réponse (les deux cas existent — la décision n'est pas la même).
3. Précisez si le passage alternatif est du split `train` ou `test` (visible dans
   `data/chunks.jsonl`). Un passage `train` qui répond aussi à une question test
   n'est pas une fuite, mais il doit être signalé : la politique du projet est
   d'annoter **toutes** les réponses pertinentes avant de figer la question, ou de
   l'écarter si l'ambiguïté n'est pas réductible.

Utiliser un outil de recherche lexicale ou vectorielle pour trouver des candidats
est autorisé, mais le verdict final est **humain**. Ne vous fiez pas uniquement
au score : lisez le passage.

---

## 7. Gestion des désaccords et des verdicts non-OK

Le but de cette section est simple : **aucun verdict n'est ignoré en silence**,
et aucune question n'est écartée ou conservée sans trace.

Pour chaque verdict `AMBIGUOUS` ou `WRONG-GOLD` :

1. **Ayoub investigue le cas.** Il consigne les preuves : le chunk alternatif
   cité, la citation exacte du corpus, la raison précise de l'ambiguïté ou du
   mauvais appariement. Ces éléments sont consignés dans les **notes de revue
   partagées** de l'équipe, avec référence à la question concernée — **pas**
   dans les tableaux de la §8, qui restent réservés au relecteur.
2. **La décision est prise au niveau équipe**, pas par une seule personne.
   Ayoub propose (conserver / écarter / reformuler) ; la décision est
   documentée par écrit avec la justification et la date. Le relecteur en est
   informé.
3. **Ayoub ne peut pas écarter un verdict `AMBIGUOUS` ou `WRONG-GOLD` de sa
   propre initiative sans investigation.** S'il juge qu'un verdict est
   contestable, il documente la contestation et le relecteur reprend la question
   avec les preuves fournies — c'est une deuxième lecture documentée, pas un
   override unilatéral.
4. **S'il n'y a toujours pas d'accord après investigation,** la question est
   écartée par prudence : un jeu de test plus petit et propre vaut mieux qu'un
   jeu plus grand et biaisé.

Pour un verdict `SUGGESTED REFORMULATION` : Ayoub propose la version reformulée,
la consigne, et fait revalider la question par le relecteur (une passe courte,
pas une relecture complète). Une fois validée, la question compte comme relue.

Pour un verdict `OK` : la question est conservée, sous réserve qu'elle satisfasse
toujours les conditions de gel J2 (§9.1).

---

## 8. Tableaux de résultats (à remplir par le relecteur)

**Ordre obligatoire.** Le tableau **8.1** se remplit **avant** d'ouvrir la clé
des passages gold. Le tableau **8.2** se remplit **après**. Vos verdicts initiaux
du 8.1 doivent être **conservés tels quels** — le tableau 8.2 peut les confirmer
ou les nuancer, mais **ne les remplace pas**. Si un verdict change après lecture
du gold, la raison doit être écrite dans la colonne « Final comment » du 8.2.

### 8.1 — Relecture initiale à l'aveugle (AVANT d'ouvrir la clé)

:
À cette étape, le verdict AMBIGUOUS concerne uniquement la formulation de la question. Les passages alternatifs seront examinés lors de l'étape 2.

À remplir pendant l'étape 1, **avant** de consulter `docs/j2_peer_review_key.md`.
Colonne « Initial verdict » : exactement une des quatre catégories du §5.

| Query ID | Initial verdict | Initial comment |
|---|---|---|
| q002 |  |  |
| q003 |  |  |
| q004 |  |  |
| q005 |  |  |
| q006 |  |  |
| q007 |  |  |
| q008 |  |  |
| q009 |  |  |
| q010 |  |  |
| q011 |  |  |
| q012 |  |  |
| q013 |  |  |
| q014 |  |  |
| q015 |  |  |
| q016 |  |  |
| q017 |  |  |
| q018 |  |  |
| q019 |  |  |
| q020 |  |  |
| q021 |  |  |
| q022 |  |  |

### 8.2 — Vérification du passage gold (APRÈS avoir ouvert la clé)

À remplir pendant l'étape 2, **après** avoir consulté `docs/j2_peer_review_key.md`.
- Colonne « Gold passage correct? » : **Yes** / **No** / **Uncertain**.
- Colonne « Final reviewer verdict » : exactement une des quatre catégories du §5
  (**OK** / **AMBIGUOUS** / **WRONG-GOLD** / **SUGGESTED REFORMULATION**).
- Colonne « Final comment » : si votre verdict change par rapport à 8.1, expliquez
  pourquoi (obligatoire). Sinon, 1 phrase suffit.

| Query ID | Gold passage correct? | Alternative relevant chunk (if any) | Final reviewer verdict | Final comment |
|---|---|---|---|---|
| q002 |  |  |  |  |
| q003 |  |  |  |  |
| q004 |  |  |  |  |
| q005 |  |  |  |  |
| q006 |  |  |  |  |
| q007 |  |  |  |  |
| q008 |  |  |  |  |
| q009 |  |  |  |  |
| q010 |  |  |  |  |
| q011 |  |  |  |  |
| q012 |  |  |  |  |
| q013 |  |  |  |  |
| q014 |  |  |  |  |
| q015 |  |  |  |  |
| q016 |  |  |  |  |
| q017 |  |  |  |  |
| q018 |  |  |  |  |
| q019 |  |  |  |  |
| q020 |  |  |  |  |
| q021 |  |  |  |  |
| q022 |  |  |  |  |

**Identité du relecteur :** ______________________
**Date de la relecture :** ______________________

(À remplir par le relecteur. Ne pas inventer. Le rédacteur ne renseigne pas ces
champs à votre place.)

**Décision finale de l'équipe.** Ayoub consigne la décision finale (conservée /
écartée / reformulée puis validée) et sa justification **en dehors de ces
tableaux**, dans les notes de revue partagées de l'équipe (voir §7), en
référençant la question concernée.

---

## 9. Conditions de gel J2 et processus

### 9.1 Conditions de gel J2 (toutes requises)

Le gel J2 n'est déclaré qu'après vérification **de toutes** les conditions
ci-dessous. Aucune ne suffit seule, et un statut d'audit générique ne remplace
aucune d'elles.

1. **Relecture humaine effective.** Au moins 20 questions ont été relues par un
   autre membre de l'équipe. Pour chaque question relue, la section 8 contient :
   verdict, commentaire, identité du relecteur, date. Aucun verdict ne peut
   être produit par une IA ; une relecture assistée doit être déclarée dans
   `docs/ai_usage.md` et ne compte pas comme relecture humaine.
2. **Au moins 50 questions acceptées et valides.** Le fichier final
   `data/processed/test_queries.jsonl` contient ≥ 50 questions. Chacune a
   `query_id`, `query`, `gold_chunk_id`, `annotator` renseignés non vides ;
   `gold_chunk_id` pointe vers un chunk existant du split `test`.
3. **Aucune fuite confirmée non résolue.** L'audit A3
   (`scripts/audit_test_dataset.py`) ne rapporte **aucun** chevauchement
   exact ou normalisé entre une question test et une question d'entraînement,
   et **aucun** chunk test utilisé comme positif ou hard negative dans
   `pairs_raw.jsonl`, `pairs_train.jsonl` ou `pairs_train_hard.jsonl`.
4. **Aucun `WRONG-GOLD` ni `AMBIGUOUS` sérieux non résolu.** Tous les verdicts
   `AMBIGUOUS` et `WRONG-GOLD` ont été investigués par Ayoub, consignés et
   résolus (question écartée, ou reformulée puis revalidée). Il n'en reste
   aucun en attente au moment du gel.
5. **Tous les avertissements automatiques examinés et documentés.** Le rapport
   A3 sur `test_queries.jsonl` peut afficher `PASS` **ou** `REVIEW`. Si c'est
   `REVIEW`, chaque cas signalé (near-duplicates, `known_concerns`, diversité)
   doit être examiné **un par un** et son traitement consigné. **Un `REVIEW`
   générique non traité ne suffit pas** à déclarer J2 gelé.

### 9.2 Processus après la relecture

1. Ayoub compare les verdicts initiaux (8.1) au `gold_chunk_id` proposé et aux
   verdicts finaux (8.2).
2. Les verdicts `OK` sont conservés.
3. Chaque `AMBIGUOUS` / `WRONG-GOLD` est investigué (§7) et une décision
   documentée est prise.
4. Chaque `SUGGESTED REFORMULATION` est reformulée puis revalidée par le
   relecteur.
5. Ayoub vérifie que les 5 conditions du §9.1 sont toutes satisfaites.
6. Le fichier `data/processed/test_queries.jsonl` est écrit à partir des
   questions retenues.
7. Le script `scripts/audit_test_dataset.py` est relancé sur ce fichier final.
   Un statut `FAIL` bloque le gel. Un statut `PASS` ou `REVIEW` n'autorise le
   gel **que si** les conditions 1 à 5 du §9.1 sont documentées comme remplies.
8. Le gel J2 est ensuite annoncé à l'équipe par écrit, avec la date et le
   nombre de questions retenues.

---

## 10. Rappels

- **Ne pas ouvrir `docs/j2_peer_review_key.md` avant l'étape 1.** C'est le point
  central de cette relecture : elle doit être indépendante.
- **Aucune IA ne remplace votre verdict.** La relecture doit être humaine. Une
  relecture assistée par IA (même pour reformuler) doit être déclarée dans
  `docs/ai_usage.md` et ne compte pas comme relecture humaine.
- **Les questions candidates sont des brouillons assistés par IA.** Ayoub reste
  responsable de leur formulation finale et doit pouvoir expliquer chaque
  question conservée. Ne pas présenter le jeu comme entièrement rédigé à la main.
- **Aucun verdict n'est ignoré en silence.** Tout `AMBIGUOUS` / `WRONG-GOLD`
  est investigué et sa décision finale est documentée.
- **Vos verdicts initiaux (8.1) ne sont jamais réécrits.** Le tableau 8.2 peut
  les nuancer, il ne les remplace pas ; toute évolution est expliquée.
- **Aucune modification du fichier des questions.** Vos verdicts vont dans les
  tableaux 8.1 et 8.2, pas dans les fichiers de questions.
- **Aucune donnée du corpus n'est modifiée.** Vous lisez `data/chunks.jsonl` en
  lecture seule si nécessaire.
- **Le fichier `data/processed/test_queries.jsonl` n'existe pas encore.** Il sera
  créé à la fin du processus, uniquement après la relecture et la satisfaction
  de toutes les conditions du §9.1.