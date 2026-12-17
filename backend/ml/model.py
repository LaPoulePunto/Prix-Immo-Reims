# k ventes les plus proches (distance, surface, pièces), prix au m² ramenés à aujourd'hui
# avec un indice trimestriel, puis médiane pondérée

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from ml.dataset import TYPES, Ventes

# centre de reims, pour passer des degrés aux km
LAT0, LON0 = 49.2535, 4.0340
KM_PAR_DEG_LAT = 110.57
KM_PAR_DEG_LON = 111.32 * math.cos(math.radians(LAT0))


@dataclass(frozen=True)
class Params:
    k: int = 10
    echelle_km: float = 0.3  # 300 m de distance pèsent autant que...
    echelle_surface: float = 0.4  # ...un écart de surface de 40 % (en log)...
    echelle_pieces: float = 3.0  # ...ou 3 pièces d'écart.
    quantile_bas: float = 0.25
    quantile_haut: float = 0.75
    rayon_fiable_km: float = 1.0  # au-delà, les comparables sont trop loin

    @classmethod
    def from_json(cls, chemin: Path) -> Params:
        return cls(**json.loads(Path(chemin).read_text(encoding="utf-8")))


@dataclass
class Comparable:
    date: str
    voie: str
    surface: float
    pieces: int
    prix: float
    prix_m2_actualise: float
    distance_m: float
    lat: float
    lon: float


@dataclass
class Estimation:
    prix: float
    prix_bas: float
    prix_haut: float
    prix_m2: float
    fiabilite: str  # "bonne", "moyenne" ou "faible"
    distance_mediane_m: float
    comparables: list[Comparable] = field(default_factory=list)


def en_km(lat: np.ndarray | float, lon: np.ndarray | float) -> tuple:
    return (np.asarray(lon) - LON0) * KM_PAR_DEG_LON, (np.asarray(lat) - LAT0) * KM_PAR_DEG_LAT


def trimestre(dates: np.ndarray) -> np.ndarray:
    annee = dates.astype("datetime64[Y]").astype(int) + 1970
    mois = dates.astype("datetime64[M]").astype(int) % 12
    return annee * 4 + mois // 3


def libelle_trimestre(t: int) -> str:
    return f"{t // 4}-T{t % 4 + 1}"


def indice_marche(ventes: Ventes) -> tuple[np.ndarray, np.ndarray]:
    # médiane par trimestre lissée sur 3, base 1 au dernier
    trimestres = trimestre(ventes.date)
    cles = np.unique(trimestres)
    medianes = np.array([np.median(ventes.prix_m2[trimestres == c]) for c in cles])
    lisse = np.array([medianes[max(0, i - 1) : i + 2].mean() for i in range(len(medianes))])
    return cles, lisse / lisse[-1]


def quantile_pondere(valeurs: np.ndarray, poids: np.ndarray, q: float) -> float:
    ordre = np.argsort(valeurs)
    v, w = valeurs[ordre], poids[ordre]
    cumul = (np.cumsum(w) - 0.5 * w) / w.sum()
    return float(np.interp(q, cumul, v))


class Estimateur:
    def __init__(
        self,
        ventes: Ventes,
        params: Params,
        trimestres: np.ndarray,
        indice: np.ndarray,
        meta: dict | None = None,
    ) -> None:
        self.ventes = ventes
        self.params = params
        self.trimestres = trimestres
        self.indice = indice
        self.meta = meta or {}
        self._x, self._y = en_km(ventes.lat, ventes.lon)
        self._log_surface = np.log(ventes.surface)
        position = np.searchsorted(trimestres, trimestre(ventes.date)).clip(0, len(indice) - 1)
        self._prix_m2_actualise = ventes.prix_m2 / indice[position]
        self._par_type = {t: np.flatnonzero(ventes.type == t) for t in TYPES}

    @classmethod
    def fit(cls, ventes: Ventes, params: Params | None = None) -> Estimateur:
        trimestres, indice = indice_marche(ventes)
        return cls(ventes, params or Params(), trimestres, indice)

    @property
    def date_reference(self) -> str:
        return libelle_trimestre(int(self.trimestres[-1]))

    def estime(
        self, type_bien: str, surface: float, pieces: int, lat: float, lon: float
    ) -> Estimation:
        p = self.params
        candidats = self._par_type[type_bien]
        x, y = en_km(lat, lon)
        dist_km = np.hypot(self._x[candidats] - x, self._y[candidats] - y)
        d = np.sqrt(
            (dist_km / p.echelle_km) ** 2
            + ((self._log_surface[candidats] - math.log(surface)) / p.echelle_surface) ** 2
            + ((self.ventes.pieces[candidats] - pieces) / p.echelle_pieces) ** 2
        )
        k = min(p.k, len(candidats))
        proches = np.argpartition(d, k - 1)[:k]
        proches = proches[np.argsort(d[proches])]
        idx = candidats[proches]
        poids = 1.0 / (1.0 + d[proches])
        prix_m2 = self._prix_m2_actualise[idx]

        m2 = quantile_pondere(prix_m2, poids, 0.5)
        bas = quantile_pondere(prix_m2, poids, p.quantile_bas)
        haut = quantile_pondere(prix_m2, poids, p.quantile_haut)
        dist_mediane = float(np.median(dist_km[proches]))

        if dist_mediane <= p.rayon_fiable_km / 2 and (haut - bas) / m2 <= 0.3:
            fiabilite = "bonne"
        elif dist_mediane <= p.rayon_fiable_km:
            fiabilite = "moyenne"
        else:
            fiabilite = "faible"

        v = self.ventes
        comparables = [
            Comparable(
                date=str(v.date[i]),
                voie=str(v.voie[i]),
                surface=float(v.surface[i]),
                pieces=int(v.pieces[i]),
                prix=float(v.prix[i]),
                prix_m2_actualise=round(float(self._prix_m2_actualise[i])),
                distance_m=round(float(dist_km[j]) * 1000),
                lat=float(v.lat[i]),
                lon=float(v.lon[i]),
            )
            for i, j in zip(idx, proches, strict=True)
        ]
        return Estimation(
            prix=round(m2 * surface, -2),
            prix_bas=round(bas * surface, -2),
            prix_haut=round(haut * surface, -2),
            prix_m2=round(m2),
            fiabilite=fiabilite,
            distance_mediane_m=round(dist_mediane * 1000),
            comparables=comparables,
        )

    # pas de pickle : que des tableaux numpy + du json
    def save(self, chemin: Path) -> None:
        chemin = Path(chemin)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        meta = {**self.meta, "params": asdict(self.params)}
        np.savez_compressed(
            chemin,
            meta=np.array(json.dumps(meta, ensure_ascii=False)),
            trimestres=self.trimestres,
            indice=self.indice,
            **self.ventes.__dict__,
        )

    @classmethod
    def load(cls, chemin: Path) -> Estimateur:
        with np.load(Path(chemin), allow_pickle=False) as data:
            meta = json.loads(str(data["meta"]))
            ventes = Ventes(**{nom: data[nom] for nom in Ventes.__dataclass_fields__})
            params = Params(**meta.pop("params"))
            return cls(ventes, params, data["trimestres"], data["indice"], meta)
