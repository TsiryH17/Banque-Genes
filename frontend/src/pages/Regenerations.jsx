import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import { useApi } from "../composants/useApi.js";
import * as Icone from "../composants/Icones.jsx";
import { useApercu } from "../composants/Page.jsx";
import { decrireRegeneration } from "../composants/apercus.jsx";

const STATUTS = [
  ["PLANIFIEE", "Planifiée", "pastille-ambre"],
  ["EN_COURS", "En cours", "pastille-violet"],
  ["TERMINEE", "Terminée", "pastille-menthe"],
  ["ECHEC", "Échec", "pastille-corail"],
];

function campagneCourante() {
  const annee = new Date().getFullYear();
  return `${annee}-${annee + 1}`;
}

export default function Regenerations() {
  const { peut } = useAuth();
  const [statut, setStatut] = useState("");
  const { donnees, chargement, erreur, recharger } = useApi("/regenerations/", { statut });
  const apercu = useApercu({ decrire: (c) => decrireRegeneration(c, STATUTS),
                             libelle: "Voir la campagne de régénération" });
  const { donnees: bloques } = useApi("/lots/", { bloques: 1, ordering: "dernier_taux" });
  const [nouvelle, setNouvelle] = useState(null);

  const dejaPlanifies = new Set((donnees?.results || [])
    .filter((r) => ["PLANIFIEE", "EN_COURS"].includes(r.statut))
    .map((r) => r.lot_source));
  const aPlanifier = (bloques?.results || []).filter((lot) => !dejaPlanifies.has(lot.id));

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1>Régénération</h1>
        <span className="etiquette">
          {donnees ? `${donnees.count} campagne(s)` : "…"}
          {aPlanifier.length > 0 && ` · ${aPlanifier.length} lot(s) à planifier`}
        </span>
      </div>

      {aPlanifier.length > 0 && (
        <section className="panneau pile" style={{ gap: 14, borderColor: "var(--corail)" }}>
          <div className="ligne" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
            <h2>Lots sous le seuil, sans campagne prévue</h2>
            <Link to="/admin/viabilite" style={{ fontSize: 14, fontWeight: 600 }}>
              Voir tous les lots en alerte →
            </Link>
          </div>
          <div className="pile" style={{ gap: 10 }}>
            {aPlanifier.slice(0, 5).map((lot) => (
              <div key={lot.id} className="ligne" style={{ gap: 16, padding: 14,
                   borderRadius: "var(--coin-element)", background: "var(--panneau-doux)",
                   borderLeft: "4px solid var(--corail)" }}>
                <div className="pile" style={{ flex: 1, minWidth: 0, gap: 2 }}>
                  <span style={{ fontWeight: 600 }}>
                    <Link to={`/admin/accessions/${lot.accession}`} className="code">
                      {lot.accession_numero}
                    </Link>
                    {" · "}<span className="code" style={{ color: "var(--texte-faible)" }}>{lot.code}</span>
                  </span>
                  <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                    {lot.emplacement_chemin} · germination{" "}
                    <span style={{ color: "var(--corail-clair)", fontWeight: 600 }}>
                      {lot.dernier_taux != null ? `${lot.dernier_taux} %` : "non testée"}
                    </span>
                    {" · "}{Number(lot.quantite).toLocaleString("fr-FR")} {lot.unite_libelle}
                  </span>
                </div>
                {peut("saisirStock") && (
                  <button type="button" className="bouton" style={{ height: 40 }}
                    onClick={() => setNouvelle(lot)}>
                    <Icone.Planifier size={18} /> Planifier
                  </button>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}>
        <label htmlFor="statut" className="invisible">État</label>
        <select id="statut" className="champ" style={{ width: "auto" }}
          value={statut} onChange={(e) => setStatut(e.target.value)}>
          <option value="">Toutes les campagnes</option>
          {STATUTS.map(([code, libelle]) => (
            <option key={code} value={code}>{libelle}</option>
          ))}
        </select>
      </div>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <div className="panneau" style={{ padding: 8 }}>
          <table className="tableau">
            <thead>
              <tr>
                <th>Accession</th><th>Lot source</th><th>Campagne</th><th>Semis</th>
                <th>Récolte</th><th>Récolté</th><th>État</th><th></th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((campagne, i, liste) => {
                const etat = STATUTS.find(([code]) => code === campagne.statut);
                return (
                  <tr key={campagne.id} {...apercu.ligne(campagne, i, liste)}>
                    <td>
                      <span className="code" style={{ fontWeight: 600 }}>{campagne.accession_numero}</span>
                    </td>
                    <td className="code">{campagne.lot_source_code}</td>
                    <td>{campagne.campagne}</td>
                    <td style={{ color: "var(--texte-faible)" }}>{formater(campagne.date_semis)}</td>
                    <td style={{ color: "var(--texte-faible)" }}>{formater(campagne.date_recolte)}</td>
                    <td>
                      {campagne.quantite_recoltee
                        ? Number(campagne.quantite_recoltee).toLocaleString("fr-FR")
                        : "—"}
                    </td>
                    <td>
                      <span className={`pastille ${etat ? etat[2] : "pastille-neutre"}`}>
                        {etat ? etat[1] : campagne.statut}
                      </span>
                    </td>
                    <td>
                      {peut("saisirStock") && campagne.statut !== "TERMINEE" && (
                        <Avancement campagne={campagne} onChange={recharger} />
                      )}
                    </td>
                  </tr>
                );
              })}
              {donnees.results.length === 0 && (
                <tr><td colSpan={8} style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
                  Aucune campagne enregistrée.
                </td></tr>
              )}
            </tbody>
          </table>
          {apercu.panneau}
        </div>
      )}

      {nouvelle && (
        <FormulaireCampagne lot={nouvelle} onFermer={() => setNouvelle(null)}
          onEnregistre={() => { setNouvelle(null); recharger(); }} />
      )}
    </div>
  );
}

function formater(date) {
  return date ? new Date(date).toLocaleDateString("fr-FR") : "—";
}

function Avancement({ campagne, onChange }) {
  const [envoi, setEnvoi] = useState(false);
  const suivant = campagne.statut === "PLANIFIEE" ? "EN_COURS" : "TERMINEE";
  const libelle = campagne.statut === "PLANIFIEE" ? "Démarrer" : "Clore";

  async function avancer() {
    setEnvoi(true);
    try {
      await api.modifier(`/regenerations/${campagne.id}/`, { statut: suivant });
      onChange();
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <button type="button" className="bouton bouton-secondaire" style={{ height: 36 }}
      disabled={envoi} onClick={avancer}>
      {libelle}
    </button>
  );
}

function FormulaireCampagne({ lot, onFermer, onEnregistre }) {
  const [valeurs, setValeurs] = useState({
    campagne: campagneCourante(), date_semis: "", remarques: "",
  });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function enregistrer(evenement) {
    evenement.preventDefault();
    setErreur("");
    setEnvoi(true);
    try {
      await api.creer("/regenerations/", {
        lot_source: lot.id,
        campagne: valeurs.campagne,
        date_semis: valeurs.date_semis || null,
        remarques: valeurs.remarques,
        statut: "PLANIFIEE",
      });
      onEnregistre();
    } catch (probleme) {
      setErreur(probleme.message);
      setEnvoi(false);
    }
  }

  return (
    <div role="dialog" aria-modal="true" aria-label="Planifier une régénération"
      style={{ position: "fixed", inset: 0, background: "rgba(5,10,8,0.72)", display: "flex",
               alignItems: "center", justifyContent: "center", padding: 24, zIndex: 1900 }}>
      <form className="panneau pile" style={{ gap: 16, width: "100%", maxWidth: 480 }}
        onSubmit={enregistrer}>
        <div className="pile" style={{ gap: 4 }}>
          <h2>Planifier une régénération</h2>
          <span style={{ color: "var(--texte-faible)", fontSize: 14 }}>
            <span className="code">{lot.accession_numero}</span> · lot{" "}
            <span className="code">{lot.code}</span> · germination{" "}
            <span style={{ color: "var(--corail-clair)" }}>
              {lot.dernier_taux != null ? `${lot.dernier_taux} %` : "non testée"}
            </span>
          </span>
        </div>

        {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="campagne" style={{ fontSize: 14, fontWeight: 600 }}>Campagne</label>
          <input id="campagne" className="champ" required value={valeurs.campagne}
            onChange={(e) => setValeurs({ ...valeurs, campagne: e.target.value })} />
        </div>

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="semis" style={{ fontSize: 14, fontWeight: 600 }}>
            Date de semis prévue
          </label>
          <input id="semis" type="date" className="champ" value={valeurs.date_semis}
            onChange={(e) => setValeurs({ ...valeurs, date_semis: e.target.value })} />
        </div>

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="remarques" style={{ fontSize: 14, fontWeight: 600 }}>Observations</label>
          <textarea id="remarques" className="champ" style={{ height: 80, padding: "12px 14px" }}
            value={valeurs.remarques}
            onChange={(e) => setValeurs({ ...valeurs, remarques: e.target.value })} />
        </div>

        <div className="ligne" style={{ gap: 10, justifyContent: "flex-end" }}>
          <button type="button" className="bouton bouton-secondaire" onClick={onFermer}>Annuler</button>
          <button type="submit" className="bouton" disabled={envoi}>
            {envoi ? "Enregistrement…" : "Planifier"}
          </button>
        </div>
      </form>
    </div>
  );
}
