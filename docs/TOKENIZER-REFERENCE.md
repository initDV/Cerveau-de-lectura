# Référence reproductible du tokenizer E5

## Génération sur le poste qui détient le tokenizer

Les phrases publiques et synthétiques sont dans `tests/tokenizer-reference/phrases-public.jsonl`. Chaque ligne est un objet JSONL `id`/`text`; les chaînes vides et les espaces/tabulations internes sont des entrées explicites, sans confusion avec un séparateur de lignes. Après installation locale du projet avec l'extra E5 :

```sh
cerveau tokens-reference \
  --tokenizer /chemin/vers/tokenizer.json \
  --phrases tests/tokenizer-reference/phrases-public.jsonl \
  --sortie tests/tokenizer-reference/encodings.jsonl
```

La commande vérifie d’abord SHA-256 `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39`; en cas d’écart elle s’arrête avant de lire les phrases et avant de créer la sortie. L’export comporte une ligne d’en-tête puis deux lignes par entrée (préfixes `query: ` et `passage: `). Chaque ligne d’encodage contient le texte original, le préfixe, les IDs, les tokens, le masque d’attention, le nombre d’IDs avant troncature et le booléen `truncated_at_256`. Les IDs et tokens incluent les éventuels tokens spéciaux effectivement insérés par le post-processeur.

## Chaîne exacte et source de vérité

Ne pas inscrire en dur une hypothèse sur le normaliseur, le pré-tokeniseur ou les jetons spéciaux : le fichier épinglé est la source de vérité. L’en-tête de sortie enregistre le type du modèle tokenizer (`model.type`), la taille de son vocabulaire, `unk_token`/`unk_id`, l’état effectif renvoyé par la bibliothèque `tokenizers` (`normalizer`, `pre_tokenizer`, `post_processor`), les jetons marqués `special` dans `added_tokens` avec leurs options, leurs IDs, le SHA-256, l’activation des jetons spéciaux et la configuration de troncature. Le vocabulaire est lu aussi bien depuis une map BPE/WordPiece que depuis la liste ordonnée de paires pièce/score Unigram. Pour chaque entrée, la chaîne appelée est :

1. concaténer littéralement le préfixe et le texte (aucune normalisation Python préalable);
2. appeler `Tokenizer.encode(input, add_special_tokens=True)`, qui applique les composants configurés du tokenizer dans leur ordre opérationnel : normaliseur, pré-tokeniseur, modèle, puis post-processeur avec l’ordre et le nombre de jetons spéciaux qu’il décrit;
3. compter les IDs de cette sortie complète avec un clone du tokenizer dont la troncature est désactivée;
4. sur le tokenizer de production, appliquer troncature droite, stratégie `LongestFirst`, stride 0 et limite 256; produire IDs, pièces token et `attention_mask` alignés issus du même `Encoding`.

Pour l’inférence E5 de ce dépôt, le masque est fourni à ONNX. Si le tenseur de sortie est token-par-token, le code effectue le mean pooling pondéré par le masque puis la normalisation L2; si ONNX renvoie déjà un vecteur par séquence, ce vecteur est normalisé directement en L2. La sortie d’indexation des fiches et de requête doit utiliser les mêmes conventions `passage:`/`query:`. Le JSONL de référence documente la tokenisation; les détails exacts effectifs (dont les tokens spéciaux en début/fin) sont ceux de l’en-tête généré, pas ceux supposés par ce texte.

## Non-régression et lecteur indépendant

`tests/test_tokens_reference.py` vérifie la génération déterministe d’un tokenizer jouet connu, la concordance IDs/tokens/masque, le comptage et la troncature 256, et l’arrêt sur empreinte invalide. Il s’agit d’un test du pipeline d’export, pas d’un oracle inventé pour le tokenizer épinglé. Après la première génération locale avec l’artefact épinglé, conserver dans le dépôt une petite fixture d’or issue de cette sortie (en-tête et quelques cas courts, longs et accentués) et comparer les IDs exacts dans CI avant toute modification du tokenizer. Ne pas fabriquer ces IDs sans posséder l’artefact vérifié.

Un lecteur Java Android ou un second lecteur doit lire JSONL UTF-8 ligne par ligne, parser chaque objet, ignorer/valider `record_type=header`, puis pour chaque `record_type=encoding` vérifier les tailles égales de `ids`, `tokens` et `attention_mask`, la valeur de SHA et le comptage avant troncature. Il ne doit ni normaliser ni retokeniser le texte de la fixture : la comparaison porte sur les tableaux d’IDs et le masque sauvegardés. Cela permet de distinguer un problème d’interprétation JSON/UTF-8 côté Android d’une divergence de tokenizer natif.
