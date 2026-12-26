# Prix Immo Reims

Projet du module DevOps, Master 1 IA, Université de Reims Champagne-Ardenne (2026/2027).

Prix Immo Reims estime le prix d'un appartement ou d'une maison à Reims à partir des ventes enregistrées chez les notaires (DVF). À partir d'une adresse, d'une surface et d'un nombre de pièces, l'application renvoie un prix, une fourchette, un niveau de fiabilité et **les ventes comparables utilisées**, affichées sur une carte.

Le modèle est réentraîné et évalué à chaque push. Si un changement de code, de paramètres ou de données le rend moins précis que celui en production, l'image n'est pas publiée.

## Démarrer

Prérequis : [uv](https://docs.astral.sh/uv/) et Docker.

```bash
cd backend
uv sync                                         # dépendances Python (uv.lock)
uv run python -m ml.train                       # entraîne le modèle (backend/model/)
uv run uvicorn app.main:app --reload            # API + interface sur http://localhost:8000
```

Avec Docker, après l'entraînement : `docker compose up --build` depuis la racine. L'application répond sur http://localhost:8000 et la documentation de l'API sur http://localhost:8000/docs.

## Commandes

Toutes se lancent depuis `backend/`.

| Commande | Rôle |
|---|---|
| `uv run python -m ml.fetch` | Retélécharge DVF et régénère `dataset/ventes_reims.csv` |
| `uv run python -m ml.dataset` | Vérifie le jeu de données |
| `uv run python -m ml.train` | Entraîne, évalue sur les 12 derniers mois, écrit `model/` |
| `uv run python -m ml.gate` | Échoue si le modèle est moins bon que celui en production |
| `uv run pytest` | Tests, couverture minimale 85 % |
| `uv run ruff check app ml tests` | Lint |
| `uv run bandit -r app ml -ll` | Analyse de sécurité du code |


## Organisation du dépôt

```
backend/
  app/        API FastAPI (sert aussi la page)
  ml/         données, modèle, entraînement, barrière de qualité
              (params.json : hyperparamètres ; reference.json : erreur de la prod)
  dataset/    ventes nettoyées, versionnées dans Git
  tests/
frontend/     page unique (HTML, CSS, JS)
Dockerfile    image unique : API + page + modèle
.github/      CI/CD, Dependabot
docs/         rapport, slides, vidéo, Scrum
```

## Données

Ventes : [DVF géolocalisées](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/) (Etalab, licence ouverte 2.0). Géocodage : Géoplateforme IGN. Fond de carte : © contributeurs OpenStreetMap.
