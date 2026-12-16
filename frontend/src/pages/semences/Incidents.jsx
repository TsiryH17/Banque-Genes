import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../../api/client.js";
import { useAuth } from "../../api/Authentification.jsx";
import { useApi } from "../../composants/useApi.js";
import { nombre } from "./nombres.js";
import "./semences.css";
import * as Icone from "../../composants/Icones.jsx";
import { Puces, Tiroir } from "../../composants/Page.jsx";

/* Incidents de culture.

   Un incident se signale tôt et se chiffre en pourcentage de perte attendue :
   c'est ce chiffre qui alimente la projection du plan, et qui fait apparaître
   un déficit des mois avant la livraison plutôt que la veille. */

const TYPES = [
  ["CYCLONE", "Cyclone ou vent violent"],
  ["INONDATION", "Inondation"],
  ["SECHERESSE", "Sécheresse ou manque d'eau"],
  ["GRELE", "Grêle"],
  ["VOL", "Vol de récolte ou de semence"],
  ["DIVAGATION", "Dégâts de bétail en divagation"],
  ["MALADIE", "Maladie"],
  ["RAVAGEUR", "Ravageur (criquets, rats, oiseaux…)"],
  ["MANQUE_INTRANTS", "Manque d'engrais ou de semence"],
  ["MANQUE_MATERIEL", "Manque de matériel ou de main-d'œuvre"],
  ["HORS_PARCELLE", "Culture hors de la parcelle déclarée"],
  ["RETARD", "Retard de calendrier"],
  ["QUALITE", "Semence refusée au contrôle"],
  ["AUTRE", "Autre"],
];

const GRAVITES = [
  ["FAIBLE", "Faible", "pastille-neutre"],
  ["MOYENNE", "Moyenne", "pastille-ambre"],
  ["GRAVE", "Grave", "pastille-corail"],
  ["CRITIQUE", "Critique — objectif menacé", "pastille-corail"],
];

function classeGravite(code) {
  return GRAVITES.find(([valeur]) => valeur === code)?.[2] || "pastille-neutre";
}

export default function Incidents() {
  const { peut } = useAuth();
  const [parametres] = useSearchParams();
  const etapeDemandee = parametres.get("etape") || "";
  const parcelleDemandee = parametres.get("parcelle") || "";
  const [filtre, setFiltre] = useState("ouverts");
  const [formulaire, setFormulaire] = useState(parametres.get("nouveau") === "1");

  const requete = {};
  if (filtre === "ouverts") requete.ouverts = 1;
  if (filtre === "critiques") requete.gravite = "CRITIQUE";
  if (etapeDemandee) requete.etape = etapeDemandee;

  const { donnees, chargement, erreur, recharger } = useApi("/incidents/", requete);

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap",
                                      gap: 12 }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1>Incidents</h1>
          <span className="etiquette">
            {donnees ? `${donnees.count} incident(s)` : "…"}
            {etapeDemandee && " · filtré sur une culture"}
          </span>
        </div>
        {peut("gererSemences") && (
          <button type="button" className="bouton"
                  onClick={() => setFormulaire(true)}>
            <Icone.Signaler size={18} /> Signaler un incident
          </button>
        )}
      </div>

      <Tiroir ouvert={formulaire} onFermer={() => setFormulaire(false)} largeur={620}
              titre="Signaler un incident"
              description="Plus c'est signalé tôt, plus la campagne peut encore être rattrapée.">
        <NouvelIncident etapeInitiale={etapeDemandee} parcelleInitiale={parcelleDemandee}
                        onFait={() => { setFormulaire(false); recharger(); }} />
      </Tiroir>

      <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
        <Puces valeur={filtre} onChange={setFiltre} libelle="Filtrer les incidents"
               options={[["ouverts", "Non résolus"], ["critiques", "Critiques"], ["", "Tous"]]} />
        {etapeDemandee && (
          <Link to="/admin/semences/incidents" style={{ fontSize: 13, fontWeight: 600 }}>
            Retirer le filtre de culture
          </Link>
        )}
      </div>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="etiquette">Chargement…</p>}

      <div className="pile" style={{ gap: 10 }}>
        {(donnees?.results || []).map((incident) => (
          <Fiche key={incident.id} incident={incident} peutAgir={peut("gererSemences")}
                 onFait={recharger} />
        ))}
        {donnees?.results?.length === 0 && (
          <p className="panneau" style={{ margin: 0, color: "var(--texte-faible)" }}>
            Aucun incident pour ce filtre.
          </p>
        )}
      </div>
    </div>
  );
}

function Fiche({ incident, peutAgir, onFait }) {
  const [resolution, setResolution] = useState(false);
  const critique = ["GRAVE", "CRITIQUE"].includes(incident.gravite);

  return (
    <div className="panneau pile" style={{ gap: 10,
         borderLeft: `4px solid ${incident.ouvert && critique ? "var(--corail)"
           : incident.ouvert ? "var(--ambre)" : "var(--menthe)"}` }}>
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap",
                                      gap: 10 }}>
        <div className="pile" style={{ gap: 2 }}>
          <strong style={{ fontSize: 17 }}>{incident.type_libelle}</strong>
          <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
            {new Date(incident.date).toLocaleDateString("fr-FR")}
            {incident.parcelle_code && ` · ${incident.parcelle_code}`}
            {incident.plan_numero && ` · ${incident.plan_numero}`}
            {incident.signale_par_nom && ` · signalé par ${incident.signale_par_nom}`}
          </span>
        </div>
        <span className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
          <span className={`pastille ${classeGravite(incident.gravite)}`}>
            {incident.gravite_libelle}
          </span>
          {Number(incident.perte_estimee_pourcent) > 0 && (
            <span className="pastille pastille-corail">
              −{nombre(incident.perte_estimee_pourcent, 1)} % attendus
            </span>
          )}
          <span className={`pastille ${incident.ouvert ? "pastille-ambre"
            : "pastille-menthe"}`}>{incident.statut_libelle}</span>
        </span>
      </div>

      <p style={{ margin: 0, lineHeight: 1.55, color: "var(--texte-doux)" }}>
        {incident.description}
      </p>

      {incident.action_corrective && (
        <p style={{ margin: 0, lineHeight: 1.55, fontSize: 14 }}>
          <strong>Action : </strong>{incident.action_corrective}
        </p>
      )}

      {peutAgir && incident.ouvert && (
        <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
          {incident.statut === "SIGNALE" && (
            <button type="button" className="bouton bouton-secondaire"
                    style={{ height: 34, fontSize: 13 }}
                    onClick={async () => {
                      await api.modifier(`/incidents/${incident.id}/`,
                                         { statut: "EN_TRAITEMENT" });
                      onFait();
                    }}><Icone.PrendreEnCharge size={18} /> Prendre en charge</button>
          )}
          <button type="button" className="bouton bouton-secondaire"
                  style={{ height: 34, fontSize: 13 }}
                  onClick={() => setResolution((ouvert) => !ouvert)}>
            <Icone.Terminer size={18} /> Clore l'incident
          </button>
        </div>
      )}

      {resolution && (
        <Resolution incident={incident} onFait={() => { setResolution(false); onFait(); }} />
      )}
    </div>
  );
}

function Resolution({ incident, onFait }) {
  const [champs, setChamps] = useState({
    action_corrective: "", statut: "RESOLU",
    date_resolution: new Date().toISOString().slice(0, 10),
    perte_estimee_pourcent: incident.perte_estimee_pourcent,
  });
  const [probleme, setProbleme] = useState("");

  async function envoyer(evenement) {
    evenement.preventDefault();
    setProbleme("");
    try {
      await api.modifier(`/incidents/${incident.id}/`, champs);
      onFait();
    } catch (erreur) {
      setProbleme(erreur.message);
    }
  }

  return (
    <form className="pile" style={{ gap: 12, padding: 14,
          background: "var(--panneau-doux)", borderRadius: "var(--coin-element)" }}
          onSubmit={envoyer}>
      <p style={{ margin: 0, fontSize: 13, color: "var(--texte-faible)", lineHeight: 1.5 }}>
        Dire comment l'incident a été traité, et réviser la perte estimée :
        c'est ce que la campagne suivante relira.
      </p>
      <div className="grille-formulaire">
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Issue</span>
          <select className="champ" value={champs.statut}
                  onChange={(e) => setChamps({ ...champs, statut: e.target.value })}>
            <option value="RESOLU">Résolu</option>
            <option value="SANS_SUITE">Sans suite — non confirmé</option>
          </select>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Perte finalement estimée (%)</span>
          <input className="champ" type="number" min="0" max="100" step="0.01"
                 value={champs.perte_estimee_pourcent}
                 onChange={(e) => setChamps({ ...champs,
                   perte_estimee_pourcent: e.target.value })} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Date</span>
          <input className="champ" type="date" value={champs.date_resolution}
                 onChange={(e) => setChamps({ ...champs,
                   date_resolution: e.target.value })} />
        </label>
      </div>
      <label className="pile" style={{ gap: 5 }}>
        <span className="etiquette">Action corrective *</span>
        <textarea className="champ" rows={2} required value={champs.action_corrective}
                  onChange={(e) => setChamps({ ...champs,
                    action_corrective: e.target.value })} />
      </label>
      {probleme && <p className="message-erreur">{probleme}</p>}
      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton"><Icone.Enregistrer size={18} /> Enregistrer</button>
      </div>
    </form>
  );
}

function NouvelIncident({ etapeInitiale, parcelleInitiale = "", onFait }) {
  const { donnees: etapes } = useApi("/etapes/", { page_size: 300 });
  const { donnees: parcelles } = useApi("/parcelles/", { statut: "ACTIVE", page_size: 300 });
  const [champs, setChamps] = useState({
    type: "CYCLONE", gravite: "MOYENNE",
    date: new Date().toISOString().slice(0, 10),
    perte_estimee_pourcent: "0", description: "",
    etape: etapeInitiale, parcelle: parcelleInitiale,
  });
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);

  async function envoyer(evenement) {
    evenement.preventDefault();
    setEnCours(true);
    setProbleme("");
    const corps = Object.fromEntries(
      Object.entries(champs).filter(([, valeur]) => valeur !== ""));
    try {
      await api.creer("/incidents/", corps);
      onFait();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <form className="pile" style={{ gap: 14 }} onSubmit={envoyer}>
      <div className="grille-formulaire">
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Nature *</span>
          <select className="champ" value={champs.type}
                  onChange={(e) => setChamps({ ...champs, type: e.target.value })}>
            {TYPES.map(([code, libelle]) => (
              <option key={code} value={code}>{libelle}</option>
            ))}
          </select>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Gravité</span>
          <select className="champ" value={champs.gravite}
                  onChange={(e) => setChamps({ ...champs, gravite: e.target.value })}>
            {GRAVITES.map(([code, libelle]) => (
              <option key={code} value={code}>{libelle}</option>
            ))}
          </select>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Date du constat</span>
          <input className="champ" type="date" value={champs.date}
                 onChange={(e) => setChamps({ ...champs, date: e.target.value })} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Perte attendue (%)</span>
          <input className="champ" type="number" min="0" max="100" step="1"
                 value={champs.perte_estimee_pourcent}
                 onChange={(e) => setChamps({ ...champs,
                   perte_estimee_pourcent: e.target.value })} />
          <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
            Ce chiffre entre dans la projection du plan.
          </span>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Culture touchée</span>
          <select className="champ" value={champs.etape}
                  onChange={(e) => setChamps({ ...champs, etape: e.target.value })}>
            <option value="">—</option>
            {(etapes?.results || []).map((etape) => (
              <option key={etape.id} value={etape.id}>
                {etape.plan_numero} · rang {etape.rang}
                {etape.parcelle_code && ` · ${etape.parcelle_code}`}
              </option>
            ))}
          </select>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Parcelle</span>
          <select className="champ" value={champs.parcelle}
                  onChange={(e) => setChamps({ ...champs, parcelle: e.target.value })}>
            <option value="">—</option>
            {(parcelles?.results || []).map((parcelle) => (
              <option key={parcelle.id} value={parcelle.id}>
                {parcelle.code} — {parcelle.nom}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="pile" style={{ gap: 5 }}>
        <span className="etiquette">Description *</span>
        <textarea className="champ" rows={3} required value={champs.description}
                  onChange={(e) => setChamps({ ...champs,
                    description: e.target.value })} />
      </label>
      {probleme && <p className="message-erreur">{probleme}</p>}
      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton" disabled={enCours}>
          {enCours ? "Enregistrement…" : "Signaler"}
        </button>
      </div>
    </form>
  );
}
