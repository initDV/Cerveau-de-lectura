"""Fixture synthétique fixe et extraction Atlas commune aux benchmarks encodeurs."""
from __future__ import annotations

import json
from pathlib import Path

PHRASES = [
    "Le processeur exécute les instructions du programme.",
    "Le téléphone se connecte au réseau sans fil.",
    "Une batterie déchargée empêche le démarrage de l'appareil.",
    "Le navigateur affiche une page Internet.",
    "Un logiciel malveillant chiffre les fichiers personnels.",
    "La sauvegarde permet de restaurer les documents supprimés.",
    "Le mot de passe protège l'accès au compte.",
    "Une mise à jour corrige une faille de sécurité.",
    "Le disque dur conserve les données même hors tension.",
    "Le câble relie l'écran à l'ordinateur.",
    "Le réseau local relie les appareils d'une maison.",
    "Le chiffrement rend les données illisibles sans la clé.",
    "Le compte est bloqué après plusieurs tentatives erronées.",
    "Une application demande l'autorisation d'accéder au microphone.",
    "Le serveur refuse la connexion faute d'identifiants valides.",
    "Le fichier téléchargé est endommagé et ne peut pas s'ouvrir.",
    "La mémoire vive est presque entièrement utilisée.",
    "Le système redémarre après l'installation du correctif.",
    "L'imprimante est détectée mais reste hors ligne.",
    "Le message contient un lien suspect vers un faux site bancaire.",
    "Le clavier sans fil ne répond plus malgré une batterie neuve.",
    "La vidéo s'interrompt lorsque le débit Internet diminue.",
    "Le logiciel affiche une erreur pendant l'exportation du document.",
    "L'utilisateur a oublié le code de déverrouillage de son téléphone.",
    "Le pare-feu bloque les connexions entrantes inconnues.",
    "Le stockage est plein à cause des anciennes vidéos.",
    "Le site demande des informations privées sans expliquer pourquoi.",
    "Le capteur ne fonctionne pas après le remplacement de la pièce.",
    "La connexion Bluetooth est instable entre les deux appareils.",
    "Le document a été modifié et enregistré dans le mauvais dossier.",
]

def atlas_cards(root: Path) -> list[dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for path in sorted((root / "domains").rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        for item in data if isinstance(data, list) else [data]:
            if not isinstance(item, dict) or not item.get("id") or not item.get("title_fr"):
                continue
            triggers = item.get("triggers", [])
            if isinstance(triggers, str):
                triggers = [triggers]
            if not isinstance(triggers, list):
                continue
            text = " ".join(filter(None, [str(item["title_fr"]), str(item.get("description_fr", "")),
                                             " ".join(str(t) for t in triggers if isinstance(t, str))]))
            result[str(item["id"])] = {"id": str(item["id"]), "title": str(item["title_fr"]), "text": text}
    if not result:
        raise RuntimeError(f"Aucune fiche Atlas trouvée dans {root}")
    return [result[key] for key in sorted(result)]

