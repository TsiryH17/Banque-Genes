import { Link, useNavigate } from "react-router-dom";
import { useApi } from "../composants/useApi.js";
import CarteProduit from "./CarteProduit.jsx";
import { DOMAINES as RAYONS, useDomaine } from "./domaine.jsx";
import GuideVariete from "./GuideVariete.jsx";
import { useLangue } from "./langue.jsx";
import { usePanier } from "./panier.js";

const DOMAINES = [
  ["VEGETAL", "cultures", "var(--menthe)", "var(--menthe-encre)"],
  ["FORESTIER", "forets", "var(--ambre)", "var(--ambre-encre)"],
  ["ANIMAL", "elevage", "var(--violet)", "#0e1037"],
  ["AQUACOLE", "aquaculture", "var(--corail)", "var(--corail-encre)"],
];

export default function Accueil() {
  /* Le domaine choisi en haut de page commande tout l'accueil : le titre,
     l'accroche, les produits mis en avant et le compteur. */
  const { domaine, actif, cle, choisir } = useDomaine();
  const { donnees } = useApi("/boutique/", { ordering: "nom", domaine });
  const { ajouter } = usePanier();
  const { t } = useLangue();
  const naviguer = useNavigate();
  const vedettes = donnees?.results?.slice(0, 4) || [];

  return (
    <>
      <section className="site-section" style={{ paddingTop: 8 }}>
        <div className="site-largeur">
          <div className="site-heros">
            <div className="site-heros-halo" aria-hidden="true" />
            <div className="site-heros-grille" style={{ position: "relative" }}>
              <div className="pile" style={{ gap: 24 }}>
                <span className="pastille pastille-ambre" style={{ alignSelf: "flex-start" }}>
                  {t("accueil.campagne")}
                </span>
                <h1 className="site-titre" style={{ fontSize: "clamp(40px, 5vw, 72px)" }}>
                  {t("accueil.titre1")}<br />{t(cle("titre"))}<br />
                  <span style={{ color: "var(--ambre)" }}>{t("accueil.titre3")}</span>
                </h1>
                <p style={{ margin: 0, fontSize: 19, lineHeight: 1.5,
                            color: "var(--encre-douce)", maxWidth: 520 }}>
                  {t(cle("intro"))}
                </p>
                <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
                  <Link to="/boutique" className="site-bouton ambre">
                    {t("accueil.voir_boutique")}
                  </Link>
                  <Link to="/catalogue" className="site-bouton"
                    style={{ background: "transparent", border: "1px solid var(--bordure-active)",
                             color: "var(--encre-texte)" }}>
                    {t("nav.catalogue")}
                  </Link>
                </div>
              </div>
              <div className="pile" style={{ gap: 14 }}>
                <GuideVariete />
                <div className="site-grille site-grille-3" style={{ gap: 10 }}>
                  <Chiffre valeur={donnees?.count ?? "—"} legende={t("accueil.produits")} />
                  <Chiffre valeur={String(RAYONS.length - 1)} legende={t("accueil.domaines")} />
                  <Chiffre valeur="1974" legende={t("accueil.depuis")} />
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="site-section" style={{ paddingTop: 80 }} aria-labelledby="h-dom">
        <div className="site-largeur pile" style={{ gap: 26 }}>
          <h2 id="h-dom" className="site-titre" style={{ fontSize: "clamp(30px, 3.4vw, 42px)" }}>
            {t("accueil.quatre_domaines")}
          </h2>
          <div className="site-grille site-grille-4">
            {DOMAINES.map(([code, nom, fond, encre], index) => {
              const choisi = domaine === code;
              return (
                <button key={code} type="button" aria-pressed={choisi}
                  onClick={() => { choisir(code); naviguer("/boutique"); }}
                  style={{ background: "var(--surface)", textAlign: "left",
                           border: choisi ? "2px solid var(--ambre)"
                                          : "1px solid var(--bordure)",
                           color: "var(--encre-texte)", font: "inherit", cursor: "pointer",
                           borderRadius: "26px 26px 26px 7px", padding: 26, minHeight: 210,
                           display: "flex", flexDirection: "column",
                           justifyContent: "space-between" }}>
                  <span className="ligne" style={{ justifyContent: "space-between",
                                                   alignItems: "flex-start", width: "100%" }}>
                    <span style={{ width: 46, height: 46, borderRadius: "15px 15px 15px 4px",
                                   background: fond, color: encre, display: "flex",
                                   alignItems: "center", justifyContent: "center",
                                   fontFamily: "var(--titre)", fontWeight: 800 }}>
                      {t(`domaine.${nom}`)[0]}
                    </span>
                    <span className="code" style={{ color: "var(--encre-faible)" }}>
                      {choisi ? t("accueil.rayon_choisi") : `0${index + 1}`}
                    </span>
                  </span>
                  <span className="pile" style={{ gap: 6 }}>
                    <span style={{ fontFamily: "var(--titre)", fontSize: 25, fontWeight: 700 }}>
                      {t(`domaine.${nom}`)}
                    </span>
                    <span style={{ fontSize: 15, color: "var(--encre-douce)", lineHeight: 1.45 }}>
                      {t(`domaine.${nom}_aide`)}
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </section>

      <section className="site-section" style={{ paddingTop: 80 }} aria-labelledby="h-prod">
        <div className="site-largeur pile" style={{ gap: 26 }}>
          <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
            <h2 id="h-prod" className="site-titre" style={{ fontSize: "clamp(30px, 3.4vw, 42px)" }}>
              {t("accueil.prets")}
            </h2>
            <Link to="/boutique" style={{ fontWeight: 700, fontSize: 15 }}>
              {t("accueil.toute_boutique")}
            </Link>
          </div>
          <div className="site-grille site-grille-4">
            {vedettes.map((produit) => (
              <CarteProduit key={produit.id} produit={produit} onAjouter={ajouter} />
            ))}
            {vedettes.length === 0 && (
              <p style={{ color: "var(--encre-faible)" }}>{t("accueil.aucun_produit")}</p>
            )}
          </div>
        </div>
      </section>

      <section className="site-section" style={{ paddingTop: 80 }} aria-labelledby="h-how">
        <div className="site-largeur pile" style={{ gap: 26 }}>
          <h2 id="h-how" className="site-titre" style={{ fontSize: "clamp(30px, 3.4vw, 42px)" }}>
            {t("accueil.commander_simple")}
          </h2>
          <ol className="site-grille site-grille-3" style={{ listStyle: "none", margin: 0, padding: 0 }}>
            {[1, 2, 3].map((rang) => (
              <li key={rang} className="site-bloc pile" style={{ gap: 12 }}>
                <span aria-hidden="true" style={{ fontFamily: "var(--titre)", fontSize: 56,
                                                  fontWeight: 800, lineHeight: 0.85,
                                                  color: "var(--ambre)" }}>{rang}</span>
                <span style={{ fontFamily: "var(--titre)", fontSize: 22, fontWeight: 700 }}>
                  {t(`accueil.etape${rang}`)}
                </span>
                <span style={{ fontSize: 16, color: "var(--encre-douce)", lineHeight: 1.5 }}>
                  {t(`accueil.etape${rang}_aide`)}
                </span>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="site-section" style={{ paddingTop: 80 }}>
        <div className="site-largeur" style={{ background: "var(--menthe)",
             color: "var(--menthe-encre)", borderRadius: "36px 36px 36px 9px",
             padding: "44px 48px", display: "flex", flexWrap: "wrap",
             justifyContent: "space-between", alignItems: "center", gap: 26 }}>
          <div className="pile" style={{ gap: 10, flex: "1 1 500px" }}>
            <span className="site-etiquette" style={{ color: "var(--menthe-encre)" }}>
              {t("accueil.chercheurs")}
            </span>
            <h2 className="site-titre" style={{ fontSize: "clamp(28px, 2.6vw, 36px)" }}>
              {t("accueil.chercheurs_titre")}
            </h2>
            <p style={{ margin: 0, fontSize: 17, lineHeight: 1.5, maxWidth: 620 }}>
              {t("accueil.chercheurs_aide")}
            </p>
          </div>
          <Link to="/catalogue" className="site-bouton"
            style={{ background: "var(--menthe-encre)", color: "var(--menthe)", height: 56 }}>
            {t("accueil.ouvrir_catalogue")}
          </Link>
        </div>
      </section>
    </>
  );
}

function Chiffre({ valeur, legende }) {
  return (
    <div className="pile" style={{ background: "var(--surface-douce)",
         borderRadius: "18px 18px 18px 5px", padding: 16, gap: 2 }}>
      <span style={{ fontFamily: "var(--titre)", fontSize: 24, fontWeight: 800,
                     color: "var(--ambre)" }}>{valeur}</span>
      <span style={{ fontSize: 12, color: "var(--encre-faible)" }}>{legende}</span>
    </div>
  );
}
