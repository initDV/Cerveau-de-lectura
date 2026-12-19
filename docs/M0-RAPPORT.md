# M0 — rapport d’avancement (2026-12-17)

**Fait et vérifié :** fondation Python 3.11 ; contrat v1 préliminaire ; 30 vecteurs statiques ; CI GitHub Actions définie ; tests, lint, commande eval et contrôle data exécutés localement.

**Tests :** `make test` 4 réussis ; `make lint` réussi ; `make eval` vérifie le contrat seulement, ne mesure aucune qualité ; `make data` valide 0 exemple. Installation editable des outils de développement réussie dans `.venv` après échec d’installation globale imposé par PEP 668.

**À vérifier :** CI distante ; compatibilité exacte avec Lectura et parité plateforme ; licences de modèles/données ; taille d’application ; préflight complet des dépendances scientifiques. Les vecteurs vérifient la structure et ne prouvent pas les règles métier.

**État au rapport M0 initial :** les sources n’étaient pas présentes sur `main`. Le contrôle ultérieur demandé par Rak a trouvé les fichiers sur `arena/d2229c4f-lectura`; voir `docs/PREFLIGHT.md` et `docs/M3-M4-RAPPORT.md` pour le commit figé et le banc exécuté. Ce résultat de fixtures n’est pas un jeu d’or. Les candidats modèles et affirmations de licence restent à confirmer.

**À faire par Rak :** valider la proposition MIT code ; confirmer dans son navigateur les licences exactes des checkpoints envisagés et l’accès HF ; transmettre/indiquer les versions et chemins du planificateur si ces sources sont privées ou déplacées ; ne pas annoter le jeu d’or dans le pool d’entraînement.
