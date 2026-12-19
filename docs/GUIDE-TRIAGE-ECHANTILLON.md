# Préparer et évaluer un petit échantillon de triage

Tout se fait localement : le script n'envoie pas de requêtes réseau, n'affiche aucun texte source et ne modifie pas les annotations originales. Ne committer ni le lot normalisé ni l'échantillon enrichi.

## 1. Préparer un fichier d'entrée local

Créer un JSONL temporaire avec 10 à 20 cas issus de labels existants et autorisés. Chaque ligne doit avoir :

```json
{"item_id":"id-local-01","text":"texte source","reference_label":"NON"}
```

`reference_label` doit être le label déjà validé (`OUI`, `NON` ou `BACKLOG_CATALOGUE`), pas une prédiction. On peut aussi fournir `label` à la place. Le script accepte `text` ou `texte`; l'identifiant peut être `item_id`, `text_id` ou `phrase_numero`. Si l'on part de plusieurs fichiers locaux, faire cette normalisation dans un fichier temporaire ignoré, sans texte dans les logs ni dans Git.

## 2. Tirer et compléter l'échantillon

Depuis la racine du dépôt :

```bash
PYTHONPATH=src:. python tools/triage_sample.py prepare \
  --input /chemin/local/lot-normalise.jsonl \
  --output data/triage-sample-local.jsonl \
  --count 12 --seed 20261217
```

Le tirage est déterministe et répartit les lignes entre les labels présents. Dans le fichier résultat, l'annotateur complète `reason_code` et `triage_evidence` sans modifier `reference_label` :

- Pour un motif négatif observable, choisir `simple_mention`, `out_of_context`, `weak_trigger`, `quoted_only`, `negated_trigger`, `narrative_exclusion` ou `emotion_gate`. Le code racine et `negative_reason_code` peuvent porter le même motif. Ne pas employer les raisons de quota, proximité, ambiguïté ou préférence comme NON.
- Pour une preuve thématique, choisir un code de `topic_evidence_code` autorisé par le schéma; mettre `null` si aucun. Ne pas rédiger un nouveau texte libre à la place d'un code.
- Pour `atlas_coverage`, choisir `unknown` / `not_checked` si la vérification n'a pas été faite. Pour `confirmed_present` ou `confirmed_absent`, renseigner le SHA complet du pack Atlas, `scope_code`, méthode et IDs réellement trouvés. L'absence confirmée exige zéro ID et une revue complète du périmètre documenté. E5 top-k/similarité ne compte jamais comme vérification de couverture.
- Tout cas incomplet ou contradictoire reste admissible : l'évaluateur doit alors retourner « à vérifier ».

Les valeurs autorisées et contraintes formelles sont dans `data/schemas/triage-evidence-v1.schema.json`. L'outil réutilise le classifieur prototype et ignore les scores E5.

## 3. Évaluer localement

Après revue des champs :

```bash
PYTHONPATH=src:. python tools/triage_sample.py evaluate \
  --input data/triage-sample-local.jsonl
```

La sortie agrégée donne la distribution prédite et la matrice référence/prédiction, sans texte par cas. Avec 10–20 exemples, ce résultat sert à repérer les cas incohérents ou les abstentions attendues; ce n'est ni une métrique de qualité générale, ni une calibration, ni une validation de production. Si l'outil refuse une ligne, corriger le format plutôt que supprimer silencieusement le cas.

## Sécurité et statut

Les deux fichiers JSONL contiennent potentiellement du texte utilisateur : les conserver localement, ne pas les joindre à la CI ou à un ticket et les effacer selon les règles locales de conservation. L'outil ne lance ni entraînement ni export de modèle. Les annotations existantes et le gold ne sont pas modifiés. E5 reste un moteur de propositions top-3, sans intégration ni rôle décisionnel.
