import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client.js";
import { useAuth } from "../../api/Authentification.jsx";
import { useApi } from "../../composants/useApi.js";
import { nombre } from "./nombres.js";
import "./semences.css";
import * as Icone from "../../composants/Icones.jsx";
import { EnTetePage, Onglets, Puces, useApercu, useVue } from "../../composants/Page.jsx";
import { decrireProduitRente, decrireTransaction } from "../../composants/apercus.jsx";

/* Cultures de rente : cacao, vanille, café, girofle.

   Ces filières ne se multiplient pas. Il n'y a ni pré-base ni rangs : la
   récolte entre au magasin telle quelle, et la seule question qui vaille est
   commerciale — qu'est-ce qu'il reste, à quel rythme ça part, et combien a
   réellement été encaissé.

   D'où un écran bâti autour de l'encaissement, et non autour du stock : un
   stock important n'est un problème que si rien ne bouge, et une vente n'est
   acquise qu'une fois payée. Le reste à encaisser est donc le chiffre qui
   ouvre la page. */

const PERIODES = [
  [30, "30 jours"],
  [90, "3 mois"],
  [365, "12 mois"],
];

function ariary(valeur) {
  if (valeur == null) return "—";
  return `${nombre(valeur, 0)} Ar`;
}

function depuisJours(jours) {
  const date = new Date();
  date.setDate(date.getDate() - jours);
  return date.toISOString().slice(0, 10);
}

export default function CulturesRente() {
  const [vue, setVue] = useVue("produits");
  const { peut } = useAuth();
  const [jours, setJours] = useState(90);
  const { donnees, chargement, erreur, recharger } = useApi("/suivi-ventes/", {
    filiere: "RENTE", depuis: depuisJours(jours),
  });

  return (
    <div className="pile" style={{ gap: 26 }}>
      <EnTetePage titre="Cultures de rente"
                  description="Cacao, vanille, café, girofle — vendus sur stock, sans multiplication."
                  actions={<Puces valeur={jours} onChange={setJours} libelle="Période"
                                  options={PERIODES} />} />

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="etiquette">Chargement…</p>}

      {donnees && (
        <>
          <Encaissement totaux={donnees.totaux} periode={donnees.periode} />

          {/* Deux tableaux de quatre et vingt lignes l'un sous l'autre : on
              ne savait pas où s'arrêtait l'un et où commençait l'autre. */}
          <Onglets actif={vue} onChange={setVue} libelle="Vues des ventes" onglets={[
            { cle: "produits", libelle: "Produits et stock", Icone: Icone.Produit,
              compte: donnees.totaux.ruptures || null, signale: true },
            { cle: "transactions", libelle: "Transactions", Icone: Icone.Commande,
              compte: donnees.transactions.length },
          ]} />

          {vue === "produits" && (
            <TableauProduits produits={donnees.produits}
                             peutPublier={peut("publierProduit")}
                             onFait={recharger} />
          )}
          {vue === "transactions" && (
            <TableauTransactions transactions={donnees.transactions} />
          )}
        </>
      )}
    </div>
  );
}

/* La réponse : combien a été vendu, combien est réellement rentré.

   Vendu n'est pas encaissé. Une commande en attente de paiement peut encore
   échouer, et confondre les deux revient à annoncer un résultat qu'on n'a
   pas. La jauge montre l'écart. */
function Encaissement({ totaux, periode }) {
  const vendu = Number(totaux.chiffre_affaires);
  const encaisse = Number(totaux.encaisse);
  const reste = Number(totaux.reste_a_encaisser);
  const part = vendu > 0 ? Math.round(encaisse / vendu * 100) : 100;
  const complet = reste <= 0;
  const couleur = complet ? "var(--menthe)" : part >= 70 ? "var(--ambre)"
                                                         : "var(--corail)";
  const debut = new Date(periode.depuis).toLocaleDateString("fr-FR",
    { day: "numeric", month: "long", year: "numeric" });

  return (
    <div className={`reponse ${complet ? "tenue" : "menace"}`}>
      <div className="pile" style={{ gap: 10 }}>
        <span className="groupe-titre">Depuis le {debut}</span>
        <span className="reponse-chiffre" style={{ color: couleur }}>
          {ariary(encaisse)}
          <span className="sur"> encaissés sur {ariary(vendu)} vendus</span>
        </span>
      </div>

      <div className="pile" style={{ gap: 7 }}>
        <div className="jauge">
          <span className="jauge-part"
                style={{ width: `${Math.min(100, Math.max(2, part))}%`,
                         background: couleur, display: "block" }} />
        </div>
        <div className="jauge-reperes">
          <span>{part} % encaissés</span>
          <span>{totaux.commandes} commande(s) sur la période</span>
        </div>
      </div>

      <p className="reponse-detail">
        {complet ? (
          "Tout ce qui a été vendu sur la période est encaissé."
        ) : (
          <>
            <strong style={{ color: "var(--texte)" }}>
              {ariary(reste)} restent à encaisser.
            </strong>{" "}
            Une commande en attente de paiement peut encore échouer : tant
            qu'elle n'est pas confirmée, la vente n'est pas acquise.
          </>
        )}
      </p>
    </div>
  );
}

function TableauProduits({ produits, peutPublier, onFait }) {
  const apercu = useApercu({ libelle: "Voir le produit",
    decrire: (produit) => decrireProduitRente(produit, {
      peutPublier,
      basculer: async () => {
        await api.creer(`/produits/${produit.id}/publication/`, { publie: !produit.publie });
        onFait();
      } }) });
  if (produits.length === 0) {
    return (
      <p className="panneau" style={{ margin: 0, color: "var(--texte-faible)" }}>
        Aucun produit de rente. Marquez l'espèce comme « culture de rente »
        dans les référentiels, puis créez un lot commercial et son produit.
      </p>
    );
  }
  return (
    <div className="panneau" style={{ padding: 8, overflowX: "auto" }}>
      {apercu.panneau}
      <table className="tableau" style={{ minWidth: 820 }}>
        <thead>
          <tr>
            <th>Produit</th>
            <th style={{ textAlign: "right" }}>Stock</th>
            <th style={{ textAlign: "right" }}>Vendu</th>
            <th style={{ textAlign: "right" }}>Chiffre d'affaires</th>
            <th>Dernière vente</th>
            <th>En vente</th>
          </tr>
        </thead>
        <tbody>
          {produits.map((produit, i, liste) => (
            <tr key={produit.id} {...apercu.ligne(produit, i, liste)}>
              <td>
                <strong>{produit.nom}</strong>
                <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                  {/* L'espèce d'abord : sur dix-huit lignes, « Arabica des
                      hauts plateaux » ne dit pas de lui-même que c'est du
                      café, ni « Extra » que c'est de l'ylang-ylang. */}
                  {produit.espece && `${produit.espece} · `}
                  {produit.conditionnement}
                  {produit.accession_numero && ` · ${produit.accession_numero}`}
                </div>
              </td>
              <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                {produit.stock != null ? (
                  <>
                    <strong style={{ color: produit.en_stock ? "var(--texte)"
                                                             : "var(--corail)" }}>
                      {nombre(produit.stock, 2)} {produit.unite}
                    </strong>
                    <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                      {produit.unites_vendables} × {produit.conditionnement}
                    </div>
                  </>
                ) : (
                  <span style={{ color: "var(--corail)" }}>aucun lot</span>
                )}
              </td>
              <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                {Number(produit.quantite_vendue) > 0
                  ? `${nombre(produit.quantite_vendue, 2)} ${produit.unite || ""}`
                  : <span style={{ color: "var(--texte-faible)" }}>—</span>}
                {produit.commandes > 0 && (
                  <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                    {produit.commandes} commande(s)
                  </div>
                )}
              </td>
              <td style={{ textAlign: "right", whiteSpace: "nowrap",
                           fontWeight: 600 }}>
                {Number(produit.chiffre_affaires) > 0
                  ? ariary(produit.chiffre_affaires)
                  : <span style={{ color: "var(--texte-faible)", fontWeight: 400 }}>—</span>}
              </td>
              <td style={{ whiteSpace: "nowrap", fontSize: 13 }}>
                {produit.derniere_vente
                  ? new Date(produit.derniere_vente).toLocaleDateString("fr-FR")
                  : <span style={{ color: "var(--texte-faible)" }}>aucune</span>}
              </td>
              <td>
                <Publication produit={produit} peutPublier={peutPublier}
                             onFait={onFait} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* Publier ou retirer en un geste : c'est l'action la plus fréquente sur ces
   filières — la récolte arrive, on publie ; le stock s'épuise, on retire. */
function Publication({ produit, peutPublier, onFait }) {
  const [enCours, setEnCours] = useState(false);
  const [probleme, setProbleme] = useState("");

  async function basculer() {
    setEnCours(true);
    setProbleme("");
    try {
      await api.creer(`/produits/${produit.id}/publication/`,
                      { publie: !produit.publie });
      onFait();
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  if (!peutPublier) {
    return (
      <span className={`pastille ${produit.publie ? "pastille-menthe"
                                                  : "pastille-neutre"}`}>
        {produit.publie ? "En vente" : "Retiré"}
      </span>
    );
  }

  return (
    <div className="pile" style={{ gap: 4 }}>
      <button type="button" disabled={enCours} onClick={basculer}
              className={`bouton ${produit.publie ? "bouton-secondaire" : ""}`}
              style={{ height: 34, fontSize: 13 }}>
        {enCours ? "…" : produit.publie ? "Retirer de la vente" : "Mettre en vente"}
      </button>
      {!produit.en_stock && produit.publie && (
        <span style={{ fontSize: 12, color: "var(--corail)" }}>en rupture</span>
      )}
      {probleme && (
        <span style={{ fontSize: 12, color: "var(--corail)" }}>{probleme}</span>
      )}
    </div>
  );
}

function TableauTransactions({ transactions }) {
  const apercu = useApercu({ decrire: decrireTransaction, libelle: "Voir la vente" });
  if (transactions.length === 0) {
    return (
      <p className="panneau" style={{ margin: 0, color: "var(--texte-faible)" }}>
        Aucune vente sur la période.
      </p>
    );
  }
  return (
    <div className="panneau" style={{ padding: 8, overflowX: "auto" }}>
      {apercu.panneau}
      <table className="tableau" style={{ minWidth: 820 }}>
        <thead>
          <tr>
            <th>Date</th>
            <th>Commande</th>
            <th>Acheteur</th>
            <th>Produit</th>
            <th style={{ textAlign: "right" }}>Montant</th>
            <th>Paiement</th>
          </tr>
        </thead>
        <tbody>
          {transactions.map((ligne, i, liste) => {
            /* Rouge pour un paiement refusé, pas pour un paiement qui n'est
               pas encore arrivé : une commande du jour sans règlement est
               normale, et la peindre en rouge noie les vrais refus. */
            const paye = ligne.paiement_code === "CONFIRME";
            const refuse = ligne.paiement_code === "ECHOUE";
            return (
              <tr key={ligne.id} {...apercu.ligne(ligne, i, liste)}>
                <td style={{ whiteSpace: "nowrap", fontSize: 13 }}>
                  {new Date(ligne.date).toLocaleDateString("fr-FR")}
                </td>
                <td style={{ whiteSpace: "nowrap" }}>
                  <Link to={`/admin/commandes?numero=${ligne.commande_numero}`}
                        className="code">{ligne.commande_numero}</Link>
                  <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                    {ligne.statut_commande}
                  </div>
                </td>
                <td>{ligne.client}</td>
                <td style={{ fontSize: 13 }}>
                  {ligne.produit}
                  <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                    {/* « 2 × 120 kg » était faux : 120 kg est le total
                        prélevé, pas le contenu d'un sac. On dit donc le
                        conditionnement, puis le total entre parenthèses. */}
                    {ligne.au_poids
                      ? `${nombre(ligne.grammes, 0)} g au poids`
                      : `${ligne.quantite} × ${ligne.conditionnement} `
                        + `(${nombre(ligne.quantite_consommee, 2)} ${ligne.unite || ""})`}
                  </div>
                </td>
                <td style={{ textAlign: "right", fontWeight: 600,
                             whiteSpace: "nowrap" }}>
                  {ariary(ligne.montant)}
                </td>
                <td>
                  <span className={`pastille ${paye ? "pastille-menthe"
                    : refuse ? "pastille-corail" : "pastille-ambre"}`}>
                    {ligne.paiement === "Aucun" ? "En attente" : ligne.paiement}
                  </span>
                  {ligne.mode_paiement && (
                    <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                      {ligne.mode_paiement}
                    </div>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
