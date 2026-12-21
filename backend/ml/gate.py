# barrière de qualité : exit 1 (et pas d'image) si le modèle est moins bon que la prod

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]


def main(
    metrics: Path = RACINE / "model" / "metrics.json",
    reference: Path = RACINE / "ml" / "reference.json",
) -> int:
    resultats = json.loads(metrics.read_text(encoding="utf-8"))
    prod = json.loads(reference.read_text(encoding="utf-8"))
    erreur, naif = resultats["modele"]["mdape"], resultats["naif"]["mdape"]
    plafond = prod["mdape"] + prod["tolerance"]

    regles = [
        (f"Fait mieux que la méthode naïve : {erreur:.1%} contre {naif:.1%}", erreur < naif),
        (f"Pas de régression par rapport à la prod : {erreur:.1%}, plafond {plafond:.1%}",
         erreur <= plafond),
    ]
    for texte, ok in regles:
        print(f"[{'OK' if ok else 'ÉCHEC'}] {texte}")

    if all(ok for _, ok in regles):
        print("Modèle accepté.")
        return 0
    print("Modèle refusé : il ne sera pas déployé.")
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
