import { useState } from "react";
import { api } from "../../api/client.js";
import { useAuth } from "../../api/Authentification.jsx";
import { useApi } from "../../composants/useApi.js";
import { nombre } from "./nombres.js";
import "./semences.css";
import * as Icone from "../../composants/Icones.jsx";
import { Puces, Tiroir, useApercu } from "../../composants/Page.jsx";
import { decrireBareme } from "../../composants/apercus.jsx";

/* Barèmes de multiplication.

   Tout le calcul de campagne repose sur deux chiffres par variété : la dose
   de semis et le rendement en semence. Le taux de multiplication s'en déduit
   — il n'est pas saisi, car saisir les trois garantirait qu'un jour les trois
   se contredisent.

   Deux portées : un barème d'espèce sert de valeur par défaut, un barème de
   variété le remplace. Le plus précis gagne. */

export default function Baremes() {
  const apercu = useApercu({ decrire: decrireBareme, libelle: "Voir le barème" });
  const { peut } = useAuth();
  const [formulaire, setFormulaire] = useState(false);
  const { donnees, chargement, erreur, recharger } = useApi("/baremes/");

  return (
    <div className="pile" style={{ gap: 20 }}>
      {apercu.panneau}
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap",
                                      gap: 12 }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1>Barèmes de multiplication</h1>
          <span className="etiquette">
            {donnees ? `${donnees.count} barème(s)` : "…"}
          </span>
        </div>
        {peut("validerPlan") && (
          <button type="button" className="bouton"
                  onClick={() => setFormulaire(true)}>
            <Icone.Ajouter size={18} /> Ajouter un barème
          </button>
        )}
      </div>

      <div className="panneau">
        <p style={{ margin: 0, color: "var(--texte-doux)", lineHeight: 1.6 }}>
          Un plan de campagne ne peut être calculé que pour une variété qui a
          un barème. Le taux de multiplication affiché est le rendement divisé
          par la dose de semis, moins les pertes au conditionnement : c'est le
          nombre de kilos que rend un kilo semé.
        </p>
      </div>

      <Tiroir ouvert={formulaire} onFermer={() => setFormulaire(false)} largeur={620}
              titre="Nouveau barème"
              description="Dose de semis, rendement et pertes : de quoi calculer le
                           taux de multiplication d'une espèce ou d'une variété.">
        <NouveauBareme onFait={() => { setFormulaire(false); recharger(); }} />
      </Tiroir>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="etiquette">Chargement…</p>}

      {donnees && (
        <div className="panneau" style={{ padding: 8, overflowX: "auto" }}>
          <table className="tableau" style={{ minWidth: 860 }}>
            <thead>
              <tr>
                <th>Portée</th><th>Variété ou espèce</th>
                <th style={{ textAlign: "right" }}>Dose de semis</th>
                <th style={{ textAlign: "right" }}>Rendement</th>
                <th style={{ textAlign: "right" }}>Pertes</th>
                <th style={{ textAlign: "right" }}>Taux</th>
                <th style={{ textAlign: "right" }}>Cycle</th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((bareme, i, liste) => (
                <tr key={bareme.id} {...apercu.ligne(bareme, i, liste)}>
                  <td>
                    <span className={`pastille ${bareme.portee === "accession"
                      ? "pastille-menthe" : "pastille-neutre"}`}>
                      {bareme.portee === "accession" ? "Variété" : "Espèce"}
                    </span>
                  </td>
                  <td className="code">
                    {bareme.accession_numero || bareme.taxon_nom}
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    {nombre(bareme.dose_semis_kg_ha)} kg/ha
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    {nombre(bareme.rendement_kg_ha)} kg/ha
                  </td>
                  <td style={{ textAlign: "right" }}>
                    {nombre(bareme.taux_perte_pourcent, 1)} %
                  </td>
                  <td style={{ textAlign: "right", fontWeight: 700, fontSize: 16 }}>
                    ×{nombre(bareme.facteur)}
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    {bareme.duree_cycle_jours} j
                  </td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={7} style={{ color: "var(--texte-faible)" }}>
                  Aucun barème. Sans barème, aucun plan ne peut être calculé.
                </td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function NouveauBareme({ onFait }) {
  const { donnees: accessions } = useApi("/accessions/", { ordering: "numero", page_size: 500 });
  const { donnees: taxons } = useApi("/taxons/", { page_size: 500 });
  const [portee, setPortee] = useState("taxon");
  const [champs, setChamps] = useState({
    accession: "", taxon: "", dose_semis_kg_ha: "", rendement_kg_ha: "",
    taux_perte_pourcent: "15", duree_cycle_jours: "120", remarques: "",
  });
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);

  const dose = Number(champs.dose_semis_kg_ha);
  const rendement = Number(champs.rendement_kg_ha);
  const perte = Number(champs.taux_perte_pourcent || 0);
  const facteur = dose > 0 && rendement > 0
    ? ((rendement / dose) * (100 - perte) / 100).toFixed(2) : null;

  async function envoyer(evenement) {
    evenement.preventDefault();
    setEnCours(true);
    setProbleme("");
    const corps = {
      dose_semis_kg_ha: champs.dose_semis_kg_ha,
      rendement_kg_ha: champs.rendement_kg_ha,
      taux_perte_pourcent: champs.taux_perte_pourcent,
      duree_cycle_jours: Number(champs.duree_cycle_jours),
      remarques: champs.remarques,
    };
    if (portee === "accession") corps.accession = Number(champs.accession);
    else corps.taxon = Number(champs.taxon);
    try {
      await api.creer("/baremes/", corps);
      onFait();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <form className="pile" style={{ gap: 14 }} onSubmit={envoyer}>
      <Puces valeur={portee} onChange={setPortee} libelle="Portée du barème"
             options={[["taxon", "Pour une espèce entière"],
                       ["accession", "Pour une variété précise"]]} />
      <div className="grille-formulaire">
        {portee === "accession" ? (
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Variété *</span>
            <select className="champ" required value={champs.accession}
                    onChange={(e) => setChamps({ ...champs, accession: e.target.value })}>
              <option value="">—</option>
              {(accessions?.results || []).map((accession) => (
                <option key={accession.id} value={accession.id}>
                  {accession.numero} — {accession.nom_accession || accession.taxon_nom}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Espèce *</span>
            <select className="champ" required value={champs.taxon}
                    onChange={(e) => setChamps({ ...champs, taxon: e.target.value })}>
              <option value="">—</option>
              {(taxons?.results || []).map((taxon) => (
                <option key={taxon.id} value={taxon.id}>
                  {taxon.nom_commun} — {taxon.genre} {taxon.espece}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Dose de semis (kg/ha) *</span>
          <input className="champ" type="number" min="0.01" step="0.01" required
                 value={champs.dose_semis_kg_ha}
                 onChange={(e) => setChamps({ ...champs,
                   dose_semis_kg_ha: e.target.value })} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Rendement en semence (kg/ha) *</span>
          <input className="champ" type="number" min="0.01" step="0.01" required
                 value={champs.rendement_kg_ha}
                 onChange={(e) => setChamps({ ...champs,
                   rendement_kg_ha: e.target.value })} />
          <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
            Semence utilisable, pas grain tout-venant.
          </span>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Pertes au conditionnement (%)</span>
          <input className="champ" type="number" min="0" max="95" step="0.5"
                 value={champs.taux_perte_pourcent}
                 onChange={(e) => setChamps({ ...champs,
                   taux_perte_pourcent: e.target.value })} />
          <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
            Tri, séchage, refus au contrôle de germination.
          </span>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Durée du cycle (jours)</span>
          <input className="champ" type="number" min="30" max="800"
                 value={champs.duree_cycle_jours}
                 onChange={(e) => setChamps({ ...champs,
                   duree_cycle_jours: e.target.value })} />
        </label>
      </div>

      {facteur && (
        <div className="panneau" style={{ margin: 0,
             borderColor: Number(facteur) > 1 ? "var(--menthe)" : "var(--corail)" }}>
          <strong>Taux de multiplication : ×{nombre(facteur)}</strong>
          <p style={{ margin: "6px 0 0", color: "var(--texte-doux)", lineHeight: 1.5 }}>
            {Number(facteur) > 1
              ? `Un kilo semé en rend ${nombre(facteur)}. Deux cultures suffisent donc à
                 passer de ${nombre(Math.ceil(10000 / facteur / facteur), 0)} kg
                 de pré-base à 10 tonnes.`
              : "Inférieur à 1 : multiplier ferait perdre de la semence. Vérifiez le rendement."}
          </p>
        </div>
      )}

      <label className="pile" style={{ gap: 5 }}>
        <span className="etiquette">Observations</span>
        <textarea className="champ" rows={2} value={champs.remarques}
                  onChange={(e) => setChamps({ ...champs, remarques: e.target.value })} />
      </label>
      {probleme && <p className="message-erreur">{probleme}</p>}
      <div className="ligne" style={{ gap: 10 }}>
        <button type="submit" className="bouton" disabled={enCours}>
          {enCours ? "Enregistrement…" : "Enregistrer"}
        </button>
      </div>
    </form>
  );
}
