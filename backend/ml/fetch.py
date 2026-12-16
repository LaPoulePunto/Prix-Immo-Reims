# télécharge DVF pour Reims et réécrit dataset/ventes_reims.csv

from __future__ import annotations

import csv
import io
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from ml.dataset import CHEMIN_DEFAUT

URL = "https://files.data.gouv.fr/geo-dvf/latest/csv/{annee}/communes/51/51454.csv"
ANNEES = range(2021, 2031)

COLONNES = ["date", "type", "prix", "surface", "pieces", "lat", "lon", "voie", "code_postal"]
LOGEMENTS = {"Appartement": "appartement", "Maison": "maison"}

# bornes larges, juste pour virer les erreurs de saisie
SURFACE_MIN, SURFACE_MAX = 9, 400
PRIX_MIN, PRIX_MAX = 15_000, 2_000_000
PRIX_M2_MIN, PRIX_M2_MAX = 400, 12_000

PARTICULES = {"de", "des", "du", "la", "le", "les", "et", "a", "au", "aux", "en", "sur"}


def nom_voie(brut: str) -> str:
    # RUE DES MOULINS -> Rue des Moulins
    mots = brut.lower().split()
    sortie: list[str] = []
    for i, mot in enumerate(mots):
        if i > 0 and mot in {"d", "l"} and i + 1 < len(mots):
            sortie.append(mot + "'")
        elif i > 0 and mot in PARTICULES:
            sortie.append(mot)
        else:
            sortie.append(mot.capitalize())
    return " ".join(sortie).replace("' ", "'")


def _nombre(valeur: str) -> float | None:
    try:
        return float(valeur.replace(",", "."))
    except (AttributeError, ValueError):
        return None


def clean(lignes: Iterable[dict[str, str]]) -> list[dict[str, object]]:
    # une vente = une mutation, qui peut avoir plusieurs lignes (appart + cave...)
    # on ne garde que celles avec un seul logement, sinon le prix ne colle pas
    mutations: dict[str, list[dict[str, str]]] = defaultdict(list)
    for ligne in lignes:
        mutations[ligne["id_mutation"]].append(ligne)

    ventes: list[dict[str, object]] = []
    for lignes_mutation in mutations.values():
        if any(lg["nature_mutation"] != "Vente" for lg in lignes_mutation):
            continue
        types = {lg["type_local"] for lg in lignes_mutation if lg["type_local"]}
        if not types <= {"Appartement", "Maison", "Dépendance"}:
            continue  # local commercial ou industriel dans le lot
        logements = [lg for lg in lignes_mutation if lg["type_local"] in LOGEMENTS]
        if len(logements) != 1:
            continue
        lg = logements[0]

        prix = _nombre(lg["valeur_fonciere"])
        surface = _nombre(lg["surface_reelle_bati"])
        pieces = _nombre(lg["nombre_pieces_principales"])
        lat, lon = _nombre(lg["latitude"]), _nombre(lg["longitude"])
        if None in (prix, surface, pieces, lat, lon):
            continue
        if not (SURFACE_MIN <= surface <= SURFACE_MAX and PRIX_MIN <= prix <= PRIX_MAX):
            continue
        if not PRIX_M2_MIN <= prix / surface <= PRIX_M2_MAX or pieces < 1:
            continue

        ventes.append(
            {
                "date": lg["date_mutation"],
                "type": LOGEMENTS[lg["type_local"]],
                "prix": round(prix),
                "surface": round(surface),
                "pieces": int(pieces),
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "voie": nom_voie(lg["adresse_nom_voie"]),
                "code_postal": lg["code_postal"],
            }
        )

    ventes.sort(key=lambda v: (v["date"], v["lat"], v["lon"], v["prix"]))
    return ventes


def download(annee: int) -> str | None:  # pragma: no cover - accès réseau
    url = URL.format(annee=annee)  # URL https fixe, pas de saisie utilisateur
    try:
        with urllib.request.urlopen(url, timeout=60) as reponse:  # nosec B310
            return reponse.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None  # année pas encore publiée
        raise


def write(ventes: list[dict[str, object]], chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ventes)


def main() -> int:  # pragma: no cover - accès réseau
    lignes: list[dict[str, str]] = []
    for annee in ANNEES:
        texte = download(annee)
        if texte is None:
            continue
        lues = list(csv.DictReader(io.StringIO(texte)))
        print(f"{annee} : {len(lues)} lignes DVF")
        lignes.extend(lues)

    ventes = clean(lignes)
    write(ventes, CHEMIN_DEFAUT)
    print(f"{len(ventes)} ventes retenues -> {CHEMIN_DEFAUT}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
