# Recherches — état au 2026-12-17 (mise à jour)

Les notes R1–R7 sont une **revue préliminaire**, pas une qualification indépendante des produits ni un audit juridique. Aucune métrique de modèle ou de dataset n’est déduite de ces notes.

## R1 — Modèles de base : NON TERMINÉ

Candidats nommés dans le cadrage : CamemBERT-base, DistilCamemBERT, FlauBERT-base, multilingual-e5-small, paraphrase-multilingual-MiniLM-L12-v2, distilbert-base-multilingual-cased. Le tableau détaillé des licences exactes, tailles de fichiers publiés, qualité de classification FR et ONNX n’est pas encore établi ; les tailles précédentes ne sont que des ordres de grandeur de paramètres. **Rak doit confirmer sur chaque model card officielle** le propriétaire/checkpoint exact, licence du tokenizer et poids, usages permis, SHA/version, langue, taille après téléchargement et éventuelles restrictions d’entraînement. Le réseau de l’agent vers Hugging Face n’a pas été testé avec une requête réelle (hôte inaccessible selon la politique réseau). Ne pas lancer le notebook avec le placeholder.

**Recommandation provisoire :** comparer 3 candidats seulement après autorisations, sur validation stratifiée/groupée, sans jeu d’or ; ne retenir aucun modèle actuellement.

## R2 — Réduction : PARTIEL

Les techniques et risques sont identifiés : vocabulaire (remappage tokenizer + embedding indispensable), distillation dépendante de données/enseignant, quantification int8 dépendante des ops. Aucun test qualité/taille n’a été réalisé. Le notebook mesure le taux de tokens retirés sur validation et expose un garde-fou ; il ne réalise pas encore le remappage final de vocabulaire/embeddings.

**Recommandation :** établir baseline FP32 puis int8 dynamique; seuil provisoire de non-régression ≤1 point F1 et réduction de taille ≥30 %, à valider expérimentalement.

## R3 — ONNX Runtime : PARTIEL

Audit Lectura : Linux CPU utilise la bibliothèque C ONNX Runtime 1.24.3 (configuration Siwis) ; Android embarque Sherpa-ONNX 2.0.1 sans version ORT/opset exact documenté ; runtime Web non confirmé. Opérateurs nécessaires à un futur juge pas établis. C/C++ Qt pour le cerveau, bundling web, mesures de latence/taille Android restent à prototyper.

**Recommandation :** choisir l’opset seulement après un graphe Lite réel, puis exécuter les 30 vecteurs sur 3 plateformes avec seuils ±0,01 et zone de seuil ±0,02.

## R4 — Petit jeu de données : PRÉLIMINAIRE

Stratégies proposées : split groupé, dédoublonnage, cross-validation seulement dans le développement, calibration par validation distincte, apprentissage actif revu par Rak. Aucun dataset utilisateur ni test de stabilité n’existe encore ; le générateur synthétique ne vaut pas preuve de généralisation.

**Recommandation :** créer le gold de 200 hors entraînement ; premier benchmark non-gold avec 5 folds groupés seulement si les classes disposent d’effectifs suffisants, sinon collecter d’abord.

## R5 — Annotation : PARTIEL

Un outil maison local existe, testé côté HTTP/JSONL ; Label Studio et doccano n’ont pas été audités pour installation locale, licence, mode hors ligne ou import Atlas. L’outil maison ne remplace pas le contrôle humain ni une revue UI de Rak.

**Recommandation :** pilote de 20 cas avec outil maison avant comparaison d’un outil tiers ; valider sauvegarde/restauration et export JSONL.

## R6 — Licences et conformité : NON TERMINÉ / DÉCISION HUMAINE REQUISE

Le code du dépôt propose MIT. Licence du modèle et des données pas arrêtée. Chaque annotation a provenance/licence, data card et séparation gold ; cette structure ne constitue pas une validation juridique. Rak doit confirmer textes vidéos (droits), textes importés/tiers, conditions des fiches Atlas pour les usages et les conditions Anthropic avant entraînement sur des étiquettes Claude.

**Recommandation :** interdire l’usage/entraînement de toute source sans licence écrite/provenance connue ; Rak approuve chaque source et modèle avant inclusion.

## R7 — Explications : PARTIEL

Neuf classes contrôlées, guide de raisons et rappels UI préparés. Occlusion n’est pas implémentée ; aucune validation par Rak n’existe. Le système d’abstention n’a pas encore de raison factuelle provenant du moteur complet, donc un gabarit arbitraire serait dangereux.

**Recommandation :** d’abord enregistrer la cause réelle de chaque filtre/règle et générer un gabarit associé ; tester 100 explications avec Rak, puis évaluer occlusion comme diagnostic séparé.

## Ce que Rak doit confirmer avant le notebook

1. Trois model cards officielles et licences exactes (poids **et** tokenizer), checkpoint+révision, taille et accès Kaggle.
2. Autorisations pour annotations proposées par Claude et textes réels/synthétiques tiers.
3. Source de vérité Atlas et release/versions permises pour entraîner/redistribuer un modèle dérivé.
4. Environnement Kaggle/Colab choisi, GPU/mémoire disponible, et export ONNX exigé par Lectura.
5. Interdiction de jamais intégrer le jeu d’or dans le notebook.

## R8 — Comparatif génération facultative (état au 2026-12-17)

**Aucun modèle génératif n’est validé.** Les éléments ci-dessous décrivent des candidats et leurs artefacts publiés, pas des mesures Lectura. Aucun run du jeu fixe de 30 phrases n’a été réalisé; il n’existe donc ni score de fidélité, ni conservation de mots, ni débit CPU mesuré. Les résultats antérieurs MiniLM/Atlas portent sur une autre tâche et ne sont pas comparables.

### Artefacts observés sur les pages officielles

| Candidat exact | Licence observée | Poids source BF16/F16 | GGUF Q4 observé | Remarques |
|---|---|---:|---:|---|
| Qwen3.5-0.8B | Apache-2.0 indiqué par le dépôt Qwen (révision à épingler avant exécution) | 1,75 GB safetensors / 1,56 GB GGUF BF16 | Q4_0 : 563 MB | GGUF `ggml-org/Qwen3.5-0.8B-GGUF`; révision observée `1c0b5292de5ccd62235595d1557c0d70d46c3d9d`. |
| Qwen3.5-2B | Apache-2.0 indiqué par le dépôt Qwen | 4,55 GB safetensors | non confirmé : dépôt GGUF exact non obtenu | Ne pas inventer taille Q4 ni supposer la compatibilité llama.cpp. |
| LFM2-700M | LFM Open License v1.0, conditions commerciales particulières (seuil de revenu de 10 M$ et clauses à examiner) | 1,48 GB safetensors / 1,49 GB GGUF F16 | Q4_K_M : 469 MB; Q4_0 : 446 MB | GGUF `LiquidAI/LFM2-700M-GGUF`; lire la licence intégrale avant distribution. |
| Gemma 4 E2B-it (référence) | Apache-2.0 selon fiche Google | 9,31 GB GGUF BF16 | Q4_0 : 2,84 GB | `ggml-org/gemma-4-E2B-it-GGUF`; 2,3B paramètres effectifs, 5,1B avec embeddings. Référence plus volumineuse. |

Tailles affichées par les pages de fichiers (unités GB/MB telles qu’affichées), pas des mesures de mémoire résidente. Le fichier MTP Gemma Q4 additionnel fait 59,2 MB s’il est utilisé; exclu du poids principal. Les révisions source de tous les artefacts ne sont pas encore épinglées (notamment Qwen source et LFM); noter révision et SHA-256 lors du run.

### Compatibilité cible

llama.cpp documente Android et GGUF, ce qui ne prouve pas le fonctionnement de chacun des checkpoints dans la version retenue. LFM2 a un GGUF fournisseur explicitement balisé llama.cpp; Qwen 0.8B a un GGUF ggml-org. Qwen 2B n’est pas confirmé ici. Gemma dispose d’un GGUF ggml-org, mais pèse 2,84 GB en Q4. PC CPU plausible si RAM suffisante, sans mesure; Android a une voie de build documentée, à éprouver par appareil. Web n’a pas été testé/porté par Lectura : ne pas annoncer cette cible comme prise en charge. Les annonces multilingues ne démontrent pas la fidélité des explications de refus ni le nettoyage français.

### Protocole avant tout choix

Exécuter le même jeu fixe non gold de 30 phrases françaises; enregistrer sa version/hash et exclure tout texte personnel. Séparer « Pourquoi pas ici ? » et « Reconstruire ». Pour chaque candidat, consigner modèle, révision source/GGUF, SHA-256, quantification, commande et version/commit llama.cpp, CPU/OS/threads, taille téléchargée, temps de chargement, durée et débit en mots/s. Mesurer sur le même CPU CI. La fidélité/correction doit être notée contre des références rédigées et relues par un humain; sans cela, pas de score qualité. En nettoyage, contrôler automatiquement les mots conservés, supprimés et introduits; préserver exactement les mots d’origine est un garde-fou bloquant. L’encodeur/règles conserve toute décision : le générateur ne peut jamais la modifier.

Le générateur reste facultatif, téléchargé à la demande et limité aux explications/nettoyage. Rejeter les reconstructions qui altèrent les mots protégés. Aucune estimation chiffrée téléphone n’est donnée sans base matérielle comparable; si ajoutée ultérieurement, elle devra être identifiée comme estimation et non résultat. Ne pas régler sur ces 30 phrases ni sur le gold.

### Sources primaires consultées

- Qwen: https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/main ; https://huggingface.co/Qwen/Qwen3.5-2B/tree/main ; GGUF: https://huggingface.co/ggml-org/Qwen3.5-0.8B-GGUF/tree/main
- LFM2: https://huggingface.co/LiquidAI/LFM2-700M/tree/main ; https://huggingface.co/LiquidAI/LFM2-700M-GGUF/tree/main
- Gemma 4 E2B: https://huggingface.co/google/gemma-4-E2B-it ; https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF/tree/main ; licence: https://ai.google.dev/gemma/docs/gemma_4_license
- Android llama.cpp: https://github.com/ggml-org/llama.cpp/blob/master/docs/android.md


## R9 — Proposition pour Lectura v1 (2026-12-18)

### Choix conseillé pour le prochain essai : rester sur un encodeur, pas un mini-LLM génératif

Le besoin v1 n’est pas de rédiger librement : Lectura doit analyser les phrases pendant le chargement, proposer les fiches Atlas, s’abstenir si nécessaire, expliquer une décision par des signaux et reconstruire **exactement** les mots et leur ordre. Pour ce parcours, un générateur de 700M–2B ajoute chargement, mémoire et latence sans être l’autorité de décision; la feuille de route réserve d’ailleurs la réécriture assistée à Plus. Je déconseille donc d’embarquer Qwen/LFM/Gemma comme modèle principal de Lectura v1.

**Proposition d’essai concret :** garder le MiniLM TFLite déjà intégré comme référence reproductible et tester en challenger `intfloat/multilingual-e5-small` dans sa variante ONNX int8 `model_qint8_avx512_vnni.onnx` (118 MB affichés) avec tokenizer associé. La fiche annonce 12 couches, 384 dimensions, 100 langues et licence MIT; l’export ONNX quantifié observé fait 118 MB (poids seuls, hors tokenizer/runtime). E5 demande les préfixes `query: ` et `passage: `; leur oubli dégrade ses résultats. Ses scores publiés portent sur Mr. TyDi (récupération multilingue, pas le français Lectura), donc ils ne prouvent pas qu’il choisira mieux les fiches de l’Atlas. L’exécution de cet export via ORT/Android/Web dans Lectura reste à vérifier.

Pourquoi pas en faire déjà le gagnant ? Le seul repère local distant disponible est le MiniLM existant : 91 phrases synthétiques en 18,06 s après chargement sur le runner Linux GitHub; classement réel de 50 phrases contre 500 fiches Atlas en 124,45 s bout-en-bout. Ce classement n’est pas une mesure de qualité. Le script actuel appelle le modèle une fois par fiche puis une fois par phrase et reconstruit tous les vecteurs Atlas à chaque exécution; les 550 inférences sérialisées rendent le coût visible. En production, les fiches Atlas sont statiques : calculer leurs embeddings une fois par version du pack, les mettre en cache (cache invalidé par SHA Atlas/modèle/tokenizer), puis classer à l’arrivée de chaque phrase; paralléliser/batcher les phrases si le runtime le permet. Cela évite de refaire le travail Atlas au chargement sans conserver les textes des phrases au-delà des besoins applicatifs. Mesurer le cache froid et chaud séparément.

### Recommandation d’architecture et entraînement

1. Chargement/segmentation et extraction lexicale démarrent immédiatement; le chargement du modèle ne doit pas bloquer l’interface. Faire le classement Atlas en tâche de fond et publier des candidats provisoires, jamais une décision automatique.
2. Un petit encodeur sert à récupérer un petit nombre de fiches Atlas candidates; règles/signaux explicables et modèle de décision Éclair gardent le contrôle de placer/s’abstenir. Contrôler tous les IDs contre le catalogue Atlas et permettre « à vérifier ».
3. Reconstruction v1 = copier les spans originaux et leurs offsets, pas générer du texte. Un LLM facultatif n’est justifié que pour un prototype séparé d’explication en langage naturel; sortie non autorisée à changer décision, IDs ou mots reconstruits.
4. N’entraîner/adapter E5 qu’après une comparaison non gold, un corpus d’entraînement dont licences/provenance sont admises, et un split groupé. Aucun entraînement sur gold. Les corrections utilisateur validées peuvent constituer des données seulement si la licence/provenance est renseignée; seuil projet de 150 textes distincts avant toute affirmation de qualité. « Entraîner un peu » n’est pas présumé améliorer un modèle et l’adaptation devra être mesurée face au checkpoint d’origine.

### Décision proposée (non validée automatiquement)

**À tester en priorité :** E5-small ONNX int8 comme challenger du MiniLM déjà mesuré; **à conserver pour l’instant :** MiniLM comme baseline intégrée. Aucun gagnant avant mêmes 30 phrases et mêmes fiches, mesures froid/chaud, latence de chargement phrase + cache Atlas, RSS/taille, et examen humain des candidats. Pour parler de « bon travail », les propositions doivent être relues contre des annotations autorisées; vitesse seule ne départage pas la qualité.

Sources consultées : https://huggingface.co/intfloat/multilingual-e5-small (fiche, usage et langues); https://huggingface.co/intfloat/multilingual-e5-small/tree/main/onnx (taille affichée des exports); documentation projet dans `docs/FEUILLE-DE-ROUTE.md`, `docs/INTEGRATION.md`, `tools/model_atlas_proposals.py`.

## R10 — Mesure CPU E5-small exécutée (2026-12-18)

Le benchmark distant a téléchargé les deux artefacts épinglés, vérifié leurs SHA-256 puis chargé le modèle ONNX avec ONNX Runtime CPU. Run GitHub Actions réussi : [50388508362](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50388508362), commit `8214b1d84d5fc2885e3049bc719089abdc116b9b`; artefact `e5-encoder-benchmark` joint au run. Le contrôle CI du dépôt a également réussi (26 tests passés, 2 ignorés).

| Mesure, runner GitHub `ubuntu-latest`, 2 threads | Résultat |
|---|---:|
| Chargement froid index Atlas | 6 720,1 ms |
| 30 requêtes, index en mémoire | 145,7 ms (4,86 ms/phrase) |
| Bout-en-bout froid | 7 708,1 ms |
| RSS maximale du processus | 571,6 MiB |

Configuration artefacts : E5-small `model_qint8_avx512_vnni.onnx` (118 MB annoncé), révision `6a0d452a575215f80b8f66276dd4ee5d504942c6`, SHA-256 `dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88`; tokenizer à la révision `ffdcc22a9a5c973ef0470385cef91e1ecb461d9f`, SHA-256 `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39`. Le script indexe les fiches et garde les vecteurs Atlas en mémoire pendant le lot. Ce test technique ne démontre ni qualité de classement, ni mesure téléphone, ni comparaison directe MiniLM (même corpus/protocole). Les phrases test sont fixes et synthétiques; les similarités/Top-3 ne sont pas des annotations validées. RSS élevé par rapport aux 118 MB de poids : runtime, buffers et index compris, à vérifier sur appareil cible.

**Conclusion à ce jalon :** E5 répond fonctionnellement à l’inférence CPU du prototype et indexe ce catalogue en environ 6,7 s sur ce runner; ses 30 requêtes sont rapides une fois l’index construit. Cela ne suffit pas à le déclarer plus rapide ou meilleur que MiniLM, ni prêt pour Android/Web. Prochaine comparaison utile : exécuter MiniLM avec les mêmes 30 requêtes, même pack Atlas, même runner et mêmes phases froid/chaud; puis vérifier qualité humaine des propositions sur un jeu séparé autorisé.

## R11 — Comparatif MiniLM / E5 sur le même runner (2026-12-18)

À la demande de Rak, les deux encodeurs ont été exécutés dans **un seul job et sur le même runner physique** l’un après l’autre, avec les mêmes 30 phrases synthétiques, le même index Atlas épinglé (500 fiches), 2 threads et des processus distincts pour mesurer le pic RSS de chacun. Run réussi : [50389881493](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50389881493), commit benchmark `03005b44fa09b9d7ef03fabcc5b6ac3a12fed777`; artefact `encoder-comparison`. CPU indiqué par le runner : Intel Xeon 6975P-C.

| Mesure identique | E5-small ONNX int8 | MiniLM TFLite int8 |
|---|---:|---:|
| Index Atlas froid (500 fiches) | 3 034,6 ms | 88 375,3 ms |
| 30 requêtes après index | 170,5 ms (5,68 ms/phrase) | 5 172,0 ms (172,4 ms/phrase) |
| Bout-en-bout froid | 3 815,2 ms | 93 950,0 ms |
| RSS maximale du processus | 568,9 MiB | 498,7 MiB |

Sur ce runner, E5 est environ **29,1× plus rapide à indexer**, **30,3× sur les 30 requêtes** et **24,6× en bout-en-bout**, au prix d’environ **70,2 MiB (14,1 %) de RSS supplémentaire**. Ce constat est strictement technique, sur le modèle CPU/runner indiqué; ne pas extrapoler ces facteurs à Android ou au Web. Les variantes et séquences maximales diffèrent conformément aux modèles (E5 préfixes query/passage et limite benchmark 256; MiniLM tokenizer fixe 128), mais phrases, fiches, threads et machine sont identiques. Les suggestions ne sont pas évaluées comme justes; les phrases sont synthétiques et ne forment pas un gold. Ce test ne couvre ni l’explication générative ni la reconstruction du texte.

**Décision à ce jalon :** ne pas intégrer dans Lectura, comme demandé. Pour la tâche de recherche d’Atlas, E5 devient le meilleur candidat technique de prototypage au vu de ce comparatif; MiniLM a un pic mémoire plus bas. La qualité réelle de classement et surtout l’empreinte/mémoire/latence sur un téléphone moyen restent non établies. Conserver la décision finale en suspens jusqu’à un test de qualité contrôlé et un appareil cible.

## R12 — Évaluation exploratoire sur le lot utilisateur validé (2026-12-18)

Run réussi : [50391976827](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50391976827), commit `e288f11ba619d7ba95de7e458a989e2e01b237f2`, artefact agrégé `e5-quality-aggregate`. Le lot utilisé est exactement le sous-ensemble déjà validé par Rak : 9 OUI avec carte cible, 50 NON, 41 BACKLOG_CATALOGUE (`source=lot_100_utilisateur`). Les 50 propositions MiniLM encore en brouillon du lot 91, les 19 `all_good`, la démo et le gold ont été exclus. Aucune optimisation, adaptation ou sélection de seuil n’a été faite.

- **OUI — récupération de la carte Atlas cible (n=9)** : Hit@1 **5/9**, Hit@3 **7/9**, Hit@5 **7/9**, MRR **0,6614**.
- Meilleur score de similarité E5 par catégorie (médiane / P90) : OUI **0,846 / 0,8742**; NON **0,8226 / 0,8340**; BACKLOG_CATALOGUE **0,8224 / 0,8346**.
- Ce run CI a tourné sur **AMD EPYC 7763**, CPU, 2 threads. Le texte du lot n’est pas dans les logs ni dans l’artefact; seul le rapport agrégé est conservé 7 jours.

**Interprétation :** la récupération du bon OLO sur les positifs est incomplète (4 des 9 cartes cibles ne sont pas en première position). Les similarités NON et BACKLOG sont proches et se recouvrent avec OUI; E5 ne constitue donc ni un classifieur OUI/NON/BACKLOG, ni un mécanisme d’abstention. Les seules métriques publiables ici sont le rappel de récupération sur les 9 OUI et des distributions descriptives. Il serait incorrect d’en déduire une précision tri-classe.

Un autre run exploratoire avec le même code de calcul et le même lot a donné Hit@1 **4/9**, Hit@3 **6/9**, MRR **0,5868** (run [50391680148](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50391680148)); le run suivant sur EPYC a retrouvé 5/9. Le premier run n’enregistrait pas le nom du CPU; les variations entre runs CI empêchent d’interpréter ces petits écarts comme une tendance. N=9 positif est trop petit pour conclure à une qualité stable ou générale.

**Jalon :** garder E5 comme candidat principal de vitesse, mais ne pas l’intégrer. La qualité de récupération sur ce lot reste insuffisante pour une validation produit; il faut examiner les 9 cas OUI avec Rak, recueillir davantage d’annotations admissibles et faire un test téléphone. NON/BACKLOG demandent un juge explicable séparé et une calibration sur un split développement, jamais sur le gold.

## R13 — OUI manqués et gate d’abstention (2026-12-18)

Run exploratoire de diagnostic : [50392834110](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50392834110). Les OUI manqués sont référencés par rang dans le sous-lot OUI (OUI#1–9, pas les numéros source). Aucun texte source n’est reproduit; analyse fondée sur la cible humaine, le rang et les cartes Atlas récupérées.

| Cas OUI | Carte attendue | Rang E5 | Top-1 / voisinage observé | Lecture du défaut |
|---:|---|---:|---|---|
| 3 | `san-037-prevention-niveaux` | 2 | `san-034-vaccination-memoire-immunitaire`, puis `san-020-immunite-innee-adaptative` | Famille prévention/immunité très proche; la carte attendue est bien en top-2, mais la formulation Atlas plus saillante gagne le top-1. |
| 4 | `cyb-046-hameconnage-et-ingenierie-sociale` | 21 | `info-083-hachage-mot-de-passe`, `info-058-systeme-fichiers`, `info-090-chaine-mise-a-jour` | Voisinage sécurité/informatique trop large; l’indice de manipulation sociale n’amène pas la carte d’hameçonnage assez haut. Cas de récupération réellement manqué, pas seulement un échange top-1/top-2. |
| 5 | `san-023-metabolisme-energetique` | 2 | `san-028-activite-physique-systemes`, puis `san-029-stress-reponse-physiologique` | Concepts physiologiques liés à l’énergie; top-2 utile, mais confusion énergie métabolique / activité physique. |
| 7 | `cyb-012-authentification-multifacteur` | 5 | `cyb-019-gestion-centralisee-des-secrets`, puis fiches d’automate et d’authentification | Famille identité/secrets voisine mais trop générale; l’encodeur n’isole pas le mécanisme multifacteur. |
| 9 | `net-021-table-de-routage` | 30 | `net-018-passerelle-par-defaut`, `net-002-suite-tcp-ip`, `net-032-resolveur-recursif-et-serveur-faisant-autorite` | Voisinage réseau général; les termes d’infrastructure dominent et masquent l’objet précis « table de routage ». |

Les cas 3 et 5 sont des erreurs de premier rang mais leur cible est récupérée au rang 2; le cas 7 au rang 5. Les cas 4 et 9 sont surtout des défauts de génération/rappel de candidats dans le top utile. Pistes sans régler le modèle : enrichir les fiches Atlas avec synonymes contrastifs et descriptions plus discriminantes (prévention vs vaccination; métabolisme vs exercice; MFA vs gestion des secrets; routage vs DNS/passerelle); ajouter un lexique de déclencheurs précis; garder l’abstention si l’écart entre les candidats est faible. Ne pas transformer ces explications a posteriori en vérité terrain.

### Gate score + marge : test exploratoire non calibré

Le test appelle « OUI prédit » le passage de la gate; toute autre sortie est « à vérifier ». Les règles sont testées sur le même lot uniquement pour vérifier le comportement, **sans choisir de seuil produit**. Un faux OUI sur NON/BACKLOG est compté séparément.

| Gate | OUI acceptés | Faux OUI sur NON | Faux OUI sur BACKLOG | Rappel des OUI |
|---|---:|---:|---:|---:|
| score ≥ 0,80 | 9/9 | 49/50 | 40/41 | 100 % |
| score ≥ 0,84 | 5/9 | 1/50 | 2/41 | 55,6 % |
| score ≥ 0,88 | 1/9 | 0/50 | 0/41 | 11,1 % |
| score ≥ 0,84 et marge top1–top2 ≥ 0,02 | 3/9 | 0/50 | 0/41 | 33,3 % |

Le résultat bascule fortement avec le seuil : à 0,80 presque tout passe; à 0,88 le gate s’abstient sur 99 % du lot; la marge réduit les faux OUI observés mais rejette 6/9 vrais OUI. « Zéro faux OUI observé » sur 91 négatifs ne garantit pas zéro faux positif futur; les seuils ont été vus sur ces mêmes exemples, aucun lot indépendant de développement n’existe. La règle ne distingue **pas** NON de BACKLOG_CATALOGUE : elle ne produit qu’un signal OUI à confirmer ou abstention.

### Mécanisme proposé à tester ensuite, pas intégré

1. E5 fournit les 3 fiches candidates et leurs scores; la gate score+marge ne peut qu’autoriser une proposition provisoire à forte confiance, sinon abstention « à vérifier ».
2. `NON` exige une raison négative factuelle produite par le moteur explicable (p. ex. mention sans déclencheur pertinent), jamais une faible similarité seule.
3. `BACKLOG_CATALOGUE` exige un signal de domaine pertinent **et** une vérification de couverture Atlas montrant l’absence de fiche appropriée; si l’absence n’est pas démontrée, rester « à vérifier ».

Les cas OUI manqués montrent qu’un bon top-3 ne garantit pas le top-1; les distributions NON/BACKLOG restent confondues. Un classifieur à trois classes entraîné sur ces 100 exemples, avec seulement 9 OUI, serait surajusté et n’est pas entraîné. Avant toute automatisation, il faut des exemples validés supplémentaires, une partition indépendante par source, des raisons moteur fiables et une évaluation distincte; le gold reste intouché.

## R14 — Prototype de distinction NON / BACKLOG_CATALOGUE (2026-12-18)

Un contrat de triage explicable est prototypé dans `src/cerveau/catalogue_triage.py`. Il ne dépend pas des scores ou du rang E5 et ne fait aucune décision OUI : E5 reste un fournisseur de propositions top-3, non intégré.

- **NON** : requiert un motif négatif explicite provenant d'un signal vérifiable du moteur (par exemple simple mention, citation seule, narration ou blocage utilisateur). Une similarité faible ou l'absence de candidat ne suffit pas.
- **BACKLOG_CATALOGUE** : requiert simultanément un code de signal thématique pertinent et une preuve indépendante, déterministe et traçable que la couverture Atlas est absente. L'encodeur E5 ne peut pas fournir cette preuve.
- **À vérifier** : sortie par défaut lorsque les preuves manquent, sont inconnues ou se contredisent. Une fiche Atlas présente ne devient pas automatiquement OUI : sa pertinence de placement reste une décision distincte.

Les tests unitaires couvrent ces conditions, y compris le refus de conclure BACKLOG sans signal thématique, les contradictions de couverture et l'abstention sur couverture inconnue. C'est uniquement une validation logicielle du contrat, pas une validation de la fiabilité des signaux amont, de la qualité des décisions, ni une intégration à Lectura. Les codes et règles négatives sont des candidats à confronter aux vrais motifs du moteur épinglé; certains sont des exclusions de placement pouvant dépendre du contexte et ne doivent pas devenir vérité terrain sans revue. Aucun texte utilisateur, poids de modèle, gold ou donnée source n'est modifié.

## R15 — Contrat d'annotation des preuves de triage (2026-12-17)

Pour préparer un test réel sur petit échantillon, le schéma optionnel `triage_evidence` est décrit dans `data/schemas/triage-evidence-v1.schema.json` et référencé depuis `annotation-v1.schema.json`. Il collecte des preuves séparées des décisions humaines existantes; il ne réétiquette aucun exemple.

**Motifs candidats justifiant NON (contenu)** : `simple_mention` (terme mentionné sans explication), `out_of_context` (hors contexte de placement), `weak_trigger` (déclencheur insuffisant observé), `quoted_only` (présent seulement dans une citation), `negated_trigger` (déclencheur explicitement nié), `narrative_exclusion` (passage narratif sans contenu de placement), `emotion_gate` (exclusion par la règle contextuelle définie). L'annotateur doit sélectionner un motif seulement si l'indice correspondant est identifiable; sinon `reason_code=unspecified` et le tri reste « à vérifier ». `recently_shown`, `too_close`, `ambiguity`, `user_blocked`, `force_conflict` et `quota_reached` sont des états temporaires, relationnels ou de contrôle, pas des preuves du label sémantique NON.

**Preuve de catalogue** : `atlas_coverage.status` vaut `confirmed_present`, `confirmed_absent` ou `unknown`. Les statuts confirmés exigent le SHA complet de l'Atlas, un `scope_code`, une méthode d'examen et les IDs existants trouvés. Pour `confirmed_absent`, la liste d'IDs correspondants est vide et la vérification couvre le périmètre déclaré; pour `confirmed_present`, elle contient au moins un ID à examiner. `unknown` utilise `not_checked`. `topic_evidence_code` est un code contrôlé (aucune prose ou génération), et l'absence d'un signal donne `none`/null. Ces champs ne permettent BACKLOG que si le signal thématique est présent et l'absence Atlas confirmée; toute contradiction ou preuve manquante implique abstention.

Pour le premier échantillon, ajouter les champs comme métadonnées d'audit, sans écraser les annotations ni convertir les brouillons en vérité terrain. E5 reste strictement un récupérateur de propositions top-3, sans intégration ni pouvoir de décision. L'extension du schéma ne signifie pas que l'interface d'annotation ou les signaux amont sont déjà adaptés; les codes devront être confrontés à des cas réels avant toute automatisation.

## R16 — Audit exploratoire du catalogue Atlas complet pour les candidats BACKLOG (2026-12-17)

Récupération temporaire, hors dépôt, du commit Atlas épinglé `f7a15fcd74fb4f472ed63bc72be768d9d086791c` depuis `initDV/atlas` (archive sous `/tmp`, aucun pack ajouté à Git). Le scan local compte **500 fiches avec hologrammes JSON** dans les dossiers du commit. L’index a été parcouru sur IDs, titres, descriptions, animations et déclencheurs; aucun texte source utilisateur n’a été ajouté au rapport.

Les recherches lexicales complètes n’ont trouvé aucun terme explicite de sociologie/socialisation, stratification, décentralisation/administration publique, opinion publique ou éducation générale. Le catalogue contient cependant des voisins historiques qui interdisent de conclure à l’absence par simple mot-clé : `HIS-033` sur les manuscrits et l’enseignement à Tombouctou, `HIS-037` sur la mobilité et les conséquences sociales de la peste noire, `HIS-017` sur l’administration Han et `HIS-019` sur les espaces civiques de la République romaine. Ces fiches semblent de portée historique/spécifique, mais leur inadéquation doit être justifiée au niveau du cas; le scan lexical n’est pas une preuve sémantique suffisante.

**Résultat opérationnel initial :** le manque de checkout Atlas n’est plus un blocage; le SHA complet et le catalogue épinglé sont disponibles pour revue. À ce stade, aucun brouillon source n’avait été modifié et les cas n’étaient pas encore ajoutés à l’échantillon. La suite de l’audit et les quatre copies locales figurent en R17; le fichier des 41 sources demeure intact.

## R17 — Quatre preuves de couverture Atlas jointes à l'échantillon local (2026-12-17)

Après examen des formulations de quatre lignes du lot 100 et du catalogue complet épinglé, quatre copies ont été ajoutées uniquement dans le JSONL privé/ignoré `data/triage-sample-local.jsonl`. Après confirmation explicite de Rak, le champ `marquage` des phrases 1, 13, 19 et 47 dans le fichier source `data/backlog/manque_catalogue.jsonl` a été mis localement à `validation_humaine_confirmee`; seuls ces quatre champs ont changé. Le fichier source reste ignoré par Git et n'est pas commité. Les labels BACKLOG sont donc résolus localement, sans modification des autres lignes ou champs.

| ID échantillon | Source lot | Code thématique | Fiches proches revues mais non équivalentes |
|---|---:|---|---|
| `lot100-phrase-001` | 1 | `named_concept_explained` | `HIS-033` (périmètre historique d'enseignement); `HIS-037` (conséquences sociales historiques, autre concept) |
| `lot100-phrase-013` | 13 | `named_concept_explained` | `HIS-033` (enseignement spécifique à Tombouctou); `HIS-037` (mobilité après la peste, pas accès général à l'éducation/emploi) |
| `lot100-phrase-019` | 19 | `named_concept_explained` | `HIS-017` (administration Han), `HIS-019` (institutions romaines) et `HIS-015` (provinces achéménides), tous d'un périmètre historique distinct |
| `lot100-phrase-047` | 47 | `named_concept_explained` | `HIS-037` (mobilité/conséquences, pas stratification) et `HIS-019` (institutions/droits politiques, pas stratification socio-économique) |

Chaque cas porte `atlas_coverage.status=confirmed_absent`, le SHA complet `f7a15fcd74fb4f472ed63bc72be768d9d086791c`, le périmètre `all_atlas_holograms_json_at_pinned_revision`, `check_method=deterministic_scope_scan`, un `query_code`, zéro ID de fiche appropriée et les voisins non équivalents avec leur motif. Le scan lexical des métadonnées de toutes les 500 fiches confirme l'absence des concepts explicites; les voisins ont ensuite été vérifiés dans leurs descriptions/déclencheurs pour écarter l'équivalence. Cela documente une preuve de couverture reproductible pour ces quatre cas, sans créer d'ID Atlas ni toucher au pack.

L'échantillon local contient maintenant 16 cas (6 NON, 6 OUI, 4 BACKLOG). Les six NON ont reçu dans ce fichier d'essai seulement une proposition `out_of_context`, car les six passages consultés décrivent des états de document/interface sans contenu thématique explicatif. Chaque proposition est marquée `assistant_proposal_unconfirmed`; les annotations source restent `unspecified` et inchangées. L'évaluateur distingue maintenant son périmètre : matrice NON/BACKLOG sur 10 cas, OUI explicitement hors scope (6). L'exécution prédit 6 NON et 4 BACKLOG dans ce lot construit avec la règle, et 6 OUI hors scope reçoivent toujours « à vérifier ». C'est un contrôle de cohérence de règles sur preuves ajoutées, pas une évaluation indépendante de qualité ni une validation produit. E5 reste proposition top-3 non intégrée.

## R18 — Propositions NON et périmètre correct de la matrice (2026-12-17)

Les six IDs NON de l'échantillon ont été rapprochés des annotations locales, sans modifier `data/annotations/annotations.jsonl`. Les textes vérifiés sont des observations de forme/état du document ou de l'interface, sans explication d'un sujet de connaissance; une proposition `out_of_context` a donc été inscrite uniquement dans `data/triage-sample-local.jsonl`, marquée `reason_code_status=assistant_proposal_unconfirmed`. À défaut de confirmation finale Rak, ces codes restent des propositions et ne sont pas convertis en données d'entraînement.

Le point 3 est maintenant traité pour éviter une matrice trompeuse : `tools/triage_sample.py evaluate` annonce les labels de référence dans le périmètre (NON/BACKLOG), exclut explicitement OUI de la matrice et avertit qu'il s'agit d'un contrôle de cohérence sur cas construits avec les preuves de la règle, pas d'un score indépendant. Sur les 16 lignes actuelles : 10 dans le périmètre; NON 6/6 → NON, BACKLOG 4/4 → BACKLOG; 6 OUI hors périmètre → « à vérifier ».

Ce résultat vérifie le câblage des preuves et l'abstention hors périmètre; il ne prouve pas la généralisation. Les six codes NON restent à confirmer par Rak, les labels BACKLOG s'appuient sur sa confirmation antérieure du lot 100 malgré le marquage local en attente conservé dans le fichier source. Le gold n'a pas été utilisé, aucun texte n'a été ajouté aux rapports, et aucun entraînement n'a été lancé.

## R19 — Jeux exploratoires de récupération Atlas et règle de second avis (2026-12-19)

### Résultats transmis, sans nouvel examen du benchmark

Jeu 1 (résultat antérieur communiqué) : concaténation, 8/12 Top-1, 10/12 Top-3 et 11/12 Top-10 sur les 12 phrases ciblables. Jeu 2 : concaténation, 14/21 Top-1 et 19/21 Top-3; erreurs Top-3 rapportées : ligne physique 15, PLT-009 absente (PLT-011 Top-1), et ligne 23, INFO-071 absente (CYB-011 Top-1). Les deux cas « indécidable » sont exclus, les treize cas « aucune fiche » n’entrent pas dans les métriques de rappel positif. Le hash de cibles déclaré utilisé par Rak est `305d96be…`; le fichier local disponible ici a le hash `bb1bbcfcd40fc27f929ead1ae5cdc230a6c9f222271d5471ee502d3b825f15fe`. Le fichier de Rak n’étant pas présent dans l’espace de travail, l’égalité de leurs JSON parsés n’a pas pu être vérifiée; le hash déclaré est consigné, pas authentifié.

Rak rapporte pour les phrases de récit des Top-1 de 0,796 à 0,812, tandis que les hits corrects rapportés sont à 0,8285 ou plus. Rust (0,834) et Kubernetes (0,832), qui n’ont pas de fiche attendue, chevauchent cette plage. Cet écart observé sur ce jeu construit n’est ni un seuil de confiance ni une règle de décision. Les phrases des deux jeux sont générées par IA; plusieurs ont été partiellement rédigées à partir de titres de fiches. Ce biais de proximité lexicale rend les jeux optimistes et non représentatifs; aucun réglage ou généralisation n’en découle.

### Règle proposée : second avis, jamais décision automatique

Entrées : phrase, candidats Atlas et leur rang/similarité, texte exact des fiches (titre, déclencheurs, description), et statut de couverture Atlas validé indépendamment. Sortie **confirmé** seulement si un humain confirme que la fiche répond au sens de la phrase; sortie **à vérifier** dans tous les autres cas, notamment scores proches, candidats contradictoires, faible couverture, absence de fiche, négation ou contexte insuffisant. Le Cerveau peut signaler des candidats et leurs éléments textuels, mais ne propose jamais seul une étiquette, un rejet, une abstention finale ou une modification de catalogue. L’utilisateur/annotateur garde la décision; incertitude ou désaccord => « à vérifier ».

| Erreur possible dans les 66 phrases des deux jeux | Indice / constat disponible | Garde-fou du second avis |
|---|---|---|
| Bonne fiche classée sous le Top-3 (faux négatif de récupération) | Jeu 1 : 2/12 cibles hors Top-3; jeu 2 : 2/21, lignes 15 et 23. | Montrer la couverture/rang et permettre recherche manuelle; aucun « absent » automatique. |
| Fiche voisine choisie à la place de la cible (faux positif sémantique) | Ligne 15 : PLT-011 devant PLT-009; ligne 23 : CYB-011 devant INFO-071. | Comparer phrase et description/déclencheurs des deux fiches; sortie « à vérifier » si portée différente. |
| Score élevé pour une phrase sans fiche | Rust 0,834 et Kubernetes 0,832 chevauchent les scores des hits rapportés. | Similarité seule ne confirme jamais une fiche ni ne crée un seuil. |
| Ambiguïté/cible multiple ou indécidable | Jeu 2 comprend alternatives conservées et 2 cas explicitement indécidables, exclus des métriques. | Préserver alternatives; indécidable reste à part et demande revue humaine. |
| Biais de formulation et de sélection des exemples | Phrases IA, certaines partiellement dérivées des titres Atlas; récit construit. | Résultats exploratoires, compléter ultérieurement par un échantillon indépendant et humain. |

Ce tableau décrit les modes d’erreur observables/possibles et les cas explicitement rapportés, pas une matrice exhaustive par ligne : les sorties concaténées complètes des 66 phrases ne sont pas disponibles dans le dépôt. Ne pas inventer les comptes manquants. Aucun nouveau benchmark n’a été lancé, aucun seuil déduit et aucun fichier Atlas modifié. PR #1 demeure ouverte, non fusionnée.

## Protocole indépendant — évolution, domaines et hors-périmètre

Ce protocole est à exécuter seulement après choix et validation d’une source de phrases candidates indépendante des listes déjà classées, du lot 100 et des 16 cas. Les phrases du projet sont générées par IA et majoritairement techniques; les résultats ne doivent pas être interprétés comme représentatifs de la langue générale. Aucun tirage ni aucune évaluation n’est autorisé par cette note seule.

- **(a) Évolution Atlas :** sur un Atlas de référence, retirer environ 50 fiches, évaluer sans régler modèle ou seuils, puis remettre ces fiches et recharger la version sans réglage manuel ni réentraînement. Vérifier la mise à jour d’empreinte/index et la péremption des preuves BACKLOG; rapporter qualité, latence et mémoire aux deux étapes.
- **(b) Résultats par domaine :** publier effectifs, métriques, abstentions et erreurs par domaine Atlas, ainsi que les résultats agrégés. Le protocole ne doit pas coder en dur la liste des domaines et doit accepter leur croissance.
- **(c) Hors domaines Atlas :** inclure des cas « story time » et non techniques. Étiqueter NON uniquement lorsqu’une preuve explicite le justifie; sinon l’attendu est « à vérifier ». Ne jamais classer BACKLOG par défaut au seul motif que le sujet est hors catalogue.
