# Moteur Android Cerveau — module et paquet d’intégration

Le module réutilisable `:core` contient le moteur de propositions/apprentissage, le stockage SQLite local, le téléchargement vérifié à la demande, l’encodeur MiniLM ONNX ARM64 et le loader d’index Atlas Processeur. Voir [`../docs/ANDROID-PHONE-BUNDLE.md`](../docs/ANDROID-PHONE-BUNDLE.md) et [`../docs/AGENT-LECTURA-INTEGRATION.md`](../docs/AGENT-LECTURA-INTEGRATION.md) avant intégration à l’application Lectura.

Le paquet Atlas hors ligne est `assets/processor-index-v1.zip` (100 fiches textuelles et SVG). Les poids ONNX/tokenizer ne sont pas committés : l’utilisateur les télécharge une fois après confirmation, les hashes vérifiés sont dans `ProcessorMiniLmBundle.kt`. Après installation, modèle, index et apprentissage s’exécutent localement.

L’ancienne app synthétique reste un historique de pilote; ses essais ne valident ni la qualité du classement Atlas ni l’exécution du nouveau modèle ONNX ARM64. Tant que le workflow Android et un téléphone réel ne valident pas les nouvelles dépendances natives, ne pas considérer le paquet comme prêt pour déploiement.
