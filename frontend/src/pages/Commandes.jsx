import { useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import { useApi } from "../composants/useApi.js";
import { ariary } from "../public/panier.js";
import * as Icone from "../composants/Icones.jsx";
import { ligneOuvrante } from "../composants/Page.jsx";

const STATUTS = [
  ["", "Toutes"],
  ["ATTENTE_PAIEMENT", "En attente de paiement"],
  ["PAYEE", "Payées — à préparer"],
  ["EN_PREPARATION", "En préparation"],
  ["PRETE", "Prêtes"],
  ["RETIREE", "Retirées"],
  ["ANNULEE", "Annulées"],
];

const COULEUR = {
  ATTENTE_PAIEMENT: "pastille-ambre",
  PAYEE: "pastille-violet",
  EN_PREPARATION: "pastille-violet",
  PRETE: "pastille-menthe",
  RETIREE: "pastille-menthe",
  ANNULEE: "pastille-corail",
};

export default function Commandes() {
  const { peut } = useAuth();
  const [statut, setStatut] = useState("");
  const { donnees, chargement, erreur, recharger } = useApi("/commandes/", { statut });
  const { donnees: tableau } = useApi("/tableau-de-bord-ventes/");
  const [ouverte, setOuverte] = useState(null);

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1>Commandes</h1>
        <span className="etiquette">
          {donnees ? `${donnees.count} commande(s)` : "…"}
          {tableau?.a_preparer ? ` · ${tableau.a_preparer} à préparer` : ""}
        </span>
      </div>

      {tableau && (
        <div className="grille">
          <Vignette titre="À préparer" valeur={tableau.a_preparer} accent="var(--ambre)" />
          <Vignette titre="Prêtes" valeur={tableau.pretes} accent="var(--menthe)" />
          <Vignette titre="Clients" valeur={tableau.clients} />
          <Vignette titre="Encaissé" valeur={ariary(tableau.encaisse)} />
          {tableau.ruptures.length > 0 && (
            <div className="panneau" style={{ gridColumn: "span 12", borderColor: "var(--corail)" }}>
              <span className="etiquette" style={{ color: "var(--corail-clair)" }}>
                Produits publiés sans stock
              </span>
              <p style={{ margin: "8px 0 0" }}>{tableau.ruptures.join(" · ")}</p>
            </div>
          )}
        </div>
      )}

      <div className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}>
        <label htmlFor="statut" className="invisible">État</label>
        <select id="statut" className="champ" style={{ width: "auto" }}
          value={statut} onChange={(e) => setStatut(e.target.value)}>
          {STATUTS.map(([valeur, libelle]) => (
            <option key={valeur} value={valeur}>{libelle}</option>
          ))}
        </select>
        <p style={{ margin: 0, color: "var(--texte-faible)", fontSize: 14 }}>
          Le stock commercial n'est décrémenté qu'à la préparation.
        </p>
      </div>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <div className="panneau" style={{ padding: 8 }}>
          <table className="tableau">
            <thead>
              <tr>
                <th>Numéro</th><th>Client</th><th>Articles</th><th>Retrait</th>
                <th>Total</th><th>Date</th><th>État</th><th></th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((commande) => (
                <tr key={commande.id}
                    {...ligneOuvrante(() => setOuverte(commande.id), `Ouvrir la commande ${commande.numero}`)}>
                  <td className="code" style={{ fontWeight: 600 }}>{commande.numero}</td>
                  <td>{commande.client_nom}</td>
                  <td>{commande.nombre_articles}</td>
                  <td style={{ color: "var(--texte-attenue)" }}>
                    {commande.mode_retrait === "STATION" ? "Station" : "Livraison"}
                  </td>
                  <td style={{ fontWeight: 600 }}>{ariary(commande.total)}</td>
                  <td style={{ color: "var(--texte-faible)" }}>
                    {new Date(commande.date).toLocaleDateString("fr-FR")}
                  </td>
                  <td>
                    <span className={`pastille ${COULEUR[commande.statut] || "pastille-neutre"}`}>
                      {commande.statut_libelle}
                    </span>
                  </td>
                  <td>
                    <button type="button" className="bouton bouton-secondaire"
                      style={{ height: 36 }} onClick={() => setOuverte(commande.id)}>
                      Ouvrir <Icone.Ouvrir size={16} />
                    </button>
                  </td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={8} style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
                  Aucune commande.
                </td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {ouverte && (
        <FicheCommande id={ouverte} peutGerer={peut("gererVentes")}
          onFermer={() => setOuverte(null)} onChange={recharger} />
      )}
    </div>
  );
}

function Vignette({ titre, valeur, accent }) {
  return (
    <div className="panneau" style={{ gridColumn: "span 3", borderRadius: "var(--coin-bloc)", padding: 20 }}>
      <span className="etiquette">{titre}</span>
      <div style={{ fontFamily: "var(--titre)", fontSize: 30, fontWeight: 700, color: accent }}>
        {valeur}
      </div>
    </div>
  );
}

function FicheCommande({ id, peutGerer, onFermer, onChange }) {
  const { donnees, chargement, recharger } = useApi(`/commandes/${id}/`);
  const [erreur, setErreur] = useState("");
  const [mode, setMode] = useState("MVOLA");
  const [reference, setReference] = useState("");
  const [envoi, setEnvoi] = useState(false);

  async function agir(action, corps = {}) {
    setErreur("");
    setEnvoi(true);
    try {
      await api.creer(`/commandes/${id}/${action}/`, corps);
      await recharger();
      onChange();
    } catch (probleme) {
      const details = probleme.details;
      setErreur(Array.isArray(details) ? details.join(" ") : probleme.message);
    } finally {
      setEnvoi(false);
    }
  }

  const reste = donnees ? Number(donnees.total) - Number(donnees.montant_paye) : 0;

  return (
    <div role="dialog" aria-modal="true" aria-label="Commande"
      style={{ position: "fixed", inset: 0, background: "rgba(5,10,8,0.72)", display: "flex",
               alignItems: "center", justifyContent: "center", padding: 24, zIndex: 1900,
               overflowY: "auto" }}>
      <div className="panneau pile" style={{ gap: 18, width: "100%", maxWidth: 700, margin: "auto" }}>
        {chargement || !donnees ? (
          <p className="chargement">Chargement…</p>
        ) : (
          <>
            <div className="ligne" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
              <div className="pile" style={{ gap: 6 }}>
                <span className="etiquette">{donnees.numero}</span>
                <h2 style={{ fontSize: 26 }}>{donnees.client_nom}</h2>
              </div>
              <span className={`pastille ${COULEUR[donnees.statut] || "pastille-neutre"}`}>
                {donnees.statut_libelle}
              </span>
            </div>

            <div className="panneau" style={{ background: "var(--fond)", padding: 8 }}>
              <table className="tableau">
                <thead>
                  <tr><th>Produit</th><th>Conditionnement</th><th>Qté</th><th>Prix</th><th>Montant</th></tr>
                </thead>
                <tbody>
                  {donnees.lignes.map((ligne) => (
                    <tr key={ligne.id}>
                      <td>{ligne.produit_nom}</td>
                      <td style={{ color: "var(--texte-attenue)" }}>{ligne.conditionnement}</td>
                      <td>{ligne.quantite}</td>
                      <td>{ariary(ligne.prix_unitaire)}</td>
                      <td style={{ fontWeight: 600 }}>{ariary(ligne.montant)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="ligne" style={{ gap: 24, flexWrap: "wrap", padding: "14px 16px",
                 borderRadius: "var(--coin-element)", background: "var(--panneau-doux)" }}>
              <Montant libelle="Total" valeur={ariary(donnees.total)} />
              <Montant libelle="Encaissé" valeur={ariary(donnees.montant_paye)}
                accent={reste <= 0 ? "var(--menthe)" : undefined} />
              {reste > 0 && <Montant libelle="Reste à payer" valeur={ariary(reste)} accent="var(--ambre)" />}
              <Montant libelle="Retrait"
                valeur={donnees.mode_retrait === "STATION" ? "En station" : "Livraison"} />
            </div>

            {donnees.paiements.length > 0 && (
              <div className="pile" style={{ gap: 6 }}>
                <span className="etiquette">Paiements</span>
                {donnees.paiements.map((paiement) => (
                  <div key={paiement.id} className="ligne" style={{ justifyContent: "space-between", fontSize: 14 }}>
                    <span>
                      {paiement.mode_libelle}
                      {paiement.reference && <span className="code" style={{ color: "var(--texte-faible)" }}> · {paiement.reference}</span>}
                    </span>
                    <span className="ligne" style={{ gap: 10 }}>
                      <strong>{ariary(paiement.montant)}</strong>
                      <span className={`pastille ${paiement.statut === "CONFIRME" ? "pastille-menthe" : "pastille-ambre"}`}>
                        {paiement.statut === "CONFIRME" ? "Confirmé" : "En attente"}
                      </span>
                    </span>
                  </div>
                ))}
              </div>
            )}

            {erreur && <p className="message-erreur" role="alert">{erreur}</p>}

            {peutGerer && (
              <div className="pile" style={{ gap: 14, borderTop: "1px solid var(--trait)", paddingTop: 16 }}>
                {reste > 0 && donnees.statut !== "ANNULEE" && (
                  <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
                    <label htmlFor="mode" className="invisible">Mode de paiement</label>
                    <select id="mode" className="champ" style={{ width: "auto" }}
                      value={mode} onChange={(e) => setMode(e.target.value)}>
                      <option value="MVOLA">MVola</option>
                      <option value="ORANGE">Orange Money</option>
                      <option value="AIRTEL">Airtel Money</option>
                      <option value="VIREMENT">Virement</option>
                      <option value="AU_RETRAIT">Au retrait</option>
                    </select>
                    <label htmlFor="ref" className="invisible">Référence de transaction</label>
                    <input id="ref" className="champ" style={{ width: 200 }} placeholder="Référence"
                      value={reference} onChange={(e) => setReference(e.target.value)} />
                    <button type="button" className="bouton" disabled={envoi}
                      onClick={() => agir("paiement", { mode, montant: reste, reference })}>
                      <Icone.Encaisser size={18} /> Encaisser {ariary(reste)}
                    </button>
                  </div>
                )}

                <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
                  {donnees.statut === "PAYEE" && (
                    <button type="button" className="bouton" disabled={envoi}
                      onClick={() => agir("preparer")}>
                      <Icone.Preparer size={18} /> Préparer et sortir du stock
                    </button>
                  )}
                  {donnees.statut === "EN_PREPARATION" && (
                    <button type="button" className="bouton" disabled={envoi}
                      onClick={() => agir("marquer", { statut: "PRETE" })}>
                      <Icone.Terminer size={18} /> Marquer prête
                    </button>
                  )}
                  {donnees.statut === "PRETE" && (
                    <button type="button" className="bouton" disabled={envoi}
                      onClick={() => agir("marquer", { statut: "RETIREE" })}>
                      <Icone.Valider size={18} /> Marquer retirée
                    </button>
                  )}
                  {!["RETIREE", "ANNULEE"].includes(donnees.statut) && (
                    <button type="button" className="bouton bouton-alerte" disabled={envoi}
                      onClick={() => agir("marquer", { statut: "ANNULEE" })}>
                      Annuler
                    </button>
                  )}
                </div>
              </div>
            )}

            <div className="ligne" style={{ gap: 10, justifyContent: "flex-end" }}>
              <BoutonFacture commande={donnees} />
              <button type="button" className="bouton bouton-secondaire" onClick={onFermer}>
                <Icone.Fermer size={18} /> Fermer
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function BoutonFacture({ commande }) {
  const [occupe, setOccupe] = useState(false);
  const [erreur, setErreur] = useState(false);

  async function telecharger() {
    setOccupe(true);
    setErreur(false);
    try {
      await api.telecharger(`/commandes/${commande.id}/facture/`,
                            `facture_${commande.numero}.pdf`);
    } catch {
      setErreur(true);
    } finally {
      setOccupe(false);
    }
  }

  return (
    <button type="button" className="bouton bouton-secondaire" onClick={telecharger}
      disabled={occupe}>
      {occupe ? "…" : erreur ? "Échec, réessayer" : "Facture PDF"}
    </button>
  );
}

function Montant({ libelle, valeur, accent }) {
  return (
    <div className="pile" style={{ gap: 2 }}>
      <span className="etiquette">{libelle}</span>
      <strong style={{ fontSize: 18, color: accent }}>{valeur}</strong>
    </div>
  );
}
