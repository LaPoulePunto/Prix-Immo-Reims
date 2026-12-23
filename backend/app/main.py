import os
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ml.dataset import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN
from ml.model import Estimateur

RACINE = Path(__file__).resolve().parents[1]
VERSION = os.getenv("APP_VERSION", "dev")
GIT_SHA = os.getenv("GIT_SHA", "local")
MODEL_PATH = Path(os.getenv("MODEL_PATH", RACINE / "model" / "model.npz"))
FRONTEND_DIR = Path(os.getenv("FRONTEND_DIR", RACINE.parent / "frontend"))

# leaflet (unpkg), tuiles osm et géocodage ign, rien d'autre
CSP = (
    "default-src 'self'; "
    "script-src 'self' https://unpkg.com; "
    "style-src 'self' https://unpkg.com; "
    "img-src 'self' data: https://tile.openstreetmap.org; "
    "connect-src 'self' https://data.geopf.fr; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


class Demande(BaseModel):
    type: Literal["appartement", "maison"]
    surface: float = Field(ge=9, le=400, description="Surface habitable en m²")
    pieces: int = Field(ge=1, le=15)
    lat: float = Field(ge=LAT_MIN, le=LAT_MAX, description="Latitude (Reims uniquement)")
    lon: float = Field(ge=LON_MIN, le=LON_MAX, description="Longitude (Reims uniquement)")


def create_app(modele: Estimateur | None = None, model_path: Path = MODEL_PATH) -> FastAPI:
    if modele is None and model_path.exists():
        modele = Estimateur.load(model_path)

    app = FastAPI(title="Prix Immo Reims", version=VERSION)

    @app.middleware("http")
    async def entetes_securite(request: Request, call_next):
        reponse = await call_next(request)
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        # swagger charge ses scripts depuis un cdn
        if not request.url.path.startswith("/docs"):
            reponse.headers["Content-Security-Policy"] = CSP
        return reponse

    def modele_requis() -> Estimateur:
        if modele is None:
            raise HTTPException(status_code=503, detail="Aucun modèle chargé.")
        return modele

    @app.get("/health")
    def sante() -> dict:
        return {
            "status": "ok" if modele else "degraded",
            "version": VERSION,
            "git_sha": GIT_SHA,
            "modele": modele.meta.get("version") if modele else None,
        }

    @app.post("/api/estimation")
    def estimation(d: Demande) -> dict:
        m = modele_requis()
        e = m.estime(d.type, d.surface, d.pieces, d.lat, d.lon)
        return {**asdict(e), "date_reference": m.date_reference}

    @app.get("/api/modele")
    def infos_modele() -> dict:
        m = modele_requis()
        return {**m.meta, "params": asdict(m.params)}

    if FRONTEND_DIR.is_dir():
        app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

    return app


app = create_app()
