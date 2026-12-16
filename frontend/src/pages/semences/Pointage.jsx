import { useState } from "react";
import { api } from "../../api/client.js";
import { useApi } from "../../composants/useApi.js";
import { nombre } from "./nombres.js";
import "./semences.css";

/* Relevé de terrain géolocalisé.

   La position n'est pas saisie : elle vient du GPS du téléphone, au moment où
   l'agent est sur place. C'est ce qui donne sa valeur au contrôle — une
   coordonnée tapée au bureau ne prouverait rien.

   Le navigateur ne donne la position que sur une page servie en HTTPS (ou en
   local) et après accord de l'utilisateur : les deux refus possibles sont donc
   expliqués plutôt que réduits à « erreur ». */

const STADES = [
  ["PREPARATION", "Préparation du sol"],
  ["SEMIS", "Semis"],
  ["LEVEE", "Levée"],
  ["VEGETATIF", "Développement végétatif"],
  ["FLORAISON", "Floraison"],
  ["MATURITE", "Maturité"],
  ["RECOLTE", "Récolte"],
  ["APRES_RECOLTE", "Après récolte"],
];

function messageDeRefus(erreur) {
  if (erreur?.code === 1) {
    return ("Accès à la position refusé. Autorisez la localisation pour ce site "
            + "dans le navigateur, puis reprenez.");
  }
  if (erreur?.code === 2) {
    return ("Position indisponible. Sortez à découvert, attendez quelques "
            + "secondes et reprenez : sous un toit, le GPS n'accroche pas.");
  }
  if (erreur?.code === 3) {
    return "Le GPS n'a pas répondu à temps. Reprenez à découvert.";
  }
  return "Position indisponible sur cet appareil.";
}

export default function Pointage({ parcelle, etape = null, onFait, sansCadre = false }) {
  const { donnees: etapes } = useApi(
    etape ? "" : "/etapes/", etape ? undefined : { parcelle: parcelle.id });
  const [position, setPosition] = useState(null);
  const [champs, setChamps] = useState({
    stade: "VEGETATIF", etat_culture: "", observations: "",
    surface_constatee_ha: "", etape: etape?.id || "",
  });
  const [probleme, setProbleme] = useState("");
  const [enAttente, setEnAttente] = useState(false);
  const [enCours, setEnCours] = useState(false);
  const [resultat, setResultat] = useState(null);

  function prendrePosition() {
    setProbleme("");
    setResultat(null);
    if (!navigator.geolocation) {
      setProbleme("Ce navigateur ne donne pas la position.");
      return;
    }
    setEnAttente(true);
    navigator.geolocation.getCurrentPosition(
      (mesure) => {
        setPosition({
          latitude: mesure.coords.latitude,
          longitude: mesure.coords.longitude,
          precision: Math.round(mesure.coords.accuracy),
        });
        setEnAttente(false);
      },
      (erreur) => {
        setProbleme(messageDeRefus(erreur));
        setEnAttente(false);
      },
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
  }

  async function envoyer(evenement) {
    evenement.preventDefault();
    if (!position) {
      setProbleme("Prenez d'abord la position : c'est elle qui atteste du passage.");
      return;
    }
    setEnCours(true);
    setProbleme("");
    try {
      const corps = {
        parcelle: parcelle.id,
        latitude: position.latitude.toFixed(5),
        longitude: position.longitude.toFixed(5),
        precision_m: position.precision,
        stade: champs.stade,
        etat_culture: champs.etat_culture,
        observations: champs.observations,
      };
      if (champs.surface_constatee_ha) {
        corps.surface_constatee_ha = champs.surface_constatee_ha;
      }
      if (champs.etape) corps.etape = Number(champs.etape);
      const releve = await api.creer("/releves/", corps);
      setResultat(releve);
      setPosition(null);
      setChamps({ ...champs, observations: "", etat_culture: "",
                  surface_constatee_ha: "" });
      onFait?.();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <form className={sansCadre ? "pile" : "panneau pile"} style={{ gap: 14 }} onSubmit={envoyer}>
      {/* Dans un tiroir, le titre est déjà en haut du panneau. */}
      {!sansCadre && (
        <div className="pile" style={{ gap: 4 }}>
          <h2>Enregistrer un passage</h2>
          <span className="etiquette">
            La position vient du GPS de cet appareil, pas d'une saisie
          </span>
        </div>
      )}
      {sansCadre && (
        <p className="aide" style={{ margin: 0 }}>
          La position vient du GPS de cet appareil, pas d'une saisie.
        </p>
      )}

      {resultat && (
        <div className="panneau" style={{ margin: 0,
             borderColor: resultat.hors_parcelle ? "var(--corail)" : "var(--menthe)" }}>
          <strong>
            {resultat.hors_parcelle
              ? `Relevé enregistré, mais hors parcelle : ${nombre(resultat.distance_parcelle_m, 0)} m de ${parcelle.code}`
              : `Relevé enregistré sur la parcelle${resultat.distance_parcelle_m != null
                  ? ` (${nombre(resultat.distance_parcelle_m, 0)} m du repère)` : ""}`}
          </strong>
          {resultat.hors_parcelle && (
            <p style={{ margin: "8px 0 0", color: "var(--texte-doux)", lineHeight: 1.5 }}>
              Un incident a été ouvert automatiquement. Soit la culture est
              ailleurs, soit la parcelle a été mal localisée : les deux
              demandent d'être tranchées avant la récolte.
            </p>
          )}
        </div>
      )}

      <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
        <button type="button" className="bouton bouton-secondaire" onClick={prendrePosition}
                disabled={enAttente}>
          {enAttente ? "Recherche du GPS…" : "Prendre ma position"}
        </button>
        {position && (
          <span style={{ fontSize: 13, color: "var(--texte-doux)" }}>
            {position.latitude.toFixed(5)}, {position.longitude.toFixed(5)}
            {" · précision "}{position.precision} m
            {position.precision > 100 && (
              <span style={{ color: "var(--corail)" }}>
                {" — attendez un meilleur signal"}
              </span>
            )}
          </span>
        )}
      </div>

      <div className="grille-formulaire">
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Stade</span>
          <select className="champ" value={champs.stade}
                  onChange={(e) => setChamps({ ...champs, stade: e.target.value })}>
            {STADES.map(([code, libelle]) => (
              <option key={code} value={code}>{libelle}</option>
            ))}
          </select>
        </label>
        {!etape && (
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Rattacher à une culture</span>
            <select className="champ" value={champs.etape}
                    onChange={(e) => setChamps({ ...champs, etape: e.target.value })}>
              <option value="">Aucune</option>
              {(etapes?.results || []).map((ligne) => (
                <option key={ligne.id} value={ligne.id}>
                  {ligne.plan_numero} · rang {ligne.rang} ({ligne.statut_libelle})
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">État de la culture</span>
          <input className="champ" placeholder="bon, moyen, mauvais…"
                 value={champs.etat_culture}
                 onChange={(e) => setChamps({ ...champs, etat_culture: e.target.value })} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Surface constatée (ha)</span>
          <input className="champ" type="number" min="0" step="0.01"
                 value={champs.surface_constatee_ha}
                 onChange={(e) => setChamps({ ...champs,
                                              surface_constatee_ha: e.target.value })} />
          <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
            Déclarée : {nombre(parcelle.surface_ha, 4)} ha
          </span>
        </label>
      </div>

      <label className="pile" style={{ gap: 5 }}>
        <span className="etiquette">Observations</span>
        <textarea className="champ" rows={2} value={champs.observations}
                  onChange={(e) => setChamps({ ...champs,
                                               observations: e.target.value })} />
      </label>

      {probleme && <p className="message-erreur">{probleme}</p>}

      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton" disabled={enCours || !position}>
          {enCours ? "Enregistrement…" : "Enregistrer le passage"}
        </button>
      </div>
    </form>
  );
}
