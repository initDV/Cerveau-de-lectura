# Intégration Lectura — brouillon

Le contrat JSON versionné est défini dans `data/schemas/contract-v1.schema.json`. Son validateur Python est un prototype, pas encore un binding stable.

Aucun exemple Qt/C++, Java/Android ou JavaScript/Web n’est certifié : les runtimes ONNX des plateformes ne sont pas encore alignés et le tokenizer/prétraitement commun n’est pas choisi. Ne pas intégrer de modèle avant validation de ces points. Les vecteurs v1 sont dans `tests/vectors/contract-v1.json`; ils testent seulement la forme du contrat, pas la parité sémantique.
