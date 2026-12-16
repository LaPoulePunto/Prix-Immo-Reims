from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

CHEMIN_DEFAUT = Path(__file__).resolve().parents[1] / "dataset" / "ventes_reims.csv"
TYPES = ("appartement", "maison")

TYPES_COLONNES = {"date": "datetime64[D]", "type": str, "prix": float, "surface": float,
                  "pieces": int, "lat": float, "lon": float, "voie": str}

# reims, avec un peu de marge
LAT_MIN, LAT_MAX = 49.18, 49.32
LON_MIN, LON_MAX = 3.95, 4.13

MIN_VENTES = 5_000


@dataclass
class Ventes:
    date: np.ndarray
    type: np.ndarray
    prix: np.ndarray
    surface: np.ndarray
    pieces: np.ndarray
    lat: np.ndarray
    lon: np.ndarray
    voie: np.ndarray

    def __len__(self) -> int:
        return len(self.prix)

    @property
    def prix_m2(self) -> np.ndarray:
        return self.prix / self.surface

    def filtre(self, masque: np.ndarray) -> Ventes:
        return Ventes(**{nom: valeur[masque] for nom, valeur in self.__dict__.items()})


def depuis_lignes(lignes: list[dict[str, str]]) -> Ventes:
    colonnes = TYPES_COLONNES.items()
    return Ventes(**{nom: np.array([lg[nom] for lg in lignes], dtype=t) for nom, t in colonnes})


def load(chemin: Path = CHEMIN_DEFAUT) -> Ventes:
    with Path(chemin).open(encoding="utf-8") as f:
        return depuis_lignes(list(csv.DictReader(f)))


def validate(ventes: Ventes, aujourd_hui: date | None = None) -> list[str]:
    erreurs = []
    if len(ventes) < MIN_VENTES:
        erreurs.append(f"{len(ventes)} ventes seulement, il en faut au moins {MIN_VENTES}")
        return erreurs
    if set(ventes.type) - set(TYPES):
        erreurs.append("types de biens inconnus")
    dans_reims = (
        (ventes.lat >= LAT_MIN) & (ventes.lat <= LAT_MAX)
        & (ventes.lon >= LON_MIN) & (ventes.lon <= LON_MAX)
    )
    if not dans_reims.all():
        erreurs.append(f"{int((~dans_reims).sum())} ventes hors de l'emprise de Reims")
    if (ventes.surface <= 0).any() or (ventes.prix <= 0).any() or (ventes.pieces < 1).any():
        erreurs.append("surfaces, prix ou nombres de pièces nuls ou négatifs")
    if (ventes.date > np.datetime64(aujourd_hui or date.today(), "D")).any():
        erreurs.append("ventes datées dans le futur")
    return erreurs


def main() -> int:
    ventes = load()
    erreurs = validate(ventes)
    print(f"{len(ventes)} ventes, du {ventes.date.min()} au {ventes.date.max()}")
    for erreur in erreurs:
        print(f"  ERREUR  {erreur}")
    print("Jeu de données invalide." if erreurs else "Jeu de données valide.")
    return 1 if erreurs else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
