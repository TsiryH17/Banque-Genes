import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../api/client.js";
import { useAuth } from "../../api/Authentification.jsx";
import { useApi } from "../../composants/useApi.js";
import Simulateur from "./Simulateur.jsx";
import "./semences.css";
import * as Icone from "../../composants/Icones.jsx";
import { Puces, Tiroir, useApercu } from "../../composants/Page.jsx";
import { decrireDemandeSemence } from "../../composants/apercus.jsx";

/* Demandes de semence.

   Une demande n'est pas une commande de boutique : elle porte sur des tonnes,
   elle vise une campagne à venir, et on ne peut pas la servir sur stock. La
   réponse se calcule — c'est ce que fait le simulateur, avant qu'on engage
   quoi que ce soit. */

const STATUTS = [
  ["RECUE", "Reçue", "pastille-ambre"],
  ["ETUDE", "À l'étude", "pastille-ambre"],
  ["PLANIFIEE", "Planifiée", "pastille-violet"],
  ["EN_COURS", "En cours", "pastille-violet"],
  ["PARTIELLE", "Partielle", "pastille-corail"],
  ["LIVREE", "Livrée", "pastille-menthe"],
  ["REFUSEE", "Refusée", "pastille-neutre"],
  ["ABANDONNEE", "Abandonnée", "pastille-neutre"],
];

function classeStatut(code) {
  return STATUTS.find(([valeur]) => valeur === code)?.[2] || "pastille-neutre";
}

export default function DemandesSemence() {
  const naviguer = useNavigate();
  const apercu = useApercu({ libelle: "Voir la demande",
    decrire: (demande) => decrireDemandeSemence(demande, {
      peutPlanifier: peut("gererSemences"),
      planifier: async () => {
        const plan = await api.creer(`/demandes-semence/${demande.id}/planifier/`, {});
        naviguer(`/admin/semences/plans/${plan.id}`);
      } }) });
  const { peut } = useAuth();
  const [statut, setStatut] = useState("");
  const [formulaire, setFormulaire] = useState(false);
  const { donnees, chargement, erreur, recharger } = useApi("/demandes-semence/", { statut });

  return (
    <div className="pile" style={{ gap: 20 }}>
      {apercu.panneau}
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap",
                                      gap: 12 }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1>Demandes de semence</h1>
          <span className="etiquette">
            {donnees ? `${donnees.count} demande(s)` : "…"}
          </span>
        </div>
        {peut("gererSemences") && (
          <button type="button" className="bouton"
                  onClick={() => setFormulaire(true)}>
            <Icone.Ajouter size={18} /> Enregistrer une demande
          </button>
        )}
      </div>

      <Tiroir ouvert={formulaire} onFermer={() => setFormulaire(false)} largeur={620}
              titre="Nouvelle demande de semence"
              description="Qui demande quoi, combien, et pour quand. Le plan de
                           multiplication se calcule ensuite depuis la demande.">
        <NouvelleDemande onFait={() => { setFormulaire(false); recharger(); }} />
      </Tiroir>

      <Puces valeur={statut} onChange={setStatut} libelle="Filtrer les demandes"
             options={[["", "Toutes"], ...STATUTS.slice(0, 6).map(([code, libelle]) => [code, libelle])]} />

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="etiquette">Chargement…</p>}

      {donnees && (
        <div className="panneau" style={{ padding: 8, overflowX: "auto" }}>
          <table className="tableau" style={{ minWidth: 820 }}>
            <thead>
              <tr>
                <th>Demande</th>
                <th>Demandeur</th>
                <th>Variété</th>
                <th style={{ textAlign: "right" }}>Quantité</th>
                <th>Livraison</th>
                <th>Statut</th>
                <th>Plan</th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((demande, i, liste) => (
                <tr key={demande.id} {...apercu.ligne(demande, i, liste)}>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <span className="code" style={{ fontWeight: 600 }}>
                      {demande.numero}
                    </span>
                    <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                      campagne {demande.campagne}
                    </div>
                  </td>
                  <td>
                    <div className="pile" style={{ gap: 1 }}>
                      <span>{demande.demandeur}</span>
                      {demande.organisme && (
                        <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
                          {demande.organisme}
                        </span>
                      )}
                    </div>
                  </td>
                  <td>
                    <Link to={`/admin/accessions/${demande.accession}`} className="code">
                      {demande.accession_numero}
                    </Link>
                    {demande.accession_nom && (
                      <span style={{ fontSize: 12, color: "var(--texte-faible)" }}>
                        {" "}{demande.accession_nom}
                      </span>
                    )}
                  </td>
                  <td style={{ textAlign: "right", fontWeight: 600, whiteSpace: "nowrap" }}>
                    {Number(demande.quantite_kg).toLocaleString("fr-FR")} kg
                  </td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    {demande.date_livraison_souhaitee
                      ? new Date(demande.date_livraison_souhaitee)
                          .toLocaleDateString("fr-FR")
                      : "—"}
                  </td>
                  <td>
                    <span className={`pastille ${classeStatut(demande.statut)}`}>
                      {demande.statut_libelle}
                    </span>
                  </td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    {demande.plan_id ? (
                      <Link to={`/admin/semences/plans/${demande.plan_id}`}
                            className="code">{demande.plan_numero}</Link>
                    ) : demande.filiere === "RENTE" ? (
                      /* Une culture de rente ne se multiplie pas : on la sert
                         sur le stock du magasin. Proposer « Planifier » ici
                         revenait à offrir un bouton qui ne peut qu'échouer. */
                      <Link to="/admin/semences/rente"
                            style={{ fontSize: 13, fontWeight: 600 }}>
                        Vendre sur stock →
                      </Link>
                    ) : peut("validerPlan") ? (
                      <Planifier demande={demande} onFait={recharger} />
                    ) : (
                      <span style={{ color: "var(--texte-faible)" }}>—</span>
                    )}
                  </td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={7} style={{ color: "var(--texte-faible)" }}>
                  Aucune demande pour ce filtre.
                </td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Le simulateur sert ponctuellement, quand une demande arrive. Posé
          en permanence sous la liste, il doublait la hauteur de la page pour
          des gens venus consulter l'état des demandes. */}
      <details className="depliant">
        <summary>Simuler une demande avant de l'enregistrer</summary>
        <div className="depliant-corps pile" style={{ gap: 14 }}>
          <p style={{ margin: 0, color: "var(--texte-doux)", maxWidth: 740,
                      lineHeight: 1.55 }}>
            Combien de pré-base faut-il, sur quelle surface, et à quelle date
            semer pour livrer à temps ? Le calcul remonte de la quantité
            demandée jusqu'au stock, sans rien enregistrer.
          </p>
          <Simulateur />
        </div>
      </details>
    </div>
  );
}

function Planifier({ demande, onFait }) {
  const [enCours, setEnCours] = useState(false);
  const [probleme, setProbleme] = useState("");
  const naviguer = useNavigate();

  async function lancer() {
    setEnCours(true);
    setProbleme("");
    try {
      const plan = await api.creer(`/demandes-semence/${demande.id}/planifier/`, {});
      onFait();
      naviguer(`/admin/semences/plans/${plan.id}`);
    } catch (erreur) {
      setProbleme(erreur.message);
      setEnCours(false);
    }
  }

  return (
    <div className="pile" style={{ gap: 4 }}>
      <button type="button" className="bouton bouton-secondaire" disabled={enCours}
              onClick={lancer} style={{ height: 34, fontSize: 13 }}>
        {enCours ? "Calcul…" : "Planifier"}
      </button>
      {probleme && <span style={{ fontSize: 12, color: "var(--corail)" }}>{probleme}</span>}
    </div>
  );
}

function NouvelleDemande({ onFait }) {
  const { donnees: accessions } = useApi("/accessions/", { ordering: "numero", page_size: 500 });
  const { donnees: sites } = useApi("/sites/", { page_size: 200 });
  const annee = new Date().getFullYear();
  const [champs, setChamps] = useState({
    demandeur: "", organisme: "", telephone: "", courriel: "",
    accession: "", quantite_kg: "", campagne: String(annee + 1),
    date_livraison_souhaitee: "", site: "", priorite: "NORMALE", remarques: "",
  });
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);

  function changer(nom, valeur) {
    setChamps((actuels) => ({ ...actuels, [nom]: valeur }));
  }

  async function envoyer(evenement) {
    evenement.preventDefault();
    setEnCours(true);
    setProbleme("");
    const corps = Object.fromEntries(
      Object.entries(champs).filter(([, valeur]) => valeur !== ""));
    try {
      await api.creer("/demandes-semence/", corps);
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
          <span className="etiquette">Demandeur *</span>
          <input className="champ" required value={champs.demandeur}
                 onChange={(e) => changer("demandeur", e.target.value)} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Organisme</span>
          <input className="champ" value={champs.organisme}
                 onChange={(e) => changer("organisme", e.target.value)} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Téléphone</span>
          <input className="champ" value={champs.telephone}
                 onChange={(e) => changer("telephone", e.target.value)} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Courriel</span>
          <input className="champ" type="email" value={champs.courriel}
                 onChange={(e) => changer("courriel", e.target.value)} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Variété demandée *</span>
          <select className="champ" required value={champs.accession}
                  onChange={(e) => changer("accession", e.target.value)}>
            <option value="">—</option>
            {(accessions?.results || []).map((accession) => (
              <option key={accession.id} value={accession.id}>
                {accession.numero} — {accession.nom_accession || accession.taxon_nom}
              </option>
            ))}
          </select>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Quantité (kg) *</span>
          <input className="champ" type="number" min="0.01" step="0.01" required
                 value={champs.quantite_kg}
                 onChange={(e) => changer("quantite_kg", e.target.value)} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Campagne *</span>
          <input className="champ" required value={champs.campagne}
                 onChange={(e) => changer("campagne", e.target.value)} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Livraison souhaitée</span>
          <input className="champ" type="date" value={champs.date_livraison_souhaitee}
                 onChange={(e) => changer("date_livraison_souhaitee", e.target.value)} />
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Site porteur</span>
          <select className="champ" value={champs.site}
                  onChange={(e) => changer("site", e.target.value)}>
            <option value="">—</option>
            {(sites?.results || []).map((site) => (
              <option key={site.id} value={site.id}>{site.nom}</option>
            ))}
          </select>
        </label>
        <label className="pile" style={{ gap: 5 }}>
          <span className="etiquette">Priorité</span>
          <select className="champ" value={champs.priorite}
                  onChange={(e) => changer("priorite", e.target.value)}>
            <option value="NORMALE">Normale</option>
            <option value="HAUTE">Haute</option>
            <option value="STRATEGIQUE">Stratégique</option>
          </select>
        </label>
      </div>
      <label className="pile" style={{ gap: 5 }}>
        <span className="etiquette">Observations</span>
        <textarea className="champ" rows={2} value={champs.remarques}
                  onChange={(e) => changer("remarques", e.target.value)} />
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
