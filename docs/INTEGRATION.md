# Intégration Lectura — brouillon

> La section « API locale de second avis » ci-dessous décrit le prototype historique, pas le contrat courant. Pour l’intégration human-led, suivre `CONTRAT-LECTURA-ATLAS.md`, `AGENT-LECTURA-INTEGRATION.md` et `data/schemas/lectura-brain-v1.schema.json`.

Le contrat JSON versionné est défini dans `data/schemas/contract-v1.schema.json`. Son validateur Python est un prototype, pas encore un binding stable.

Aucun exemple Qt/C++, Java/Android ou JavaScript/Web n’est certifié : les runtimes ONNX des plateformes ne sont pas encore alignés et le tokenizer/prétraitement commun n’est pas choisi. Ne pas intégrer de modèle avant validation de ces points. Les vecteurs v1 sont dans `tests/vectors/contract-v1.json`; ils testent seulement la forme du contrat, pas la parité sémantique.

## API locale de second avis (prototype)

Le serveur `cerveau serveur` écoute uniquement sur `127.0.0.1` (port par défaut 8766); le contrôle Host/Origin refuse les hôtes non locaux. Endpoint `POST /api/v1/second-opinion`, `Content-Type: application/json` :

```json
{"phrase":"Le processus sauvegarde ses modifications.","selected_card_id":"INFO-071"}
```

ou par lot, les lignes étant des chaînes ou des objets avec fiche sélectionnée :

```json
{"phrases":["Une phrase sans choix.",{"phrase":"Une phrase avec choix.","selected_card_id":"INFO-071"}]}
```

Chaque résultat donne `top3` (id, titre, score cosinus), `near_top1_count` (nombre de fiches à moins de 0,01 du meilleur score, top-1 inclus), un indicateur `ranking_uncertain` informatif et `second_opinion.status`. Ce statut reste **« à vérifier »** : la présence du choix Lectura dans le top-3 n’est que concordance de récupération, pas confirmation humaine. `selected_in_top3` et `selected_rank` signalent cette concordance; le Cerveau ne confirme ni n’écarte seul une fiche. Les corps invalides reçoivent HTTP 400; maximum 300 phrases et 2 MB par requête. Le serveur ne journalise pas les requêtes ni les phrases par défaut; il ne conserve le résultat que temporairement en mémoire pour l’interface de test. Ne pas exposer ce prototype hors boucle locale.

### Faisabilité d’un vérificateur « aucune des trois » — non implémenté

L’encodeur E5 léger déjà employé (bi-encodeur, vecteurs normalisés 384 dimensions) peut fournir les trois similarités phrase-fiche, mais ne juge pas directement l’adéquation sémantique ou la suffisance de couverture. Le transformer en abstention « aucune ne convient » par seuil serait techniquement simple, mais le seuil n’est pas calibré, les jeux de développement sont IA/optimistes et les similarités se chevauchent entre bons résultats et Rust/Kubernetes sans fiche. Donc faisable comme piste de recherche, pas fiable/autorisé comme décision actuelle. Il faudrait un jeu indépendant annoté humainement incluant de vrais cas sans fiche, calibration séparée, contrôle des faux rejets et abstentions, puis validation multi-domaines; aucune décision automatique n’est proposée ici.
