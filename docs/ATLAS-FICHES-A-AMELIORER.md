# Pistes de revue Atlas — fiches à rapprocher du langage courant

**Statut : suggestions à examiner par les mainteneurs Atlas.** Aucun catalogue Atlas n’a été modifié. Les observations ci-dessous proviennent d’un jeu de développement généré pour vérifier un encodeur de recherche; elles ne prouvent pas une lacune de contenu et ne constituent pas une évaluation indépendante.

| Fiche | Phrase de test manquée | Piste de déclencheurs en langage courant à examiner |
|---|---|---|
| `PLT-009` | « Les racines absorbent l'eau et les sels minéraux du sol. » | `racine`, `racines`, `système racinaire`, `les racines boivent l’eau du sol`, `absorber l’eau et les minéraux`, `sels minéraux du sol`, `ancrer la plante dans la terre`. |
| `INFO-084` | « Le chiffrement protège les données contre la lecture par un tiers. » | `chiffrer un message`, `rendre un fichier illisible sans la clé`, `protéger des données avec une clé secrète`, `la même clé sert à chiffrer et déchiffrer`, `mot de passe ou clé partagée` (à distinguer soigneusement d’un simple mot de passe d’accès). |
| `INFO-085` | « Le chiffrement protège les données contre la lecture par un tiers. » | `paire de clés publique et privée`, `chiffrer avec la clé publique`, `seule la clé privée peut déchiffrer`, `signer avec la clé privée et vérifier avec la clé publique`, `clé publique publiée, clé privée gardée secrète`. Ces exemples devraient garder la distinction entre chiffrement asymétrique et signature. |

La phrase sur le chiffrement est commune aux deux fiches cryptographiques : la proposition de recherche devrait retrouver les deux notions candidates ou en distinguer la portée; elle ne doit pas décider automatiquement laquelle convient. Toute adoption des déclencheurs nécessite la revue Atlas des définitions, doublons, déclencheurs existants et cohérence du domaine.

Le résultat transmis par Rak indique 44–64 tokens pour les trois représentations de fiche examinées. Cela écarte la limite de troncature à 256 tokens comme explication pour ces fiches dans cette exécution; cela ne révèle pas à lui seul pourquoi le rang reste faible. Les formulations proposées ici ne sont pas des phrases d’évaluation à réutiliser dans le second jeu.
