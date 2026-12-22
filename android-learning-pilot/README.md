# Moteur Android Cerveau — module et paquet d’intégration

Le module réutilisable `:core` contient le moteur local de propositions/apprentissage, SQLite, le téléchargeur à la demande, l’encodeur MiniLM ONNX ARM64 et le loader Atlas. Voir [`../docs/ANDROID-PHONE-BUNDLE.md`](../docs/ANDROID-PHONE-BUNDLE.md) et [`../docs/AGENT-LECTURA-INTEGRATION.md`](../docs/AGENT-LECTURA-INTEGRATION.md).

Le bundle Atlas est `assets/atlas-index-650-v1.zip` : 650 fiches textuelles et leurs 650 SVG, depuis le commit Atlas épinglé dans `assets/atlas/index.json`. Le générateur est `tools/build_android_atlas_bundle.py`. Les poids ONNX et tokenizer restent des téléchargements explicites, hashés et privés; ils ne sont pas committés.

L'ancienne app synthétique reste un pilote, pas l'application Lectura intégrée. La CI vérifie le build core/app; l'agent Lectura doit encore relier le core à l'UI et valider le moteur sur un téléphone ARM64.
