import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import BoutonFacture from "./BoutonFacture.jsx";
import { useLangue } from "./langue.jsx";
import { ariary } from "./panier.js";

const ETAPES = [
  ["ATTENTE_PAIEMENT", "etape.attente"],
  ["PAYEE", "etape.payee"],
  ["EN_PREPARATION", "etape.preparation"],
  ["PRETE", "etape.prete"],
  ["RETIREE", "etape.retiree"],
];

export default function Suivi() {
  const { t } = useLangue();
  const [numero, setNumero] = useState("");
  const [telephone, setTelephone] = useState("");
  const [commande, setCommande] = useState(null);
  const [erreur, setErreur] = useState("");
  const [recherche, setRecherche] = useState(false);

  async function chercher(evenement) {
    evenement.preventDefault();
    setErreur("");
    setCommande(null);
    setRecherche(true);
    try {
      setCommande(await api.lire(
        `/boutique/suivi/${encodeURIComponent(numero.trim())}/`,
        { telephone: telephone.trim() }));
    } catch (probleme) {
      setErreur(probleme.statut === 404 ? t("suivi.introuvable") : probleme.message);
    } finally {
      setRecherche(false);
    }
  }

  const rangActuel = ETAPES.findIndex(([code]) => code === commande?.statut);

  return (
    <section className="site-section" style={{ paddingTop: 24 }}>
      <div className="site-largeur pile" style={{ gap: 20, maxWidth: 760 }}>
        <div className="pile" style={{ gap: 8 }}>
          <h1 className="site-titre" style={{ fontSize: "clamp(34px, 3.4vw, 48px)" }}>{t("suivi.titre")}</h1>
          <p style={{ margin: 0, fontSize: 17, color: "var(--encre-douce)" }}>{t("suivi.intro")}</p>
        </div>

        <form className="site-bloc ligne" style={{ gap: 12, flexWrap: "wrap", padding: 20 }}
          onSubmit={chercher}>
          <div className="pile" style={{ gap: 6, flex: "1 1 220px" }}>
            <label htmlFor="numero" style={{ fontSize: 14, fontWeight: 600 }}>
              {t("suivi.numero")}
            </label>
            <input id="numero" className="site-champ" required placeholder="BC-2026-00001"
              value={numero} onChange={(e) => setNumero(e.target.value)} />
          </div>
          <div className="pile" style={{ gap: 6, flex: "1 1 220px" }}>
            <label htmlFor="tel" style={{ fontSize: 14, fontWeight: 600 }}>
              {t("panier.telephone")}
            </label>
            <input id="tel" className="site-champ" required placeholder="034 00 000 00"
              value={telephone} onChange={(e) => setTelephone(e.target.value)} />
          </div>
          <button type="submit" className="site-bouton" style={{ alignSelf: "flex-end" }}
            disabled={recherche}>
            {recherche ? t("suivi.recherche") : t("suivi.rechercher")}
          </button>
        </form>

        {erreur && <p className="site-erreur" role="alert">{erreur}</p>}

        {commande && (
          <div className="site-bloc pile" style={{ gap: 20 }}>
            <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
              <div className="pile" style={{ gap: 4 }}>
                <span className="site-etiquette">{t("suivi.commande")}</span>
                <strong className="code" style={{ fontSize: 20 }}>{commande.numero}</strong>
              </div>
              <div className="pile" style={{ gap: 4, alignItems: "flex-end" }}>
                <span className="site-etiquette">{t("panier.total")}</span>
                <strong style={{ fontFamily: "var(--titre)", fontSize: 26 }}>
                  {ariary(commande.total)}
                </strong>
              </div>
            </div>

            <ol style={{ listStyle: "none", margin: 0, padding: 0, display: "grid",
                 gridTemplateColumns: `repeat(${ETAPES.length}, minmax(0, 1fr))`, gap: 8 }}>
              {ETAPES.map(([code, cle], index) => {
                const atteinte = rangActuel >= index && rangActuel !== -1;
                return (
                  <li key={code} className="pile" style={{ gap: 8 }}>
                    <span aria-hidden="true" style={{ height: 6, borderRadius: 3,
                      background: atteinte ? "var(--menthe)" : "var(--surface-douce)" }} />
                    <span style={{ fontSize: 13, fontWeight: atteinte ? 700 : 400,
                                   color: atteinte ? "var(--encre-texte)" : "var(--encre-faible)" }}>
                      {t(cle)}
                    </span>
                  </li>
                );
              })}
            </ol>

            {commande.statut === "ANNULEE" && <p className="site-erreur">{t("suivi.annulee")}</p>}

            <div className="pile" style={{ gap: 10, borderTop: "1px solid var(--bordure)",
                 paddingTop: 16 }}>
              {commande.lignes.map((ligne) => (
                <div key={ligne.id} className="ligne" style={{ justifyContent: "space-between", gap: 10 }}>
                  <span>{ligne.quantite} × {ligne.produit_nom}
                    <span style={{ color: "var(--encre-faible)" }}> · {ligne.conditionnement}</span>
                  </span>
                  <strong>{ariary(ligne.montant)}</strong>
                </div>
              ))}
              {Number(commande.frais_livraison) > 0 && (
                <div className="ligne" style={{ justifyContent: "space-between", gap: 10 }}>
                  <span>{t("panier.frais")}
                    {commande.zone_nom && (
                      <span style={{ color: "var(--encre-faible)" }}> · {commande.zone_nom}</span>
                    )}
                  </span>
                  <strong>{ariary(commande.frais_livraison)}</strong>
                </div>
              )}
            </div>

            <div className="ligne" style={{ gap: 12, flexWrap: "wrap",
                 justifyContent: "space-between", alignItems: "center" }}>
              <p style={{ margin: 0, color: "var(--encre-faible)", fontSize: 14 }}>
                {t("suivi.retrait")} : {commande.retrait_libelle}
                {commande.site_retrait_nom && ` — ${commande.site_retrait_nom}`}
                {commande.adresse_livraison && ` — ${commande.adresse_livraison}`}
              </p>
              <BoutonFacture numero={commande.numero} telephone={telephone.trim()} variante="vide" />
            </div>
          </div>
        )}

        <Link to="/boutique" className="site-bouton vide" style={{ alignSelf: "flex-start" }}>
          {t("confirmation.retour")}
        </Link>
      </div>
    </section>
  );
}
