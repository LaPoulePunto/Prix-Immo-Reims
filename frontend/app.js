"use strict";

const REIMS = [49.2535, 4.034];
const GEOCODAGE = "https://data.geopf.fr/geocodage/search";

const euros = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const nombre = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
// en UTC sinon le mois peut changer
const moisAnnee = new Intl.DateTimeFormat("fr-FR", { month: "short", year: "numeric", timeZone: "UTC" });
const $ = (id) => document.getElementById(id);

let position = null;
let carte = null;
let repere = null;
let couche = null;

function initCarte() {
  if (!window.L) {
    $("carte").textContent = "Carte indisponible hors connexion. La recherche par adresse reste utilisable.";
    return;
  }
  carte = L.map("carte").setView(REIMS, 13);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "© OpenStreetMap",
  }).addTo(carte);
  couche = L.layerGroup().addTo(carte);
  carte.on("click", (e) => {
    const { lat, lng } = e.latlng;
    choisirPosition(lat, lng, `Point sur la carte (${lat.toFixed(4)}, ${lng.toFixed(4)})`);
  });
}

function choisirPosition(lat, lon, libelle) {
  position = { lat, lon };
  $("adresse").value = libelle;
  $("estimer").disabled = false;
  if (!carte) return;
  if (repere) {
    repere.setLatLng([lat, lon]);
  } else {
    repere = L.circleMarker([lat, lon], {
      radius: 8, color: "#1c1b19", weight: 3, fillColor: "#fffdf9", fillOpacity: 1,
    }).addTo(carte);
  }
  carte.panTo([lat, lon]);
}

let minuterie = null;
let requete = null;
let selection = -1;

$("adresse").addEventListener("input", () => {
  position = null;
  $("estimer").disabled = true;
  clearTimeout(minuterie);
  const q = $("adresse").value.trim();
  if (q.length < 3) return cacherSuggestions();
  minuterie = setTimeout(() => chercherAdresse(q), 250);
});

$("adresse").addEventListener("keydown", (ev) => {
  const items = [...$("suggestions").children];
  if ($("suggestions").hidden || items.length === 0) return;
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
    ev.preventDefault();
    selection = (selection + (ev.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
    items.forEach((li, i) => li.setAttribute("aria-selected", String(i === selection)));
  } else if (ev.key === "Enter" && selection >= 0) {
    ev.preventDefault();
    items[selection].dispatchEvent(new Event("mousedown"));
  } else if (ev.key === "Escape") {
    cacherSuggestions();
  }
});

$("adresse").addEventListener("blur", cacherSuggestions);

async function chercherAdresse(q) {
  requete?.abort();
  requete = new AbortController();
  const params = new URLSearchParams({ q, citycode: "51454", limit: "5", autocomplete: "1" });
  try {
    const reponse = await fetch(`${GEOCODAGE}?${params}`, { signal: requete.signal });
    const donnees = await reponse.json();
    afficherSuggestions(donnees.features || []);
  } catch (e) {
    if (e.name !== "AbortError") cacherSuggestions();
  }
}

function afficherSuggestions(resultats) {
  const liste = $("suggestions");
  liste.replaceChildren();
  selection = -1;
  for (const r of resultats) {
    const li = document.createElement("li");
    li.textContent = r.properties.label;
    li.setAttribute("role", "option");
    li.addEventListener("mousedown", (ev) => {
      ev.preventDefault();
      const [lon, lat] = r.geometry.coordinates;
      choisirPosition(lat, lon, r.properties.label);
      cacherSuggestions();
    });
    liste.append(li);
  }
  liste.hidden = resultats.length === 0;
}

function cacherSuggestions() {
  $("suggestions").hidden = true;
  selection = -1;
}

$("formulaire").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (!position) return;
  const demande = {
    type: document.querySelector('input[name="type"]:checked').value,
    surface: Number($("surface").value),
    pieces: Number($("pieces").value),
    ...position,
  };
  $("estimer").disabled = true;
  $("estimer").textContent = "Calcul…";
  try {
    const reponse = await fetch("/api/estimation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(demande),
    });
    const donnees = await reponse.json();
    if (!reponse.ok) throw new Error(messageErreur(reponse.status, donnees));
    afficherResultat(donnees);
    $("erreur").hidden = true;
  } catch (e) {
    $("erreur").textContent = e instanceof TypeError ? "Le service ne répond pas." : e.message;
    $("erreur").hidden = false;
  } finally {
    $("estimer").disabled = !position;
    $("estimer").textContent = "Estimer";
  }
});

function messageErreur(statut, donnees) {
  if (statut === 422) {
    const champ = donnees.detail?.[0]?.loc?.at(-1);
    if (champ === "lat" || champ === "lon") {
      return "Cette adresse est hors de Reims : le modèle ne connaît que les ventes de la commune.";
    }
    return "Vérifiez la surface (9 à 400 m²) et le nombre de pièces (1 à 15).";
  }
  if (statut === 503) return "Le service n'a pas encore de modèle chargé.";
  return "Erreur inattendue du service.";
}

function trimestreLisible(code) {
  const [annee, t] = code.split("-T");
  return `${t === "1" ? "1er" : `${t}e`} trimestre ${annee}`;
}

function distanceLisible(metres) {
  if (metres < 1000) return `${Math.round(metres / 10) * 10} m`;
  return `${(metres / 1000).toFixed(1).replace(".", ",")} km`;
}

function phraseFiabilite(d) {
  const distance = distanceLisible(d.distance_mediane_m);
  if (d.fiabilite === "bonne") {
    return `Fiabilité bonne : ${d.comparables.length} ventes similaires à ${distance} en médiane, à des prix proches.`;
  }
  if (d.fiabilite === "moyenne") {
    return `Fiabilité moyenne : les ventes similaires sont à ${distance} en médiane, ou leurs prix sont dispersés.`;
  }
  return `Fiabilité faible : peu de ventes similaires à moins d'un kilomètre (médiane ${distance}). À prendre comme un ordre de grandeur.`;
}

function afficherResultat(d) {
  $("prix").textContent = euros.format(d.prix);
  $("fourchette").textContent = `entre ${euros.format(d.prix_bas)} et ${euros.format(d.prix_haut)}`;
  $("prix-m2").textContent = `${nombre.format(d.prix_m2)} €/m², prix du ${trimestreLisible(d.date_reference)}`;
  $("fiabilite").className = `fiabilite ${d.fiabilite}`;
  $("fiabilite").textContent = phraseFiabilite(d);
  $("resultat").hidden = false;
  afficherComparables(d.comparables);
}

function afficherComparables(comparables) {
  const corps = $("lignes");
  corps.replaceChildren();
  couche?.clearLayers();
  const points = [];

  comparables.forEach((c) => {
    const tr = document.createElement("tr");
    const cellules = [
      moisAnnee.format(new Date(c.date)),
      c.voie || "—",
      `${nombre.format(c.surface)} m²`,
      String(c.pieces),
      euros.format(c.prix),
      euros.format(c.prix_m2_actualise),
      distanceLisible(c.distance_m),
    ];
    for (const texte of cellules) {
      const td = document.createElement("td");
      td.textContent = texte;
      tr.append(td);
    }
    corps.append(tr);

    if (!carte) return;
    const marqueur = L.circleMarker([c.lat, c.lon], {
      radius: 6, color: "#8c2f1b", weight: 2, fillColor: "#8c2f1b", fillOpacity: 0.35,
    })
      .bindTooltip(`${c.voie || "Adresse inconnue"} · ${nombre.format(c.surface)} m² · ${euros.format(c.prix)}`)
      .addTo(couche);
    points.push([c.lat, c.lon]);

    const activer = (actif) => {
      tr.classList.toggle("actif", actif);
      marqueur.setStyle({ fillOpacity: actif ? 0.9 : 0.35 });
    };
    tr.addEventListener("mouseenter", () => activer(true));
    tr.addEventListener("mouseleave", () => activer(false));
    marqueur.on("mouseover", () => activer(true));
    marqueur.on("mouseout", () => activer(false));
  });

  $("ventes").hidden = false;
  if (carte && position) {
    carte.invalidateSize();
    carte.fitBounds([...points, [position.lat, position.lon]], { padding: [40, 40], maxZoom: 16 });
  }
}

async function chargerContexte() {
  try {
    const modele = await fetch("/api/modele").then((r) => r.json());
    const erreur = (modele.evaluation.modele.mdape * 100).toFixed(1).replace(".", ",");
    $("modele").textContent =
      `${nombre.format(modele.ventes)} ventes ${modele.periode[0].slice(0, 4)}–${modele.periode[1].slice(0, 4)} · ` +
      `erreur médiane ${erreur} % · modèle ${modele.version}`;
  } catch {
    $("modele").textContent = "Service indisponible";
  }
}

initCarte();
chargerContexte();
