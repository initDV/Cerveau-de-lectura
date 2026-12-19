# Interface Cerveau ↔ Lectura (proposition d’intégration)

Cette interface est une proposition destinée à l’agent Lectura. Aucun changement du dépôt Lectura n’est inclus ici. L’intégration doit être derrière un interrupteur désactivé par défaut; tant qu’il est éteint, Lectura conserve strictement son parcours et ses sorties actuels.

## Activation et compatibilité

- Clé de configuration suggérée : `LECTURA_CERVEAU_ENABLED`, valeur par défaut `false`.
- L’absence de configuration, une valeur inconnue, ou une initialisation échouée maintient le comportement Lectura actuel.
- Le Cerveau ne reçoit aucun texte si la fonctionnalité est désactivée. Il ne remplace pas le planificateur Lectura et ne modifie ni les phrases ni leur placement.
- Les poids E5 ne sont pas embarqués ni stockés dans Git. Le chemin local est configurable via `CERVEAU_E5_MODEL_PATH`; le SHA-256 des poids et la version du tokenizer doivent être fournis à l’indexeur.

## Appel proposé par Lectura

À l’ouverture d’un texte ou lors d’une demande explicite de propositions, si l’interrupteur est actif, Lectura appelle l’adaptateur Cerveau avec :

- le texte courant et un identifiant de requête non sensible;
- le chemin/URI local du pack Atlas installé ou son accès au fournisseur de métadonnées;
- l’empreinte Atlas annoncée, si Lectura la connaît;
- les métadonnées modèle/tokenizer attendues et le chemin de poids configuré.

L’adaptateur vérifie l’empreinte de contenu, charge l’index correspondant ou déclenche sa reconstruction si le modèle est disponible. Si l’Atlas a changé mais que les poids/indexeur sont absents, si l’index est absent/périmé/invalide ou si la vérification échoue, il répond en abstention. Aucun top-3 périmé ne doit être utilisé.

## Réponse proposée

Réponse JSON versionnée, sans modifier le texte source :

- `contract_version` : version du contrat;
- `status` : `ready`, `rebuilt` ou `à vérifier`;
- `atlas_sha256`, `model_sha256`, `tokenizer_sha256`, `tokenizer_version` : versions réellement utilisées;
- `proposals` : zéro à trois identifiants/titres Atlas et scores de similarité, seulement si l’index est valide;
- `triage` : `NON`, `BACKLOG_CATALOGUE` ou `à vérifier`, avec code de règle et références de preuve;
- `reason_code` : motif stable d’abstention ou d’échec, sans prose générée présentée comme preuve.

E5 fournit des propositions de récupération seulement; il ne décide pas de NON ou de BACKLOG. BACKLOG exige une preuve d’absence liée à l’empreinte Atlas courante. Une preuve ancienne devient invalide et retourne `à vérifier`. NON exige un signal explicite; l’absence de proposition E5 ne constitue pas une preuve.

## Responsabilités Lectura

Lectura décide si/quand appeler l’adaptateur, conserve le parcours existant lorsque le drapeau est éteint et choisit les actions utilisateur à partir d’une réponse valide. Une réponse inconnue, une erreur, une version de contrat non supportée ou `à vérifier` ne doit jamais modifier le placement courant. L’intégration réelle devra ajouter des tests de non-régression avec le drapeau éteint et des tests de contrat avec le drapeau activé.
