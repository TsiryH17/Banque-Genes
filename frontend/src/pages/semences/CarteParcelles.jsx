/* Carte des parcelles.
 *
 * La version précédente dessinait tout en SVG dans un cadre fixe. Elle avait
 * un défaut mesurable : à l'échelle de l'île, un pixel valait 760 m, et une
 * parcelle de 18 ha — 420 m de côté — occupait un demi-pixel. Le contour
 * relevé au GPS était dans la base, dessiné par le code, et invisible. Or
 * c'est précisément à cette échelle-là que se juge la question posée au
 * départ : cultive-t-on là où c'est déclaré ?
 *
 * D'où Leaflet, qui apporte le zoom, le déplacement et les tuiles. La
 * bibliothèque est embarquée dans le paquet : seules les tuiles demandent le
 * réseau. Sans réseau, les limites du BD100 restent tracées et la carte garde
 * son sens — c'est pour cela que le découpage est en base et non en ligne.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { hectares, metresParPixel, surfaceHa } from "./geometrie.js";
import * as Icone from "../../composants/Icones.jsx";

/* Fonds de carte. L'imagerie sert à voir le sol — un champ, une forêt, un
   village — ce qu'aucune limite administrative ne dit. Le plan sert à se
   repérer par les routes et les villages nommés. */
const FONDS = {
  satellite: {
    libelle: "Satellite",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: "Imagerie Esri, Maxar, Earthstar Geographics",
    zoomMax: 18,
  },
  plan: {
    libelle: "Plan",
    url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution: "OpenStreetMap",
    zoomMax: 19,
  },
  aucun: { libelle: "Aucun", url: null, attribution: "", zoomMax: 18 },
};

/* En dessous de ce zoom, les parcelles trop proches à l'écran sont regroupées :
   à cinquante parcelles, cinquante étiquettes se recouvrent et la carte ne
   dit plus rien. Au-delà, chaque parcelle reprend sa place. */
const ZOOM_REGROUPEMENT = 9;

const COULEURS = {
  menthe: "#4ade9f",
  corail: "#ff6b5e",
  ambre: "#f4b942",
  clair: "#e8eee9",
};

/* Lecture « disponibilité » : où peut-on semer maintenant ? */
const DISPO = {
  LIBRE: { couleur: "#4ade9f", libelle: "libre" },
  RESERVEE: { couleur: "#f4b942", libelle: "libre, réservée plus tard" },
  OCCUPEE: { couleur: "#8f9bff", libelle: "occupée par un rang" },
  INDISPONIBLE: { couleur: "#6e7f74", libelle: "en repos, litige ou abandonnée" },
};
const codeDispo = (parcelle) => parcelle.disponibilite?.code || "LIBRE";

function teinte(parcelle) {
  /* Deux motifs de méfiance, une seule couleur : un relevé tombé ailleurs,
     ou des coordonnées qui contredisent la commune cochée. Les distinguer
     obligerait à retenir un code ; la fiche dit lequel des deux. */
  return (parcelle.hors_parcelle > 0 || parcelle.coherente_avec_zone === false)
    ? COULEURS.corail : COULEURS.menthe;
}

function pastille(couleur, texte) {
  return L.divIcon({
    className: "carte-pastille",
    html: `<span style="--teinte:${couleur}">${texte || ""}</span>`,
    iconSize: texte ? [30, 30] : [16, 16],
    iconAnchor: texte ? [15, 15] : [8, 8],
  });
}

/* Une distance se lit en mètres sous le kilomètre, en kilomètres au-delà :
   « 6 033 m » demande de compter les chiffres, « 6,0 km » se lit d'un coup. */
function distance(metres) {
  const m = Number(metres);
  if (!Number.isFinite(m)) return "";
  return m < 1000 ? `${Math.round(m).toLocaleString("fr-FR")} m`
    : `${(m / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} km`;
}

function echapper(texte) {
  return String(texte ?? "").replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

/* Ce qui ne va pas sur une parcelle, en quelques mots : c'est le texte de
   l'annotation posée à côté de son repère. */
function motifs(parcelle, releves) {
  const raisons = [];
  const egares = releves.filter((r) => r.hors_parcelle && r.parcelle === parcelle.id);
  if (egares.length) {
    const pire = Math.max(...egares.map((r) => Number(r.distance_parcelle_m) || 0));
    raisons.push(`relevé à ${distance(pire)}`);
  } else if (parcelle.hors_parcelle > 0) {
    raisons.push(`${parcelle.hors_parcelle} relevé${parcelle.hors_parcelle > 1 ? "s" : ""} hors parcelle`);
  }
  if (parcelle.coherente_avec_zone === false) raisons.push("hors de sa zone déclarée");
  return raisons;
}

/* Titre, lignes neutres, puis — en corail — ce qui ne va pas. */
function annotation(titre, neutres = [], problemes = [], dispo = null) {
  return `<strong>${echapper(titre)}</strong>`
    + neutres.map((l) => `<span>${echapper(l)}</span>`).join("")
    + problemes.map((l) => `<span class="motif">${echapper(l)}</span>`).join("")
    + (dispo ? `<span class="dispo" style="color:${DISPO[dispo.code]?.couleur}">${echapper(dispo.libelle)}</span>` : "");
}

/* Le milieu approximatif d'une zone, pour y accrocher une étiquette. */
function centreZone(anneaux) {
  const anneau = [...(anneaux || [])].sort((a, b) => b.length - a.length)[0];
  if (!anneau?.length) return null;
  const somme = anneau.reduce((t, [la, lo]) => [t[0] + Number(la), t[1] + Number(lo)], [0, 0]);
  return [somme[0] / anneau.length, somme[1] / anneau.length];
}

function enDate(valeur) {
  return new Date(valeur).toISOString().slice(0, 10);
}

function jolieDate(valeur) {
  return new Date(valeur).toLocaleDateString("fr-FR",
    { day: "numeric", month: "long", year: "numeric" });
}

export default function CarteParcelles({ parcelles = [], releves = [], zones = [],
                                         hauteur = 520, peutTracer = false,
                                         tracerPour = null, onTrace, onTraceAnnule }) {
  const conteneur = useRef(null);
  const carte = useRef(null);
  const coucheFond = useRef(null);
  const coucheLimites = useRef(null);
  const coucheContenu = useRef(null);
  const coucheNoms = useRef(null);
  const [boiteLegende, setBoiteLegende] = useState(null);
  const [legendeOuverte, setLegendeOuverte] = useState(true);

  const [fond, setFond] = useState("satellite");
  const [fondMuet, setFondMuet] = useState(false);
  const [zoom, setZoom] = useState(6);
  const [molette, setMolette] = useState(false);
  /* Deux lectures de la même carte : les contrôles (où y a-t-il un
     problème ?) et la disponibilité (où peut-on semer ?). Les mélanger
     ferait porter deux sens à une même couleur. */
  const [lecture, setLecture] = useState("controle");

  /* Tracé d'un terrain. L'état vit dans une référence, lue par les
     gestionnaires d'événements de Leaflet installés une seule fois, et est
     recopié dans un état React pour redessiner la barre d'outils. */
  const coucheTrace = useRef(null);
  const traceRef = useRef(null);
  const [trace, setTraceEtat] = useState(null);   // { cible, points }
  const majTrace = (suite) => { traceRef.current = suite; setTraceEtat(suite); };

  const situees = useMemo(
    () => parcelles.filter((p) => p.latitude != null && p.longitude != null),
    [parcelles]);

  /* Curseur de temps. Une position isolée dit peu ; c'est le rythme des
     passages qui trahit la parcelle jamais visitée, ou toujours relevée au
     même endroit. Les dates distinctes servent de graduation — un curseur
     en jours resterait immobile sur les longues périodes sans visite. */
  const dates = useMemo(() => {
    const vues = [...new Set(releves.filter((r) => r.latitude != null)
      .map((r) => enDate(r.date)))];
    return vues.sort();
  }, [releves]);
  const [borne, setBorne] = useState(null);
  useEffect(() => { setBorne(dates.length ? dates.length - 1 : null); }, [dates.length]);

  const relevesVus = useMemo(() => {
    if (borne == null || !dates.length) return [];
    const limite = dates[borne];
    return releves.filter((r) => r.latitude != null && enDate(r.date) <= limite);
  }, [releves, dates, borne]);

  /* -- Création de la carte, une seule fois -------------------------------- */
  useEffect(() => {
    if (carte.current || !conteneur.current) return;
    const instance = L.map(conteneur.current, {
      zoomControl: true,
      scrollWheelZoom: false,  // activé au clic : sinon la page ne défile plus
      attributionControl: true,
      /* Rendu SVG et non canvas : une cinquantaine de polygones pour tout le
         découpage régional, là où le canvas ne paie qu'à partir de milliers
         d'objets. En échange, les tracés restent inspectables et stylables. */
      preferCanvas: false,
    }).setView([-18.9, 47.5], 6);

    L.control.scale({ imperial: false, position: "bottomleft" }).addTo(instance);
    coucheLimites.current = L.layerGroup().addTo(instance);
    coucheNoms.current = L.layerGroup().addTo(instance);
    coucheContenu.current = L.layerGroup().addTo(instance);
    coucheTrace.current = L.layerGroup().addTo(instance);

    instance.on("click", (evenement) => {
      const encours = traceRef.current;
      if (!encours) return;
      // Un double-clic envoie aussi deux clics : le second, au même endroit,
      // ne doit pas créer un sommet en double.
      const dernier = encours.points[encours.points.length - 1];
      if (dernier && instance.latLngToContainerPoint(dernier)
            .distanceTo(evenement.containerPoint) < 5) return;
      /* À plus de 20 m par pixel, un clic ne suit plus une haie mais un
         paysage : un essai a donné 387 000 ha pour un « champ ». Le coin
         est refusé, et la barre dit pourquoi. */
      if (metresParPixel(instance.getZoom(), evenement.latlng.lat) > 20) {
        majTrace({ ...encours, refus: Date.now() });
        return;
      }
      majTrace({ ...encours, refus: null, points: [...encours.points,
        [Number(evenement.latlng.lat.toFixed(7)), Number(evenement.latlng.lng.toFixed(7))]] });
    });
    instance.on("dblclick", () => {
      if (traceRef.current) actionsTrace.current.terminer();
    });

    /* La légende vit sur la carte, dans un contrôle Leaflet, et non plus en
       dessous : on la lit en regardant ce qu'elle explique. Son contenu est
       rendu par React dans la boîte que Leaflet lui donne. */
    const Legende = L.Control.extend({
      onAdd() {
        const boite = L.DomUtil.create("div", "carte-legende-boite");
        L.DomEvent.disableClickPropagation(boite);
        L.DomEvent.disableScrollPropagation(boite);
        return boite;
      },
    });
    const controle = new Legende({ position: "topright" });
    controle.addTo(instance);
    setBoiteLegende(controle.getContainer());
    // Sur un écran étroit, la légende ouverte couvrirait la moitié de la carte.
    if (conteneur.current.clientWidth < 640) setLegendeOuverte(false);
    instance.on("zoomend", () => setZoom(instance.getZoom()));
    instance.on("click", () => {
      if (!instance.scrollWheelZoom.enabled()) {
        instance.scrollWheelZoom.enable();
        setMolette(true);
      }
    });
    carte.current = instance;
    setZoom(instance.getZoom());

    const observateur = new ResizeObserver(() => instance.invalidateSize());
    observateur.observe(conteneur.current);
    return () => {
      observateur.disconnect(); instance.remove(); carte.current = null;
      /* En mode strict, React monte la carte deux fois de suite en
         développement. Un tracé lancé sur la première carte, aussitôt
         détruite, restait « en cours » sans jamais toucher la seconde : on
         repart de zéro, et la demande sera rejouée sur la nouvelle carte. */
      traceRef.current = null;
      demandeTraitee.current = null;
    };
  }, []);

  /* -- Fond de carte ------------------------------------------------------- */
  useEffect(() => {
    const instance = carte.current;
    if (!instance) return;
    if (coucheFond.current) { instance.removeLayer(coucheFond.current); coucheFond.current = null; }
    setFondMuet(false);
    const choix = FONDS[fond];
    if (!choix.url) return;

    let echecs = 0;
    const couche = L.tileLayer(choix.url, {
      attribution: choix.attribution, maxZoom: choix.zoomMax, crossOrigin: true,
    });
    /* Sans réseau, les tuiles échouent une à une et la carte resterait grise
       sans explication. Au troisième échec on retire le fond et on le dit :
       les limites du BD100 suffisent à travailler, à condition de savoir
       qu'il manque quelque chose. */
    couche.on("tileerror", () => {
      echecs += 1;
      if (echecs >= 3 && coucheFond.current) {
        instance.removeLayer(coucheFond.current);
        coucheFond.current = null;
        setFondMuet(true);
      }
    });
    couche.addTo(instance);
    couche.bringToBack();
    coucheFond.current = couche;
  }, [fond]);

  /* -- Limites administratives du BD100 ------------------------------------ */
  useEffect(() => {
    const groupe = coucheLimites.current;
    if (!groupe) return;
    groupe.clearLayers();
    zones.forEach((zone) => {
      (zone.anneaux || []).forEach((anneau) => {
        L.polygon(anneau, {
          color: fond === "satellite" ? COULEURS.clair : "#8aa08f",
          weight: 1, opacity: 0.55, dashArray: "4 4", fill: false,
          interactive: false,
        }).addTo(groupe);
      });
    });
  }, [zones, fond]);

  /* -- Tracé d'un terrain ---------------------------------------------------
     On pose les coins du champ un par un, à l'œil, sur l'imagerie satellite.
     Chaque coin se déplace ensuite à la souris ; la surface se calcule à
     chaque geste. Le premier coin, ou un double-clic, ferme le tracé. */
  const actionsTrace = useRef({});
  actionsTrace.current = {
    commencer(cible = null) {
      const instance = carte.current;
      if (!instance) return;
      if (fond === "aucun") setFond("satellite");
      setLecture("controle");
      instance.scrollWheelZoom.enable();
      setMolette(true);
      instance.doubleClickZoom.disable();
      conteneur.current.classList.add("en-trace");
      majTrace({ cible, points: [] });
      // Le cadrage d'ouverture ne doit plus déplacer la vue une fois le
      // tracé commencé : il ramenait la carte sur l'île entière.
      cadre.current = true;
      /* Positionnement direct, sans animation : lancée au moment où la
         carte vient d'apparaître, l'animation était interrompue par le
         redimensionnement du cadre et s'arrêtait à mi-zoom. */
      instance.invalidateSize();
      if (cible?.latitude != null) {
        instance.setView([cible.latitude, cible.longitude], 17, { animate: false });
      } else if (instance.getZoom() < 13) {
        const depart = situees.length ? cadreParcelles().getCenter() : instance.getCenter();
        instance.setView(depart, 13, { animate: false });
      }
      setZoom(instance.getZoom());
    },
    retirer() {
      const encours = traceRef.current;
      if (encours?.points.length) majTrace({ ...encours, points: encours.points.slice(0, -1) });
    },
    abandonner() {
      const encours = traceRef.current;
      majTrace(null);
      carte.current?.doubleClickZoom.enable();
      conteneur.current?.classList.remove("en-trace");
      onTraceAnnule?.(encours?.cible || null);
    },
    terminer() {
      const encours = traceRef.current;
      if (!encours || encours.points.length < 3) return;
      majTrace(null);
      carte.current?.doubleClickZoom.enable();
      conteneur.current?.classList.remove("en-trace");
      onTrace?.({ contour: encours.points, cible: encours.cible,
                  surface_ha: surfaceHa(encours.points) });
    },
  };

  // Échap abandonne, Retour arrière retire le dernier coin.
  useEffect(() => {
    if (!trace) return undefined;
    const clavier = (evenement) => {
      if (["INPUT", "SELECT", "TEXTAREA"].includes(evenement.target.tagName)) return;
      if (evenement.key === "Escape") actionsTrace.current.abandonner();
      if (evenement.key === "Backspace") { evenement.preventDefault(); actionsTrace.current.retirer(); }
      if (evenement.key === "Enter") actionsTrace.current.terminer();
    };
    document.addEventListener("keydown", clavier);
    return () => document.removeEventListener("keydown", clavier);
  }, [Boolean(trace)]);

  // Démarrage demandé de l'extérieur : « tracer le contour de P-004 ».
  const demandeTraitee = useRef(null);
  useEffect(() => {
    if (!tracerPour || !carte.current || traceRef.current) return;
    if (demandeTraitee.current === tracerPour) return;
    demandeTraitee.current = tracerPour;
    actionsTrace.current.commencer(tracerPour.cible ?? null);
  }, [tracerPour, situees.length]);

  useEffect(() => {
    const groupe = coucheTrace.current;
    if (!groupe) return;
    groupe.clearLayers();
    if (!trace) return;
    const { points } = trace;
    if (points.length >= 3) {
      L.polygon(points, { color: "#ffffff", weight: 2.5, dashArray: "6 4",
                          fillColor: COULEURS.ambre, fillOpacity: 0.25,
                          interactive: false }).addTo(groupe);
    } else if (points.length === 2) {
      L.polyline(points, { color: "#ffffff", weight: 2.5, dashArray: "6 4",
                           interactive: false }).addTo(groupe);
    }
    points.forEach((point, index) => {
      const premier = index === 0 && points.length >= 3;
      L.marker(point, {
        draggable: true, autoPan: true,
        icon: L.divIcon({ className: `trace-sommet${premier ? " premier" : ""}`,
                          iconSize: premier ? [18, 18] : [14, 14],
                          iconAnchor: premier ? [9, 9] : [7, 7] }),
        title: premier ? "Cliquer pour fermer le tracé" : `Coin ${index + 1} — glisser pour déplacer`,
      })
        .on("dragend", (evenement) => {
          const { lat, lng } = evenement.target.getLatLng();
          const encours = traceRef.current;
          if (!encours) return;
          const suite = [...encours.points];
          suite[index] = [Number(lat.toFixed(7)), Number(lng.toFixed(7))];
          majTrace({ ...encours, points: suite });
        })
        .on("click", () => { if (premier) actionsTrace.current.terminer(); })
        .addTo(groupe);
    });
  }, [trace]);

  /* -- Noms des régions ----------------------------------------------------
     Posés au centre de chaque région tant qu'on regarde l'île entière ou une
     province ; au-delà, ils tomberaient au milieu des champs et masqueraient
     ce qu'on est venu voir. */
  useEffect(() => {
    const groupe = coucheNoms.current;
    if (!groupe) return;
    groupe.clearLayers();
    // En dessous du zoom 6, l'île tient en quelques centaines de pixels et
    // vingt-deux noms s'y entasseraient en une tache illisible.
    if (zoom > 9 || zoom < 6) return;
    zones.forEach((zone) => {
      if (zone.latitude == null || zone.longitude == null) return;
      L.tooltip({ permanent: true, direction: "center", interactive: false,
                  className: "carte-region" })
        .setLatLng([zone.latitude, zone.longitude])
        .setContent(echapper(zone.nom))
        .addTo(groupe);
    });
  }, [zones, zoom]);

  /* -- Parcelles, contours, relevés ---------------------------------------- */
  useEffect(() => {
    const instance = carte.current;
    const groupe = coucheContenu.current;
    if (!instance || !groupe) return;
    groupe.clearLayers();
    const enDispo = lecture === "dispo";
    const couleurDe = (parcelle) => (enDispo
      ? DISPO[codeDispo(parcelle)].couleur : teinte(parcelle));
    const raisonsDe = (parcelle) => (enDispo ? [] : motifs(parcelle, relevesVus));
    const dispoDe = (parcelle) => (enDispo
      ? { code: codeDispo(parcelle),
          libelle: `${hectares(parcelle.surface_ha)} · ${parcelle.disponibilite?.libelle || "libre"}` }
      : null);

    /* Zoomer sur une parcelle : son contour s'il a été relevé au tour du
       champ, sinon le point avec de la marge pour voir le voisinage. */
    const cadrerSur = (parcelle) => {
      if (traceRef.current) return;
      const releve = parcelle.contour?.length >= 3;
      instance.flyToBounds(
        L.latLngBounds(releve ? parcelle.contour
                              : [[parcelle.latitude, parcelle.longitude]])
          .pad(releve ? 0.5 : 8),
        { duration: 0.7, maxZoom: releve ? 17 : 15, ...margesCadre() });
    };

    /* Une parcelle dont les coordonnées contredisent sa commune : un trait
       relie son repère à la commune qu'elle déclare, avec l'écart. Sans lui,
       « hors de sa zone déclarée » ne disait pas où était cette zone —
       à 6 km, ou à 300. */
    /* Côté de l'étiquette : à droite du repère en règle générale, à gauche
       quand le repère est près du bord droit — sinon elle sort du cadre,
       ce qui arrive vite sur un téléphone. */
    const cote = (position, ecart = 10) => {
      const x = instance.latLngToContainerPoint(position).x;
      return x > instance.getSize().x - 190
        ? { direction: "left", offset: [-ecart, 0] }
        : { direction: "right", offset: [ecart, 0] };
    };

    const tracerContradiction = (parcelle) => {
      if (enDispo || parcelle.coherente_avec_zone !== false || !parcelle.zone?.anneaux) return;
      const centre = centreZone(parcelle.zone.anneaux);
      if (!centre) return;
      const depart = [parcelle.latitude, parcelle.longitude];
      const ecart = instance.distance(depart, centre);
      L.polyline([depart, centre], {
        color: COULEURS.corail, weight: 1.6, dashArray: "2 6", opacity: 0.95,
        interactive: false,
      }).addTo(groupe);
      L.circleMarker(centre, {
        radius: 7, color: COULEURS.corail, weight: 2, fill: false, interactive: false,
      })
        .bindTooltip(annotation(`Zone déclarée par ${parcelle.code}`, [parcelle.zone.nom],
                                [`à ${distance(ecart)} de son repère`]), {
          // Les étiquettes des parcelles s'écrivent à droite de leur repère.
          // Si une parcelle est tout près du cercle, l'étiquette de la zone
          // part à gauche ; sinon au-dessus.
          permanent: true, interactive: false,
          ...(!situees.some((p) => instance.latLngToLayerPoint([p.latitude, p.longitude])
                .distanceTo(instance.latLngToLayerPoint(centre)) < 90)
            ? { direction: "top", offset: [0, -12] }
            // Une parcelle tout près : à gauche s'il y a la place, sinon dessous.
            : instance.latLngToContainerPoint(centre).x > 200
              ? { direction: "left", offset: [-12, 0] }
              : { direction: "bottom", offset: [0, 12] }),
          className: "carte-annotation alerte",
        })
        .addTo(groupe);
    };

    if (zoom < ZOOM_REGROUPEMENT && situees.length > 1) {
      regrouperParProximite(situees, instance).forEach((amas) => {
        /* Une parcelle seule n'est pas un amas : l'afficher comme tel
           donnerait un repère qui annonce « 1 » et dont le cadrage, calculé
           sur un point unique, ne zoomerait nulle part. */
        if (amas.parcelles.length === 1) {
          const parcelle = amas.parcelles[0];
          const raisons = raisonsDe(parcelle);
          L.marker([parcelle.latitude, parcelle.longitude], {
            icon: pastille(couleurDe(parcelle)),
            title: `${parcelle.code} — ${parcelle.nom}`,
          })
            .bindTooltip(annotation(parcelle.code, [], raisons, dispoDe(parcelle)), {
              permanent: true, interactive: false,
              ...cote([parcelle.latitude, parcelle.longitude]),
              className: `carte-annotation${raisons.length ? " alerte" : ""}`,
            })
            .on("click", () => cadrerSur(parcelle))
            .addTo(groupe);
          tracerContradiction(parcelle);
          return;
        }
        const libres = amas.parcelles.filter(
          (p) => ["LIBRE", "RESERVEE"].includes(codeDispo(p))).length;
        L.marker([amas.latitude, amas.longitude], {
          icon: pastille(enDispo ? (libres ? DISPO.LIBRE.couleur : DISPO.OCCUPEE.couleur)
                                 : amas.suspectes ? COULEURS.corail : COULEURS.menthe,
                         String(amas.parcelles.length)),
          title: `${amas.parcelles.length} parcelles regroupées : `
            + amas.parcelles.map((p) => p.code).join(", "),
        })
          .bindTooltip(annotation(
            amas.commune ? `${amas.commune} · ${amas.parcelles.length} parcelles`
                         : `${amas.parcelles.length} parcelles proches`,
            enDispo ? [`${libres} libre${libres > 1 ? "s" : ""} maintenant`] : [],
            enDispo ? [] : [
              ...(amas.suspectes ? [`dont ${amas.suspectes} à vérifier`] : []),
              // Le groupe ne doit pas cacher ce qui ne va pas : chaque
              // parcelle à vérifier y est nommée, avec sa raison.
              ...amas.parcelles
                .map((p) => [p.code, motifs(p, relevesVus)])
                .filter(([, raisons]) => raisons.length)
                .slice(0, 3)
                .map(([code, raisons]) => `${code} : ${raisons.join(", ")}`),
            ]), {
            permanent: true, interactive: false, ...cote([amas.latitude, amas.longitude], 16),
            className: `carte-annotation${!enDispo && amas.suspectes ? " alerte" : ""}`,
          })
          .on("click", () => instance.flyToBounds(
            L.latLngBounds(amas.parcelles.map((p) => [p.latitude, p.longitude]))
              .pad(0.2), { duration: 0.6, maxZoom: 14, ...margesCadre() }))
          .addTo(groupe);
      });
      return;
    }

    /* Zones déclarées : l'endroit où les parcelles sont censées se trouver.
       Dessinées une seule fois chacune — deux parcelles partagent souvent la
       même commune — et dans une teinte neutre. Les colorer selon la
       cohérence serait trompeur : la commune de P-001 virerait au rouge à
       cause de P-005, qui la déclare aussi. Le verdict appartient à la
       parcelle, pas à son contexte ; c'est son repère qui le porte. */
    if (zoom >= 11 && !enDispo) {
      const vues = new Set();
      situees.forEach((parcelle) => {
        if (!parcelle.zone?.anneaux || vues.has(parcelle.zone.id)) return;
        vues.add(parcelle.zone.id);
        parcelle.zone.anneaux.forEach((anneau) => {
          L.polygon(anneau, {
            color: "#8aa08f", weight: 1.2, opacity: 0.7,
            fillOpacity: 0.05, fillColor: "#8aa08f", interactive: false,
          }).addTo(groupe);
        });
      });
    }

    situees.forEach((parcelle) => {
      const couleur = couleurDe(parcelle);

      /* Tolérance admise autour du point déclaré : un écart ne se juge pas
         dans l'absolu, mais par rapport à ce rayon. */
      if (parcelle.rayon_tolerance_m && !enDispo) {
        L.circle([parcelle.latitude, parcelle.longitude], {
          radius: parcelle.rayon_tolerance_m, color: couleur, weight: 1,
          opacity: 0.5, dashArray: "3 4", fillOpacity: 0.05, interactive: false,
        }).addTo(groupe);
      }

      /* Contour relevé au tour du champ : invisible sur l'ancienne carte,
         c'est la raison d'être du zoom. */
      if (parcelle.contour?.length >= 3) {
        L.polygon(parcelle.contour, {
          color: enDispo ? couleur : COULEURS.menthe, weight: 2,
          fillOpacity: enDispo ? 0.32 : 0.18, interactive: false,
        }).addTo(groupe);
      }

      /* L'étiquette reste posée à côté du repère, à toutes les échelles :
         le code, le nom une fois qu'on est assez près pour qu'il tienne,
         et — en corail — ce qui ne va pas. Le reste (surface, commune) vient
         au survol de la liste ou dans la fiche. */
      const raisons = raisonsDe(parcelle);
      const neutres = zoom >= 11 ? [parcelle.nom] : [];
      /* Au ras du champ, l'étiquette accrochée au repère couvrirait le
         contour qu'on est venu regarder : elle se pose alors sur le bord
         est du champ, à l'extérieur. */
      const bordEst = zoom >= 14 && parcelle.contour?.length >= 3
        ? [parcelle.latitude, Math.max(...parcelle.contour.map((point) => Number(point[1])))]
        : null;
      const options = {
        permanent: situees.length <= 25, interactive: false,
        ...cote([parcelle.latitude, parcelle.longitude]),
        className: `carte-annotation${raisons.length ? " alerte" : ""}`,
      };
      const repere = L.marker([parcelle.latitude, parcelle.longitude], {
        icon: pastille(couleur), title: `${parcelle.code} — ${parcelle.nom}`,
      });
      if (bordEst) {
        L.tooltip({ ...options, permanent: true, ...cote(bordEst, 14) })
          .setLatLng(bordEst)
          .setContent(annotation(parcelle.code, neutres, raisons, dispoDe(parcelle)))
          .addTo(groupe);
      } else {
        repere.bindTooltip(annotation(parcelle.code, neutres, raisons, dispoDe(parcelle)), options);
      }
      repere
        .on("click", () => cadrerSur(parcelle))
        .addTo(groupe);
      tracerContradiction(parcelle);
    });

    /* Relevés retenus par le curseur de temps. Ceux tombés hors parcelle sont
       reliés à leur parcelle : c'est l'écart lui-même qu'il faut voir. */
    (enDispo ? [] : relevesVus).forEach((releve) => {
      const position = [Number(releve.latitude), Number(releve.longitude)];
      const egare = releve.hors_parcelle;
      L.circleMarker(position, {
        radius: egare ? 6 : 4,
        color: egare ? COULEURS.corail : COULEURS.ambre,
        fillColor: egare ? COULEURS.corail : COULEURS.ambre,
        fillOpacity: 0.85, weight: 1.5,
      })
        .bindTooltip(
          `${jolieDate(releve.date)}<br>${releve.parcelle_code || ""}`
          + (releve.agent_nom ? `<br>${releve.agent_nom}` : "")
          + (egare ? `<br><strong>${Number(releve.distance_parcelle_m)
            .toLocaleString("fr-FR")} m hors parcelle</strong>` : ""),
          { direction: "top" })
        .addTo(groupe);

      if (egare) {
        const parcelle = situees.find((p) => p.id === releve.parcelle);
        if (parcelle) {
          L.polyline([[parcelle.latitude, parcelle.longitude], position], {
            color: COULEURS.corail, weight: 1.5, dashArray: "5 4",
            opacity: 0.9, interactive: false,
          }).addTo(groupe);
          // L'écart s'écrit sur le trait lui-même, à mi-chemin.
          L.tooltip({ permanent: true, direction: "center", interactive: false,
                      className: "carte-annotation alerte carte-cote" })
            .setLatLng([(parcelle.latitude + position[0]) / 2,
                        (parcelle.longitude + position[1]) / 2])
            .setContent(echapper(distance(releve.distance_parcelle_m)))
            .addTo(groupe);
        }
      }
    });
  }, [situees, relevesVus, zoom, lecture]);

  /* -- Cadrage initial sur les parcelles ----------------------------------- */
  /* Le cadrage tient compte de la légende ouverte en haut à droite et des
     étiquettes posées à droite des repères : sans ces marges, l'étiquette de
     la parcelle la plus à l'est passait sous la légende. On inclut aussi les
     zones déclarées que contredisent les coordonnées, pour que le trait qui
     les relie tienne dans l'écran. */
  function cadreParcelles() {
    const points = situees.map((p) => [p.latitude, p.longitude]);
    situees.forEach((p) => {
      if (p.coherente_avec_zone === false) {
        const centre = centreZone(p.zone?.anneaux);
        if (centre) points.push(centre);
      }
    });
    return L.latLngBounds(points);
  }
  function margesCadre() {
    const largeur = conteneur.current?.clientWidth || 1000;
    // Sur téléphone, la légende est repliée : réserver sa largeur ferait de
    // l'île un timbre-poste.
    if (largeur < 640) return { paddingTopLeft: [20, 56], paddingBottomRight: [20, 20] };
    const legende = legendeOuverte ? 300 : 40;
    return { paddingTopLeft: [60, 50], paddingBottomRight: [legende + 150, 50] };
  }

  const cadre = useRef(false);
  useEffect(() => {
    const instance = carte.current;
    if (!instance || cadre.current || !situees.length) return;
    instance.fitBounds(cadreParcelles(), { maxZoom: 12, ...margesCadre() });
    cadre.current = true;
    setZoom(instance.getZoom());
  }, [situees]);

  const sansPosition = parcelles.length - situees.length;

  return (
    <div className="carte-terrain">
      <div className="carte-barre">
        <div className="carte-fonds" role="group" aria-label="Fond de carte">
          {Object.entries(FONDS).map(([cle, choix]) => (
            <button key={cle} type="button"
                    className={`carte-fond${fond === cle ? " actif" : ""}`}
                    aria-pressed={fond === cle}
                    onClick={() => setFond(cle)}>
              {choix.libelle}
            </button>
          ))}
        </div>
        <div className="carte-fonds" role="group" aria-label="Lecture de la carte">
          {[["controle", "Contrôles"], ["dispo", "Disponibilité"]].map(([cle, libelle]) => (
            <button key={cle} type="button" disabled={Boolean(trace)}
                    className={`carte-fond${lecture === cle ? " actif" : ""}`}
                    aria-pressed={lecture === cle} onClick={() => setLecture(cle)}>
              {libelle}
            </button>
          ))}
        </div>
        <span style={{ flex: 1 }} />
        {peutTracer && !trace && (
          <button type="button" className="bouton" style={{ height: 34, fontSize: 13 }}
                  onClick={() => actionsTrace.current.commencer(null)}>
            <Icone.Tracer size={16} /> Tracer un terrain
          </button>
        )}
        <button type="button" className="carte-recadrer"
                onClick={() => {
                  const instance = carte.current;
                  if (!instance || !situees.length) return;
                  instance.flyToBounds(cadreParcelles(),
                                       { maxZoom: 12, duration: 0.6, ...margesCadre() });
                }}>
          Tout voir
        </button>
      </div>

      {fondMuet && (
        <p className="carte-note">
          Fond de carte indisponible — pas de réseau, ou le service ne répond
          pas. Les limites du BD100 sont en base et restent tracées.
        </p>
      )}

      <div className="carte-cadre">
        <div ref={conteneur} className="carte-leaflet"
             style={{ height: `${hauteur}px` }} />
        {trace && (
          <BarreTrace trace={trace} zoom={zoom}
                      latitude={carte.current?.getCenter().lat ?? -19}
                      actions={actionsTrace.current} />
        )}
      </div>

      {!molette && (
        <p className="carte-aide">
          Cliquez sur la carte pour activer le zoom à la molette. Un clic sur
          une parcelle zoome sur son champ.
        </p>
      )}

      {dates.length > 1 && (
        <div className="carte-temps">
          <label htmlFor="carte-borne">Relevés jusqu'au</label>
          <input id="carte-borne" type="range" min="0" max={dates.length - 1}
                 value={borne ?? dates.length - 1}
                 onChange={(evenement) => setBorne(Number(evenement.target.value))} />
          <strong>{borne != null ? jolieDate(dates[borne]) : "—"}</strong>
          <span className="carte-temps-compte">
            {relevesVus.length} passage{relevesVus.length > 1 ? "s" : ""}
          </span>
        </div>
      )}

      {sansPosition > 0 && (
        <p className="carte-aide">
          {sansPosition} parcelle{sansPosition > 1 ? "s" : ""} sans coordonnées
          {sansPosition > 1 ? " ne figurent" : " ne figure"} pas sur la carte.
        </p>
      )}

      {boiteLegende && createPortal(
        <LegendeCarte ouverte={legendeOuverte} basculer={() => setLegendeOuverte((v) => !v)}
                      zoom={zoom} regroupe={zoom < ZOOM_REGROUPEMENT && situees.length > 1}
                      total={situees.length} lecture={lecture}
                      parDispo={situees.reduce((compte, p) => ({
                        ...compte, [codeDispo(p)]: (compte[codeDispo(p)] || 0) + 1 }), {})}
                      aVerifier={situees.filter((p) => teinte(p) === COULEURS.corail).length}
                      passages={relevesVus.length}
                      egares={relevesVus.filter((r) => r.hors_parcelle).length}
                      contradictions={situees.filter((p) => p.coherente_avec_zone === false).length} />,
        boiteLegende,
      )}
    </div>
  );
}

/* La barre du tracé, posée au bas de la carte : où on en est, ce que ça
   mesure, et les trois gestes possibles. */
function BarreTrace({ trace, zoom, latitude, actions }) {
  const n = trace.points.length;
  const surface = surfaceHa(trace.points);
  const pixel = metresParPixel(zoom, latitude);
  return (
    <div className="trace-barre" role="region" aria-label="Tracé en cours">
      <div className="trace-barre-texte">
        <strong>{trace.cible ? `Contour de ${trace.cible.code}` : "Nouveau terrain"}</strong>
        <span>
          {n === 0 ? "Cliquez sur la carte pour poser le premier coin du terrain."
            : n < 3 ? `${n} coin${n > 1 ? "s" : ""} posé${n > 1 ? "s" : ""} — il en faut au moins 3.`
            : `${n} coins · ${hectares(surface)} · double-cliquez ou cliquez le premier coin pour fermer.`}
        </span>
        {/* Au-delà de 5 m par pixel, un clic tombe à côté de la haie qu'on
            voulait suivre : le tracé serait faux sans qu'on le voie. */}
        {pixel > 20 ? (
          <span className="trace-avertissement">
            {trace.refus ? "Coin refusé. " : ""}Zoomez sur le champ pour poser les coins :
            à cette échelle un clic vaut environ {Math.round(pixel)} m.
          </span>
        ) : pixel > 5 && (
          <span className="trace-avertissement">
            Zoomez encore pour suivre les bords : un clic vaut environ {Math.round(pixel)} m.
          </span>
        )}
      </div>
      <div className="trace-barre-actions">
        <button type="button" className="bouton bouton-discret" disabled={!n}
                onClick={actions.retirer} title="Retour arrière">
          <Icone.Retour size={16} /> Dernier coin
        </button>
        <button type="button" className="bouton bouton-secondaire" onClick={actions.abandonner}
                title="Échap">
          <Icone.Fermer size={16} /> Abandonner
        </button>
        <button type="button" className="bouton" disabled={n < 3} onClick={actions.terminer}
                title="Entrée">
          <Icone.Valider size={16} /> Terminer
        </button>
      </div>
    </div>
  );
}

/* La légende posée sur la carte.

   Chaque signe est rangé avec ceux de sa famille — les parcelles, le
   terrain, le découpage — et ceux qui n'apparaissent qu'en zoomant le disent,
   au lieu de laisser chercher un contour invisible à l'échelle de l'île. */
function LegendeCarte({ ouverte, basculer, zoom, regroupe, total, aVerifier, passages, egares,
                       contradictions, lecture, parDispo = {} }) {
  const pres = zoom >= 13;
  if (lecture === "dispo") {
    const libres = (parDispo.LIBRE || 0) + (parDispo.RESERVEE || 0);
    return (
      <div className={`carte-legende-flottante${ouverte ? "" : " fermee"}`}>
        <button type="button" className="carte-legende-tete" onClick={basculer}
                aria-expanded={ouverte}>
          <span>Légende</span>
          <span className="carte-legende-resume">
            <strong style={{ color: DISPO.LIBRE.couleur }}>{libres} libre{libres > 1 ? "s" : ""}</strong>
            {" "}sur {total}
          </span>
          <span aria-hidden="true" className="carte-legende-chevron">{ouverte ? "−" : "+"}</span>
        </button>
        {ouverte && (
          <div className="carte-legende-corps">
            <p className="carte-legende-titre">Peut-on semer maintenant ?</p>
            {Object.entries(DISPO).map(([code, { couleur, libelle }]) => (
              <Ligne key={code} signe={<i className="rond" style={{ background: couleur }} />}>
                {libelle}{parDispo[code] ? ` (${parDispo[code]})` : " (0)"}
              </Ligne>
            ))}
            <p className="carte-legende-invite">
              La date de fin d'occupation ou de réservation est écrite à côté de
              chaque parcelle. Les terrains tracés sont coloriés de la même teinte.
            </p>
          </div>
        )}
      </div>
    );
  }
  return (
    <div className={`carte-legende-flottante${ouverte ? "" : " fermee"}`}>
      <button type="button" className="carte-legende-tete" onClick={basculer}
              aria-expanded={ouverte}>
        <span>Légende</span>
        <span className="carte-legende-resume">
          {total} parcelle{total > 1 ? "s" : ""}
          {aVerifier > 0 && <> · <em>{aVerifier} à vérifier</em></>}
        </span>
        <span aria-hidden="true" className="carte-legende-chevron">{ouverte ? "−" : "+"}</span>
      </button>
      {ouverte && (
        <div className="carte-legende-corps">
          {/* Seuls les signes visibles à ce zoom sont listés : une légende
              qui décrit des contours qu'on ne voit pas fait chercher pour
              rien. Ce qui apparaîtra en zoomant est annoncé en une ligne. */}
          <p className="carte-legende-titre">Parcelles</p>
          <Ligne signe={<i className="rond" style={{ background: COULEURS.menthe }} />}>
            conforme
          </Ligne>
          <Ligne signe={<i className="rond" style={{ background: COULEURS.corail }} />}>
            à vérifier — la raison est écrite à côté
          </Ligne>
          {regroupe && (
            <Ligne signe={<i className="rond nombre" style={{ background: COULEURS.menthe }}>2</i>}>
              parcelles trop proches pour être séparées
            </Ligne>
          )}

          {!regroupe && (
            <>
              <p className="carte-legende-titre">Sur le terrain</p>
              <Ligne signe={<i className="point" style={{ background: COULEURS.ambre }} />}>
                passage enregistré{passages ? ` (${passages})` : ""}
              </Ligne>
              {egares > 0 && (
                <Ligne signe={<i className="trait-corail" />}>
                  relevé hors parcelle, avec l'écart
                </Ligne>
              )}
              {pres && (
                <>
                  <Ligne signe={<i className="carre" />}>contour relevé au GPS</Ligne>
                  <Ligne signe={<i className="cercle" />}>rayon de tolérance</Ligne>
                </>
              )}
            </>
          )}

          <p className="carte-legende-titre">Découpage BD100</p>
          <Ligne signe={<i className="trait-blanc" />}>limite de région</Ligne>
          {zoom >= 11 && (
            <Ligne signe={<i className="trait-zone" />}>zone déclarée des parcelles</Ligne>
          )}
          {contradictions > 0 && (
            <Ligne signe={<i className="trait-pointille" />}>
              repère ↔ zone déclarée qu'il contredit
            </Ligne>
          )}

          {!pres && (
            <p className="carte-legende-invite">
              {regroupe ? "Zoomez pour voir les passages sur le terrain. " : ""}
              Cliquez une parcelle pour voir son champ et son rayon de tolérance.
            </p>
          )}
        </div>
      )}
    </div>
  );
}

function Ligne({ signe, children, grise = false, note }) {
  return (
    <div className={`carte-legende-ligne${grise ? " grise" : ""}`}>
      <span className="carte-legende-signe">{signe}</span>
      <span>{children}{note ? <small> · {note}</small> : null}</span>
    </div>
  );
}

/* Regroupe les parcelles proches à l'écran.

   Première version : par commune déclarée. Mais deux parcelles peuvent
   déclarer la même commune et se trouver à 300 km l'une de l'autre — c'est
   même ce que le contrôle de zone cherche à débusquer. Leur pastille
   commune tombait alors au milieu de l'île, là où il n'y a aucune parcelle.
   Le regroupement se fait donc sur la distance à l'écran : deux repères qui
   se chevaucheraient fusionnent, les autres restent seuls. La commune ne
   sert plus qu'à nommer le groupe, quand toutes ses parcelles la partagent. */
const RAYON_REGROUPEMENT_PX = 44;

function regrouperParProximite(parcelles, instance) {
  const amas = [];
  parcelles.forEach((parcelle) => {
    const point = instance.latLngToLayerPoint([parcelle.latitude, parcelle.longitude]);
    const proche = amas.find((groupe) => groupe.point.distanceTo(point) < RAYON_REGROUPEMENT_PX);
    if (proche) {
      proche.parcelles.push(parcelle);
      const n = proche.parcelles.length;
      proche.point = proche.point.multiplyBy((n - 1) / n).add(point.divideBy(n));
    } else {
      amas.push({ point, parcelles: [parcelle] });
    }
  });
  return amas.map(({ parcelles: groupe }) => {
    const communes = [...new Set(groupe.map((p) => p.commune).filter(Boolean))];
    return {
      parcelles: groupe,
      commune: communes.length === 1 ? communes[0] : null,
      latitude: moyenne(groupe.map((p) => p.latitude)),
      longitude: moyenne(groupe.map((p) => p.longitude)),
      suspectes: groupe.filter(
        (p) => p.hors_parcelle > 0 || p.coherente_avec_zone === false).length,
    };
  });
}

function moyenne(valeurs) {
  return valeurs.reduce((total, valeur) => total + Number(valeur), 0) / valeurs.length;
}
