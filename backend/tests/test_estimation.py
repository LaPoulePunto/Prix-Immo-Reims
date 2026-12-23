import json
from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from ml import dataset, gate, train
from ml.dataset import Ventes
from ml.fetch import clean, write
from ml.model import LAT0, LON0, Estimateur, Params

DEMANDE = {"type": "appartement", "surface": 65, "pieces": 3, "lat": LAT0, "lon": LON0}


@pytest.fixture(scope="session")
def ventes() -> Ventes:
    # faux marché : plus cher au centre
    n = 800
    rng = np.random.default_rng(0)
    dates = np.datetime64("2023-01-01") + rng.integers(0, 730, n).astype("timedelta64[D]")
    lat = LAT0 + rng.uniform(-0.03, 0.03, n)
    lon = LON0 + rng.uniform(-0.045, 0.045, n)
    dist_km = np.hypot((lat - LAT0) * 110.57, (lon - LON0) * 72.6)
    surface = rng.uniform(20, 150, n).round()
    prix_m2 = 3800 - 600 * dist_km + rng.normal(0, 150, n)
    return Ventes(
        date=dates,
        type=np.where(rng.random(n) < 0.75, "appartement", "maison"),
        prix=(prix_m2 * surface).round(),
        surface=surface,
        pieces=np.clip((surface / 22).round(), 1, 8).astype(int),
        lat=lat,
        lon=lon,
        voie=np.array([f"Rue {i}" for i in range(n)]),
    )


@pytest.fixture(scope="session")
def estimateur(ventes) -> Estimateur:
    modele = Estimateur.fit(ventes, Params())
    modele.meta = {"version": "test"}
    return modele


@pytest.fixture
def client(estimateur):
    return TestClient(create_app(modele=estimateur))


@pytest.fixture(scope="module")
def sortie(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("model")
    assert train.main(sortie=dossier) == 0
    return dossier


def ligne_dvf(mutation="m1", **champs) -> dict[str, str]:
    base = {
        "id_mutation": mutation, "date_mutation": "2024-03-01", "nature_mutation": "Vente",
        "valeur_fonciere": "180000", "type_local": "Appartement", "surface_reelle_bati": "60",
        "nombre_pieces_principales": "3", "latitude": "49.25", "longitude": "4.03",
        "adresse_nom_voie": "RUE DE VESLE", "code_postal": "51100",
    }
    return {**base, **champs}


def test_health(client):
    sante = client.get("/health").json()
    assert sante["status"] == "ok"
    assert sante["modele"] == "test"


def test_estimation(client):
    reponse = client.post("/api/estimation", json=DEMANDE)
    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["prix_bas"] <= corps["prix"] <= corps["prix_haut"]
    assert len(corps["comparables"]) == 10


def test_une_adresse_hors_de_reims_est_refusee(client):
    reponse = client.post("/api/estimation", json={**DEMANDE, "lat": 48.85})
    assert reponse.status_code == 422
    assert reponse.json()["detail"][0]["loc"][-1] == "lat"


def test_sans_modele(tmp_path):
    client = TestClient(create_app(model_path=tmp_path / "absent.npz"))
    assert client.get("/health").json()["status"] == "degraded"
    assert client.post("/api/estimation", json=DEMANDE).status_code == 503


def test_modele_charge_depuis_le_disque(estimateur, tmp_path):
    estimateur.save(tmp_path / "model.npz")
    client = TestClient(create_app(model_path=tmp_path / "model.npz"))
    assert client.get("/api/modele").json()["params"]["k"] == 10


def test_page_et_entetes_de_securite(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert "content-security-policy" not in client.get("/docs").headers


def test_estimation_coherente(estimateur):
    e = estimateur.estime("appartement", 60, 3, LAT0, LON0)
    assert len(e.comparables) == Params().k
    assert e.prix_bas <= e.prix <= e.prix_haut
    assert e.prix == pytest.approx(e.prix_m2 * 60, rel=0.01)


def test_le_centre_est_plus_cher_que_la_peripherie(estimateur):
    centre = estimateur.estime("appartement", 60, 3, LAT0, LON0)
    loin = estimateur.estime("appartement", 60, 3, LAT0 + 0.028, LON0 + 0.04)
    assert centre.prix_m2 > loin.prix_m2 + 500


def test_fiabilite_faible_hors_des_ventes_connues(estimateur):
    assert estimateur.estime("maison", 90, 4, LAT0, LON0 + 0.12).fiabilite == "faible"


def test_sauvegarde_et_rechargement(estimateur, tmp_path):
    estimateur.save(tmp_path / "model.npz")
    recharge = Estimateur.load(tmp_path / "model.npz")
    bien = ("maison", 100, 4, LAT0, LON0)
    assert recharge.estime(*bien) == estimateur.estime(*bien)


def test_le_jeu_de_donnees_du_depot_est_valide():
    assert dataset.main() == 0


def test_la_validation_detecte_les_valeurs_impossibles():
    ventes = dataset.load()
    abime = replace(ventes, lat=np.where(np.arange(len(ventes)) == 0, 48.85, ventes.lat))
    erreurs = " | ".join(dataset.validate(abime, aujourd_hui=date(2024, 6, 1)))
    assert "hors de l'emprise" in erreurs
    assert "futur" in erreurs


def test_nettoyage_dvf(tmp_path):
    lignes = [
        ligne_dvf(),  # un appartement vendu avec sa cave : gardé
        ligne_dvf(type_local="Dépendance", surface_reelle_bati="", nombre_pieces_principales=""),
        ligne_dvf("deux"),  # deux logements dans la même vente : écarté
        ligne_dvf("deux", surface_reelle_bati="40"),
        ligne_dvf("aberrant", valeur_fonciere="1500"),
    ]
    write(clean(lignes), tmp_path / "ventes.csv")
    ventes = dataset.load(tmp_path / "ventes.csv")
    assert ventes.prix.tolist() == [180000]
    assert ventes.voie.tolist() == ["Rue de Vesle"]


def test_le_modele_bat_la_methode_naive(sortie):
    metriques = json.loads((sortie / "metrics.json").read_text())
    assert metriques["modele"]["mdape"] < metriques["naif"]["mdape"]
    assert (sortie / "model.npz").exists()


def test_train_refuse_un_jeu_invalide(tmp_path):
    csv = tmp_path / "vide.csv"
    csv.write_text("date,type,prix,surface,pieces,lat,lon,voie,code_postal\n")
    assert train.main(donnees=csv, sortie=tmp_path) == 1


# on ne compare pas à reference.json ici : c'est le boulot de la barrière en CI
@pytest.mark.parametrize("mdape_prod, code", [(0.5, 0), (0.05, 1)])
def test_la_barriere(sortie, tmp_path, mdape_prod, code):
    reference = tmp_path / "reference.json"
    reference.write_text(json.dumps({"mdape": mdape_prod, "tolerance": 0.005}))
    assert gate.main(metrics=sortie / "metrics.json", reference=reference) == code
