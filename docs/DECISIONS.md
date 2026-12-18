# Décisions

- **2026-12-17 — Démarrer par les contrats et l’audit, pas par un modèle.** Le dépôt ne contient initialement que son titre et aucune donnée ni code du planificateur ; les métriques et modèles seraient spéculatifs. Garder les poids et exemples réels hors Git.
- **2026-12-17 — Source Lectura auditée en lecture seule depuis le HEAD public accessible.** Les chemins/noms demandés dans le brief ne correspondent pas au HEAD actuel ; noter les écarts explicitement plutôt que supposer leur contenu.
- **2026-12-17 — Licence MIT proposée, non adoptée sans validation.** Le brief autorise une proposition, pas une décision de licence pour les données/modèle.
- **2026-12-17 — Référence Lectura épinglée à `e563bbbdea5553ec62842a0e1a7b214bffeb1fd4`.** La branche `arena/d2229c4f-lectura` contient les sources et fixtures ; `main` (`04abfea49305c4681ddae8ca8f82fbfa5c595e88`) ne les contient pas. Le runner et CI sont figés à ce SHA. Toute mise à jour exigera une nouvelle décision ici et un rerun intégral. Le corpus n’est pas copié dans ce dépôt.
- **2026-12-17 — Évaluation 3.3 expose l’accord aux fixtures, pas une précision/F1 gold.** `attendu.json` fournit des sorties de référence, mais n’est pas un jeu annoté indépendant. Les sorties de concordance ne doivent pas être interprétées comme qualité humaine.
- **2026-12-17 — Annotation 3.4 est servie en boucle locale uniquement par défaut.** Les brouillons restent dans localStorage et les exports sont écrits localement en JSONL ; cela évite d’exposer les textes annotés sur le réseau.
- **2026-12-17 — Atlas de test figé pour la CI au commit `f7a15fcd74fb4f472ed63bc72be768d9d086791c`.** C’est le HEAD observé sur `initDV/atlas`; le workflow et le test d’intégration utilisent ce SHA afin de rendre les suggestions répétables. La source de production devra suivre la version du pack réellement installée, non cet échantillon source sans contrôle.
- **2026-12-17 — Cohérence intra-annotateur après 3 jours, tirage de 20.** Une règle locale choisie par défaut pour « quelques jours » ; pas une contrainte scientifique validée. Le résultat compare exactement action+fiche et reste descriptif, jamais une métrique de justesse.
- **2026-12-17 — Jeu d’or reste ignoré par Git.** Le chemin dédié est `data/gold/or.jsonl`; aucun texte Rak ne sera versionné automatiquement. Son absence entraîne un compte de zéro, sans mélange dans le train.

## Annotateur rapide — décisions de conception (2026-12-17)

- La nouvelle interface est une page unique sombre; les clics et l’état de file sont sauvegardés localement sous `data/annotations/` dans `queue-state.json` et `events.jsonl`. Les annotations user sont ajoutées à `annotations.jsonl` uniquement avec « Tout est bon » ou « Valider ma correction »; passer/difficile ne les exportent pas comme annotations.
- Les états de candidat exportés sont `placed`, `refused`, `added` et `not_selected`; ce dernier est une observation moteur non retenue et ne doit pas devenir une étiquette positive dans le pipeline. Les refus peuvent garder une des six raisons optionnelles.
- Le gold est isolé dans `gold-pass-1.jsonl`/`gold-pass-2.jsonl`, et les exports réguliers n’incluent pas les textes gold. La seconde passe exige 200 résultats achevés et trois jours d’attente.
- Les exemples embarqués sont explicitement synthétiques et leur scope `demo` les exclut de l’export d’entraînement.
- Le ré-audit aveugle est conservé et réintégré dans le panneau Outils replié : seuls les textes datant d’au moins trois jours sont proposés, les réponses initiales restent masquées et les désaccords sont journalisés séparément.
- Limites encore à lever avant d’affirmer la conformité complète : import JSONL actuellement réduit aux textes; vérifier l’export gold de la première passe et les règles pipeline; achever captures/guide et tester avec Atlas/Lectura épinglés. Pas de données personnelles ajoutées par ces changements.
