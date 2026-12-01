import { Link, Navigate, useLocation } from "react-router-dom";
import { useLangue } from "./langue.jsx";
import { ariary, masse } from "./panier.js";
import BoutonFacture from "./BoutonFacture.jsx";

export default function Confirmation() {
  const { state: commande } = useLocation();
  const { t } = useLangue();
  if (!commande) return <Navigate to="/boutique" replace />;

  return (
    <section className="site-section" style={{ paddingTop: 24 }}>
      <div className="site-largeur pile" style={{ gap: 20, maxWidth: 760 }}>
        <div className="site-bloc pile" style={{ gap: 18 }}>
          <span className="pastille pastille-menthe" style={{ alignSelf: "flex-start" }}>
            {t("confirmation.enregistree")}
          </span>
          <h1 className="site-titre" style={{ fontSize: "clamp(34px, 3.1vw, 44px)" }}>
            {t("confirmation.merci", { nom: commande.client_nom })}
          </h1>
          <p style={{ margin: 0, fontSize: 17, color: "var(--encre-douce)", lineHeight: 1.55 }}>
            {t("confirmation.numero_aide", { numero: commande.numero })}
          </p>

          <div style={{ borderTop: "1px solid var(--bordure)", paddingTop: 18 }} className="pile">
            {commande.lignes.map((ligne) => (
              <div key={ligne.id} className="ligne"
                style={{ justifyContent: "space-between", gap: 10, padding: "8px 0" }}>
                <span>
                  {ligne.au_poids ? masse(ligne.grammes) : `${ligne.quantite} ×`}{" "}
                  {ligne.produit_nom}
                  <span style={{ color: "var(--encre-faible)" }}>
                    {" · "}{ligne.au_poids ? t("panier.au_poids") : ligne.conditionnement}
                  </span>
                </span>
                <strong>{ariary(ligne.montant)}</strong>
              </div>
            ))}
            {Number(commande.frais_livraison) > 0 && (
              <div className="ligne" style={{ justifyContent: "space-between", gap: 10, padding: "8px 0" }}>
                <span>{t("panier.frais")}
                  {commande.zone_nom && (
                    <span style={{ color: "var(--encre-faible)" }}> · {commande.zone_nom}</span>
                  )}
                </span>
                <strong>{ariary(commande.frais_livraison)}</strong>
              </div>
            )}
          </div>

          <div className="ligne" style={{ justifyContent: "space-between", alignItems: "center",
               borderTop: "2px solid var(--bordure)", paddingTop: 16 }}>
            <span className="site-etiquette">{t("confirmation.total")}</span>
            <span style={{ fontFamily: "var(--titre)", fontSize: 34, fontWeight: 800 }}>
              {ariary(commande.total)}
            </span>
          </div>

          <dl style={{ margin: 0, display: "grid",
               gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 14 }}>
            <div>
              <dt className="site-etiquette">{t("confirmation.mode_retrait")}</dt>
              <dd style={{ margin: "4px 0 0" }}>
                {commande.retrait_libelle}
                {commande.site_retrait_nom && ` — ${commande.site_retrait_nom}`}
                {commande.adresse_livraison && ` — ${commande.adresse_livraison}`}
              </dd>
            </div>
            <div>
              <dt className="site-etiquette">{t("confirmation.etat")}</dt>
              <dd style={{ margin: "4px 0 0" }}>{commande.statut_libelle}</dd>
            </div>
          </dl>
        </div>

        <div className="site-bloc pile" style={{ gap: 10 }}>
          <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22, fontWeight: 700 }}>
            {t("confirmation.suite")}
          </h2>
          <p style={{ margin: 0, color: "var(--encre-douce)", lineHeight: 1.6 }}>
            {t("confirmation.suite_aide")}
          </p>
        </div>

        <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
          {commande.telephone && (
            <BoutonFacture numero={commande.numero} telephone={commande.telephone} />
          )}
          <Link to="/paiement" state={commande} className="site-bouton ambre">
            {t("confirmation.payer")}
          </Link>
          <Link to="/suivi" className="site-bouton">{t("confirmation.suivre")}</Link>
          <Link to="/boutique" className="site-bouton vide">{t("confirmation.retour")}</Link>
        </div>
      </div>
    </section>
  );
}
