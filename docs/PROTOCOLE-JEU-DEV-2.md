# Protocole — deuxième jeu exploratoire de phrases

## But et limites

Constituer un deuxième jeu de **30 à 40 phrases neuves** pour vérifier si les observations de `phrases-dev-30.txt` se reproduisent, notamment pour la concaténation de production et, à titre expérimental seulement, `champs_max`. Il s’agit toujours d’un jeu de développement, **pas** d’un test indépendant, pas d’un jeu d’entraînement et pas d’une base pour choisir un seuil ou modifier les poids.

Aucune phrase n’est générée dans ce protocole : Rak fournit les phrases et les fiches attendues.

## Constitution avant toute exécution du modèle

1. Écrire chaque phrase à partir de zéro. Écarter les 30 phrases actuelles **et leurs paraphrases**; vérifier aussi qu’on ne reprend pas seulement la même situation ou le même indice lexical avec quelques mots changés.
2. Prévoir 30–40 lignes de phrases : couvrir plusieurs domaines Atlas et inclure des cas où l’objet est dit avec des mots courants, des phrases indirectes, des formulations sans nom exact de fiche, ainsi que des pièges non techniques (récit, homonymie, lieu ou usage quotidien). Les pièges doivent avoir un jugement de référence explicite, y compris « aucune fiche Atlas pertinente » quand c’est le cas.
3. Avant d’exécuter Cerveau, faire déterminer/valider à la main la ou les fiches attendues pour chaque ligne, à partir d’une version Atlas identifiée. Une ligne peut avoir plusieurs IDs acceptables si plusieurs fiches couvrent réellement la phrase. Ne pas déduire les cibles après avoir vu le classement.
4. Conserver cette table de référence séparément et localement. Geler les phrases, les cibles, la version Atlas et l’empreinte avant l’inférence; ne pas corriger les cibles pour améliorer les scores observés.
5. Vérifier qu’aucune phrase ne contient de données personnelles. Garder les deux fichiers sous `tests/dev/` (ignoré par Git) ou sous `~/.local/share/cerveau/`; ne pas les commiter ni les joindre à un artefact public.

## Formats locaux

`phrases-dev-2.txt`: une phrase par ligne. Des lignes de groupe `# A - …` sont permises et sont ignorées comme requêtes; elles conservent le groupe associé. Les numéros de ligne utilisés dans le fichier de cibles sont les **numéros physiques** du fichier, en comptant les en-têtes et lignes vides.

`cibles-dev-2.json`: associer chaque ligne de phrase à une liste d’IDs Atlas exacts ou à leurs préfixes stables. Une liste vide `[]` désigne explicitement un cas sans fiche pertinente; les propositions top-3 seront comptées séparément et la décision reste « à vérifier ». Un cas indécidable est représenté par `{"status":"indeterminate"}` et exclu des métriques top-1/top-3, avec son compte rapporté à part. Exemple de structure (illustration de format seulement, pas des cibles réelles) :

```json
{
  "expected_by_line": {
    "2": ["cpu-024-cycle-instruction"],
    "3": ["info-084", "info-085"],
    "4": {"status": "indeterminate"},
    "5": []
  }
}
```

Chaque entrée cible doit correspondre à une ligne de phrase et à au moins une fiche de l’Atlas épinglé; une liste vide est réservée à un « aucune fiche pertinente » explicitement validé. Utiliser des listes même lorsqu’une seule fiche est attendue. Ne pas inclure les textes des phrases dans ce JSON.

## Exécution et rapport

Après validation de l’index v2 de production (représentation `titre_declencheurs_description`), lancer `cerveau benchmark-dev` avec les deux fichiers locaux. Passer `--cibles` pour calculer Top-1/Top-3 sur les cibles gelées. La sortie garde les groupes, rapporte séparément les cas positifs et « aucune fiche », et compare la concaténation aux variantes explicitement expérimentales. Ne pas passer `--experiment-centrage` sauf si l’on veut répéter cette expérience déjà signalée comme dégradante sur le premier jeu.

Consigner les empreintes Atlas, modèle, tokenizer et index, la commande, le nombre de phrases/cibles, les métriques Top-1/Top-3, et les rangs par phrase dans les sorties locales. Résultats à décrire comme exploratoires; aucun entraînement, réglage de seuil, changement de décision ou modification Atlas n’en découle automatiquement.
