# entraîne, évalue sur la dernière année, écrit model/model.npz et model/metrics.json

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

from ml.dataset import CHEMIN_DEFAUT, TYPES, Ventes, load, validate
from ml.model import Estimateur, Params

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "model"


def scores(predit: np.ndarray, reel: np.ndarray) -> dict[str, float]:
    erreur = np.abs(predit - reel) / reel
    return {
        "mdape": round(float(np.median(erreur)), 4),
        "part_a_20pct": round(float(np.mean(erreur <= 0.20)), 4),
    }


def evalue(ventes: Ventes, params: Params) -> dict:
    # on apprend sur le passé et on teste sur la dernière année
    coupure = ventes.date.max() - np.timedelta64(365, "D")
    passe, test = ventes.filtre(ventes.date <= coupure), ventes.filtre(ventes.date > coupure)

    modele = Estimateur.fit(passe, params)
    biens = zip(test.type, test.surface, test.pieces, test.lat, test.lon, strict=True)
    predit = np.array([modele.estime(str(t), s, int(p), la, lo).prix for t, s, p, la, lo in biens])

    # méthode naïve : prix m² médian × surface
    mediane = {t: np.median(passe.prix_m2[passe.type == t]) for t in TYPES}
    naif = np.array([mediane[str(t)] for t in test.type]) * test.surface

    return {
        "ventes_test": len(test),
        "modele": scores(predit, test.prix),
        "naif": scores(naif, test.prix),
    }


def main(donnees: Path = CHEMIN_DEFAUT, sortie: Path = SORTIE) -> int:
    ventes = load(donnees)
    erreurs = validate(ventes)
    if erreurs:
        print("Jeu de données invalide :", *erreurs, sep="\n  ")
        return 1

    params = Params.from_json(RACINE / "ml" / "params.json")
    resultats = evalue(ventes, params)

    # le modèle livré, lui, voit toutes les ventes
    modele = Estimateur.fit(ventes, params)
    modele.meta = {
        "version": os.getenv("GIT_SHA", "local")[:12],
        "donnees_sha256": hashlib.sha256(donnees.read_bytes()).hexdigest()[:16],
        "ventes": len(ventes),
        "periode": [str(ventes.date.min()), str(ventes.date.max())],
        "evaluation": resultats,
    }
    modele.save(sortie / "model.npz")
    (sortie / "metrics.json").write_text(json.dumps(resultats, indent=2), encoding="utf-8")

    m, n = resultats["modele"], resultats["naif"]
    print(f"Test sur {resultats['ventes_test']} ventes")
    print(f"Erreur médiane : {m['mdape']:.1%} (méthode naïve : {n['mdape']:.1%})")
    print(f"À ±20 % : {m['part_a_20pct']:.0%} (méthode naïve : {n['part_a_20pct']:.0%})")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
