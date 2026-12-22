"""Vérification déterministe de cohérence du contrat, sans métrique de qualité."""

from cerveau.contract import validate_case


def main() -> None:
    validate_case(
        {
            "schema_version": "1.0",
            "input": {
                "text": "Bonjour.",
                "context_mode": "auto",
                "candidates": [],
                "manual_decisions": [],
            },
            "output": {
                "placements": [],
                "abstentions": [],
                "conflicts": [],
                "model_version": "none",
                "signature": "demo",
            },
        }
    )
    print("Contrat de démonstration valide (aucune métrique de modèle calculée).")


if __name__ == "__main__":
    main()
