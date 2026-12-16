import { useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import { useApi } from "../composants/useApi.js";
import * as Icone from "../composants/Icones.jsx";
import { ligneOuvrante } from "../composants/Page.jsx";

const STATUTS = [
  ["", "Tous les états"],
  ["DEPOSEE", "Déposées"],
  ["EN_EXAMEN", "En examen"],
  ["ACCEPTEE", "Acceptées"],
  ["REFUSEE", "Refusées"],
  ["EXPEDIEE", "Expédiées"],
];

const COULEUR_STATUT = {
  DEPOSEE: "pastille-ambre",
  EN_EXAMEN: "pastille-violet",
  ACCEPTEE: "pastille-menthe",
  REFUSEE: "pastille-corail",
  EXPEDIEE: "pastille-menthe",
};

export default function Demandes() {
  const { peut } = useAuth();
  const [statut, setStatut] = useState("");
  const { donnees, chargement, erreur, recharger } = useApi("/demandes/", { statut });
  const [ouverte, setOuverte] = useState(null);

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1>Demandes de germoplasme</h1>
        <span className="etiquette">
          {donnees ? `${donnees.count} demande(s)` : "…"} · la validation appartient au curateur
        </span>
      </div>

      <div className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}>
        <label htmlFor="statut" className="invisible">État</label>
        <select id="statut" className="champ" style={{ width: "auto" }}
          value={statut} onChange={(e) => setStatut(e.target.value)}>
          {STATUTS.map(([valeur, libelle]) => (
            <option key={valeur} value={valeur}>{libelle}</option>
          ))}
        </select>
        <p style={{ margin: 0, color: "var(--texte-faible)", fontSize: 14 }}>
          Le régime d'accord est proposé par la plateforme à partir du matériel demandé.
        </p>
      </div>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <div className="panneau" style={{ padding: 8 }}>
          <table className="tableau">
            <thead>
              <tr>
                <th>Référence</th><th>Demandeur</th><th>Institution</th><th>Pays</th>
                <th>Accessions</th><th>Accord</th><th>État</th><th></th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((demande) => (
                <tr key={demande.id}
                    {...ligneOuvrante(() => setOuverte(demande.id), `Ouvrir la demande ${demande.reference}`)}>
                  <td className="code" style={{ fontWeight: 600 }}>{demande.reference}</td>
                  <td>{demande.nom_demandeur}</td>
                  <td style={{ color: "var(--texte-attenue)" }}>{demande.institution || "—"}</td>
                  <td>
                    {demande.pays}
                    {demande.usage_commercial && (
                      <span className="pastille pastille-ambre" style={{ marginLeft: 8 }}>
                        Usage commercial
                      </span>
                    )}
                  </td>
                  <td>{demande.nombre_accessions}</td>
                  <td className="code">{demande.type_accord || "—"}</td>
                  <td>
                    <span className={`pastille ${COULEUR_STATUT[demande.statut] || "pastille-neutre"}`}>
                      {demande.statut_libelle}
                    </span>
                  </td>
                  <td>
                    <button type="button" className="bouton bouton-secondaire"
                      style={{ height: 36 }} onClick={() => setOuverte(demande.id)}>
                      Ouvrir <Icone.Ouvrir size={16} />
                    </button>
                  </td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={8} style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
                  Aucune demande.
                </td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {ouverte && (
        <FicheDemande id={ouverte} peutValider={peut("sortirMateriel")}
          onFermer={() => setOuverte(null)}
          onChange={() => { recharger(); }} />
      )}
    </div>
  );
}

function FicheDemande({ id, peutValider, onFermer, onChange }) {
  const { donnees, chargement, recharger } = useApi(`/demandes/${id}/`);
  const [erreur, setErreur] = useState("");
  const [motif, setMotif] = useState("");
  const [bordereau, setBordereau] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function agir(action, corps = {}) {
    setErreur("");
    setEnvoi(true);
    try {
      await api.creer(`/demandes/${id}/${action}/`, corps);
      await recharger();
      onChange();
    } catch (probleme) {
      const details = probleme.details;
      setErreur(Array.isArray(details) ? details.join(" ") : probleme.message);
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <div role="dialog" aria-modal="true" aria-label="Demande de germoplasme"
      style={{ position: "fixed", inset: 0, background: "rgba(5,10,8,0.72)", display: "flex",
               alignItems: "center", justifyContent: "center", padding: 24, zIndex: 1900,
               overflowY: "auto" }}>
      <div className="panneau pile" style={{ gap: 18, width: "100%", maxWidth: 720, margin: "auto" }}>
        {chargement || !donnees ? (
          <p className="chargement">Chargement…</p>
        ) : (
          <>
            <div className="ligne" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
              <div className="pile" style={{ gap: 6 }}>
                <span className="etiquette">{donnees.reference}</span>
                <h2 style={{ fontSize: 26 }}>{donnees.nom_demandeur}</h2>
                <span style={{ color: "var(--texte-faible)", fontSize: 14 }}>
                  {donnees.institution || "Sans institution"} · {donnees.pays} · {donnees.courriel}
                </span>
              </div>
              <span className={`pastille ${COULEUR_STATUT[donnees.statut] || "pastille-neutre"}`}>
                {donnees.statut_libelle}
              </span>
            </div>

            <p style={{ margin: 0, color: "var(--texte-attenue)", lineHeight: 1.55 }}>
              {donnees.objet}
            </p>

            <div className="panneau" style={{ background: "var(--fond)", padding: 8 }}>
              <table className="tableau">
                <thead>
                  <tr><th>Accession</th><th>Nom</th><th>Lot servi</th><th>Demandé</th><th>Servi</th></tr>
                </thead>
                <tbody>
                  {donnees.lignes.map((ligne) => (
                    <tr key={ligne.id}>
                      <td className="code">{ligne.accession_numero}</td>
                      <td>{ligne.accession_nom || "—"}</td>
                      <td className="code">
                        {ligne.lot_code || <span style={{ color: "var(--corail-clair)" }}>à choisir</span>}
                      </td>
                      <td>{Number(ligne.quantite_demandee).toLocaleString("fr-FR")} {ligne.unite_libelle}</td>
                      <td>
                        {ligne.quantite_servie
                          ? `${Number(ligne.quantite_servie).toLocaleString("fr-FR")} ${ligne.unite_libelle}`
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="ligne" style={{ gap: 16, flexWrap: "wrap", padding: "12px 16px",
                 borderRadius: "var(--coin-element)", background: "var(--panneau-doux)" }}>
              <div className="pile" style={{ gap: 2 }}>
                <span className="etiquette">Régime proposé</span>
                <strong className="code">{donnees.accord_propose || "—"}</strong>
              </div>
              {donnees.numero_accord && (
                <div className="pile" style={{ gap: 2 }}>
                  <span className="etiquette">Accord généré</span>
                  <strong className="code" style={{ color: "var(--menthe)" }}>{donnees.numero_accord}</strong>
                </div>
              )}
              {donnees.decideur_nom && (
                <div className="pile" style={{ gap: 2 }}>
                  <span className="etiquette">Décidé par</span>
                  <strong>{donnees.decideur_nom}</strong>
                </div>
              )}
            </div>

            {donnees.motif_decision && (
              <p style={{ margin: 0, fontSize: 14, color: "var(--texte-attenue)" }}>
                Motif : {donnees.motif_decision}
              </p>
            )}

            {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

            {peutValider && ["DEPOSEE", "EN_EXAMEN"].includes(donnees.statut) && (
              <div className="pile" style={{ gap: 12, borderTop: "1px solid var(--trait)", paddingTop: 16 }}>
                <div className="pile" style={{ gap: 6 }}>
                  <label htmlFor="motif" style={{ fontSize: 14, fontWeight: 600 }}>
                    Motif (obligatoire en cas de refus)
                  </label>
                  <input id="motif" className="champ" value={motif}
                    onChange={(e) => setMotif(e.target.value)} />
                </div>
                <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
                  <button type="button" className="bouton" disabled={envoi}
                    onClick={() => agir("accepter", { motif })}>
                    <Icone.Valider size={18} /> Accepter et servir
                  </button>
                  <button type="button" className="bouton bouton-alerte" disabled={envoi}
                    onClick={() => agir("refuser", { motif })}>
                    <Icone.Refuser size={18} /> Refuser
                  </button>
                </div>
              </div>
            )}

            {peutValider && donnees.statut === "ACCEPTEE" && (
              <div className="ligne" style={{ gap: 10, flexWrap: "wrap",
                   borderTop: "1px solid var(--trait)", paddingTop: 16 }}>
                <label htmlFor="bordereau" className="invisible">Numéro de bordereau</label>
                <input id="bordereau" className="champ" style={{ width: 220 }}
                  placeholder="N° de bordereau" value={bordereau}
                  onChange={(e) => setBordereau(e.target.value)} />
                <button type="button" className="bouton" disabled={envoi}
                  onClick={() => agir("expedier", { bordereau })}>
                  <Icone.Expedier size={18} /> Marquer comme expédiée
                </button>
              </div>
            )}

            <button type="button" className="bouton bouton-secondaire"
              style={{ alignSelf: "flex-end" }} onClick={onFermer}>
              <Icone.Fermer size={18} /> Fermer
            </button>
          </>
        )}
      </div>
    </div>
  );
}
