# Suivi Scrum : Prix Immo Reims

Du 4 décembre 2026 au 3 janvier 2027, soutenance le 4 janvier. 5 personnes, 4 sprints d'une semaine (le dernier fait 10 jours à cause des fêtes).

## Rôles

| Qui | Rôle Scrum | Technique |
|---|---|---|
| Thibault | Product Owner | Interface web, rapport |
| Oscar | Scrum Master | GitFlow, revues de code, vidéo |
| Charly | Équipe | Données DVF, modèle, barrière de qualité |
| Sami | Équipe | API, Docker, GitHub Actions, GHCR |
| Muzhgan | Équipe | Bandit, Trivy, CSP, Dependabot |

## Backlog

| ID | User story | Pts | Sprint prévu | Sprint réel |
|---|---|---|---|---|
| US-01 | Dépôt avec `main`/`develop` et `uv` | 2 | 1 | 1 |
| US-02 | Récupérer les ventes DVF de Reims, garder les ventes d'un seul logement | 5 | 1 | 1 |
| US-03 | Modèle par ventes comparables + indice de marché | 5 | 1 | 1 |
| US-04 | Évaluer sur les 12 derniers mois, comparer à une méthode naïve | 3 | 1 | 2 |
| US-05 | API : prix, fourchette, fiabilité, comparables | 3 | 2 | 2 |
| US-06 | Page web : adresse → estimation + ventes sur une carte | 5 | 2 | 3 |
| US-07 | Tests, couverture ≥ 85 % | 3 | 2 | 2 |
| US-08 | CI sur chaque PR : lint, Bandit, tests, données, entraînement | 5 | 3 | 3 |
| US-09 | Barrière : un modèle moins bon que la prod n'est pas déployé | 3 | 3 | 3 |
| US-10 | Image Docker non-root, testée, scannée (Trivy), publiée sur GHCR | 5 | 4 | 4 |
| US-11 | Rapport, slides, vidéo | 3 | 4 | 4 |

42 points au total. Toutes les stories sont obligatoires pour la soutenance.

## Critères d'acceptation (exemples)

US-04
- Test = ventes des 12 derniers mois uniquement, jamais utilisées comme comparables.
- Affiche l'erreur médiane (MdAPE) du modèle et de la méthode naïve.

US-06
- Autocomplétion de l'adresse, limitée à Reims.
- Adresse hors Reims : message clair, pas d'erreur technique.
- Survol d'une ligne du tableau = vente mise en évidence sur la carte.

US-09
- `k` à 2 dans `ml/params.json` → job `modele` rouge, tests verts.
- Pas d'image Docker construite si la barrière échoue.

## Sprints

| Sprint | Dates | Objectif | Engagé | Fait | Version |
|---|---|---|---|---|---|
| 1 | 4 → 10 déc. | Modèle évalué en ligne de commande | 15 | 12 | v0.1.0 |
| 2 | 11 → 17 déc. | Estimation dans le navigateur | 14 | 9 | v0.2.0 |
| 3 | 18 → 24 déc. | CI + barrière sur chaque PR | 13 | 13 | v1.0.0 |
| 4 | 25 déc. → 3 janv. | Docker/GHCR, soutenance | 8 | 8 | v2.0.0 |

Vélocité moyenne : 11 points par sprint.

Points restants en fin de sprint : 42 → 30 → 21 → 8 → 0.

## Organisation

- Planning le vendredi, point de 10 min lundi/mercredi/vendredi (Discord), revue + rétro le jeudi.
- Pendant les vacances : message dans `#daily` au lieu de l'appel.
- Board GitHub Projects : Todo / In Progress / In Review / Done, champs Sprint et Points.

Une story est terminée quand :
- sa PR vers `develop` est relue par quelqu'un d'autre et la CI est verte ;
- si elle touche au modèle : le résultat du job `modele` est dans la PR, et tout changement de `reference.json` est justifié.

## Rétrospectives

### Sprint 1

- \+ `uv` : même environnement sur les 5 machines dès le premier jour.
- \+ Le fichier DVF par commune suffit, pas besoin du fichier national.
- − US-04 pas finie : premier score à 6 %, trop beau. Les ventes de test servaient aussi de comparables.
- − Les ventes de plusieurs lots (appartement + cave, deux appartements) faussaient le prix au m². Filtre plus long que prévu.
- → On regarde les données à la main avant de fermer une story data.
- → Les stories à 5 points sont découpées en sous-tâches.

### Sprint 2

- \+ Format de réponse de l'API fixé au planning : le front a avancé avec des fausses réponses.
- \+ Couverture à 91 %.
- − US-06 reportée : l'autocomplétion appelait l'API Adresse à chaque touche et se faisait bloquer.
- − Partiels : deux personnes presque absentes en fin de semaine, pas prévu au planning.
- → Chacun annonce ses indisponibilités au planning.
- → Une PR sans relecteur depuis 24 h est signalée au point.

### Sprint 3

- \+ Tout l'engagement tenu (moins de points pris à cause des vacances).
- \+ La barrière a bloqué une vraie PR : changer `echelle_km` faisait passer l'erreur de 14,0 % à 15,1 %.
- \+ Délai de 250 ms sur l'autocomplétion, plus de blocage.
- − La CI retéléchargeait DVF à chaque run (2 min). Le jeu nettoyé est maintenant versionné dans `backend/dataset/`.

### Sprint 4

- \+ Trivy a trouvé 2 failles hautes dans des dépendances de dev présentes dans l'image. Build en deux étapes avec `uv sync --no-dev` : failles supprimées, image ~40 % plus légère.
- \+ v2.0.0 taguée le 2 janvier, un jour pour répéter.
- − Premier push GHCR en échec : il manquait `packages: write`.
- − Vidéo tournée deux fois, la première sur une version d'avant le correctif Trivy.

### Bilan

- Il aurait fallu une CI minimale dès le sprint 1 : des bugs du sprint 2 auraient été vus plus tôt.
- Les deux règles les plus utiles : regarder les données à la main, annoncer ses indisponibilités au planning.
