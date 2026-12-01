/* Vérification des paiements déclarés par les clients.

   File à gauche, dossier ouvert à droite. L'écart entre le montant déclaré
   et le montant attendu est calculé par le serveur et affiché en tête : la
   décision ne doit pas dépendre d'une soustraction faite de tête. */
import { useState } from "react";
import { api } from "../api/client.js";
import { useApi } from "../composants/useApi.js";

function ariary(montant) {
  return `${Number(montant).toLocaleString("fr-FR")} Ar`;
}

function etatDossier(paiement) {
  const ecart = Number(paiement.ecart);
  if (ecart !== 0) return { mot: "Écart", classe: "ambre" };
  if (!paiement.reference) return { mot: "Sans réf.", classe: "neutre" };
  return { mot: "Complet", classe: "menthe" };
}

export default function Paiements() {
  const [filtre, setFiltre] = useState("1");
  const { donnees, chargement, erreur, recharger } = useApi(
    "/paiements/", filtre === "1" ? { a_verifier: "1" } : { ordering: "-date" });
  const [ouvert, setOuvert] = useState(null);
  const [motif, setMotif] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [probleme, setProbleme] = useState(null);

  const dossiers = donnees?.results || [];
  const courant = dossiers.find((p) => p.id === ouvert) || dossiers[0] || null;

  async function decider(chemin, corps) {
    if (!courant) return;
    setProbleme(null);
    setEnCours(true);
    try {
      await api.creer(`/paiements/${courant.id}/${chemin}/`, corps || {});
      setMotif("");
      setOuvert(null);
      recharger?.();
    } catch (erreurApi) {
      setProbleme(erreurApi.message);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <div className="pile" style={{ gap: 18 }}>
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap",
                                      gap: 12, alignItems: "flex-end" }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1 style={{ margin: 0 }}>Paiements déclarés</h1>
          <p style={{ margin: 0, color: "var(--texte-attenue)" }}>
            Rapprochez la référence du relevé de l'opérateur avant de valider.
            Un client qui a payé attend sa confirmation.
          </p>
        </div>
        <div className="ligne" style={{ gap: 8 }}>
          <button type="button" className={filtre === "1" ? "bouton" : "bouton-secondaire"}
                  onClick={() => setFiltre("1")}>À vérifier</button>
          <button type="button" className={filtre === "0" ? "bouton" : "bouton-secondaire"}
                  onClick={() => setFiltre("0")}>Tous</button>
        </div>
      </div>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {probleme && <p className="message-erreur">{probleme}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {!chargement && dossiers.length === 0 && (
        <p className="panneau">Aucun paiement en attente de vérification.</p>
      )}

      {dossiers.length > 0 && (
        <div className="ligne" style={{ gap: 18, alignItems: "flex-start", flexWrap: "wrap" }}>
          <ul className="pile" style={{ flex: "0 0 280px", gap: 8, listStyle: "none",
                                        margin: 0, padding: 0 }}>
            {dossiers.map((paiement) => {
              const etat = etatDossier(paiement);
              const actif = courant?.id === paiement.id;
              return (
                <li key={paiement.id}>
                  <button type="button" onClick={() => setOuvert(paiement.id)}
                    style={{ width: "100%", textAlign: "left", font: "inherit",
                             cursor: "pointer", display: "flex", flexDirection: "column",
                             gap: 4, padding: "12px 14px", color: "var(--texte)",
                             borderRadius: "14px 14px 14px 4px",
                             background: actif ? "var(--panneau-doux)" : "var(--panneau)",
                             border: actif ? "2px solid var(--menthe)"
                                           : "1px solid var(--trait-fort)" }}>
                    <span className="ligne" style={{ justifyContent: "space-between", gap: 8 }}>
                      <strong style={{ fontSize: 15 }}>{paiement.commande_numero}</strong>
                      <span className={`pastille pastille-${etat.classe}`}>{etat.mot}</span>
                    </span>
                    <span style={{ fontSize: 13.5 }}>{paiement.client_nom}</span>
                    <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                      {paiement.mode_libelle} · {ariary(paiement.montant_attendu)}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>

          {courant && (
            <section className="panneau pile" style={{ flex: "1 1 420px", minWidth: 0, gap: 16 }}>
              <div className="ligne" style={{ justifyContent: "space-between", gap: 14,
                                              flexWrap: "wrap", alignItems: "flex-start" }}>
                <div className="pile" style={{ gap: 3 }}>
                  <h2 style={{ margin: 0 }}>{courant.commande_numero}</h2>
                  <span>{courant.client_nom} — {courant.client_telephone}</span>
                  <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                    Déclaré le {new Date(courant.date).toLocaleString("fr-FR")}
                  </span>
                </div>
                <div className="pile" style={{ gap: 2, alignItems: "flex-end" }}>
                  <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                    Montant attendu
                  </span>
                  <strong style={{ fontSize: 24, color: "var(--ambre)" }}>
                    {ariary(courant.montant_attendu)}
                  </strong>
                </div>
              </div>

              <div className="grille-paiement">
                <Case cle="Opérateur" valeur={courant.mode_libelle} />
                <Case cle="Référence" valeur={courant.reference || "—"} />
                <Case cle="Payé depuis" valeur={courant.numero_payeur || "—"} />
              </div>

              <p className={`bandeau-paiement ${etatDossier(courant).classe}`} style={{ margin: 0 }}>
                {Number(courant.ecart) !== 0
                  ? `Montant déclaré ${ariary(courant.montant)} — écart de `
                    + `${ariary(Math.abs(Number(courant.ecart)))} avec le montant attendu.`
                  : courant.reference
                    ? `Montant déclaré ${ariary(courant.montant)} — identique au montant attendu.`
                    : "Montant conforme, mais aucune référence : rapprochez la capture et le "
                      + "numéro payeur du relevé de l'opérateur."}
              </p>

              {courant.capture && (
                <a href={courant.capture} target="_blank" rel="noreferrer"
                   className="bouton-secondaire" style={{ alignSelf: "flex-start" }}>
                  Voir la capture d'écran
                </a>
              )}

              {courant.statut === "ATTENTE" ? (
                <div className="pile decision-paiement" style={{ gap: 10 }}>
                  <label className="pile" style={{ gap: 6 }}>
                    <span style={{ fontSize: 13.5, fontWeight: 600 }}>
                      Motif (obligatoire pour refuser ou demander une correction)
                    </span>
                    <input className="champ" value={motif}
                           placeholder="Transfert introuvable sur le relevé du 26/11"
                           onChange={(e) => setMotif(e.target.value)} />
                  </label>
                  <button type="button" className="bouton" disabled={enCours}
                          style={{ height: 52, fontSize: 16 }}
                          onClick={() => decider("valider")}>
                    Valider le paiement
                  </button>
                  <button type="button" className="bouton-secondaire" disabled={enCours || !motif.trim()}
                          onClick={() => decider("refuser", { motif, annuler_commande: false })}>
                    Demander une correction au client
                  </button>
                  <button type="button" className="bouton-alerte" disabled={enCours || !motif.trim()}
                          onClick={() => decider("refuser", { motif, annuler_commande: true })}>
                    Annuler la commande
                  </button>
                  <p style={{ margin: 0, fontSize: 13, color: "var(--texte-faible)",
                              lineHeight: 1.45 }}>
                    La validation passe la commande en « Payée ». Le refus et la demande de
                    correction sont inscrits au journal avec votre nom et le motif.
                  </p>
                </div>
              ) : (
                <p className="bandeau-paiement neutre" style={{ margin: 0 }}>
                  {courant.statut_libelle}
                  {courant.verifie_par_nom && ` — par ${courant.verifie_par_nom}`}
                  {courant.motif && ` · ${courant.motif}`}
                </p>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}

function Case({ cle, valeur }) {
  return (
    <div className="pile" style={{ gap: 2, background: "var(--panneau-doux)",
         border: "1px solid var(--trait)", borderRadius: 13, padding: "11px 13px" }}>
      <span style={{ fontSize: 12, textTransform: "uppercase", letterSpacing: "0.06em",
                     color: "var(--texte-faible)", fontWeight: 700 }}>{cle}</span>
      <strong style={{ fontSize: 16 }}>{valeur}</strong>
    </div>
  );
}
