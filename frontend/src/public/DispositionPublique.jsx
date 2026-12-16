import { Link, NavLink, Outlet } from "react-router-dom";
import * as Icone from "../composants/Icones.jsx";
import { BarreDomaines, FournisseurDomaine, useDomaine } from "./domaine.jsx";
import { useLangue } from "./langue.jsx";
import { usePanier } from "./panier.js";
import { BoutonTheme, FournisseurTheme, useTheme } from "./theme.jsx";
import "./public.css";

export default function DispositionPublique() {
  return (
    <FournisseurTheme>
      <FournisseurDomaine>
        <Pages />
      </FournisseurDomaine>
    </FournisseurTheme>
  );
}

function Pages() {
  const { nombre } = usePanier();
  const { langue, changer, t } = useLangue();
  const { theme } = useTheme();
  const { actif, tous } = useDomaine();

  return (
    <div className="site" data-theme={theme}>
      <header className="site-entete">
        <div className="site-entete-interieur">
          <Link to="/" className="site-marque">
            <span className="site-logo">
              <img src="/logo-fofifa.png" alt="FOFIFA" />
            </span>
            <span className="pile" style={{ lineHeight: 1.15 }}>
              <span style={{ fontFamily: "var(--titre)", fontWeight: 800, fontSize: 21,
                             letterSpacing: "-0.01em" }}>FOFIFA</span>
              <span className="site-etiquette">
                {tous ? t("marque.sous_titre")
                      : t("domaine.rayon", { nom: t(`domaine.${actif.cle}`) })}
              </span>
            </span>
          </Link>

          <nav className="site-nav" aria-label={t("nav.accueil")}>
            <NavLink to="/" end className={({ isActive }) => (isActive ? "actif" : "")}>
              {t("nav.accueil")}
            </NavLink>
            <NavLink to="/boutique" className={({ isActive }) => (isActive ? "actif" : "")}>
              {t("nav.boutique")}
            </NavLink>
            <NavLink to="/catalogue" className={({ isActive }) => (isActive ? "actif" : "")}>
              {t("nav.catalogue")}
            </NavLink>
            <NavLink to="/suivi" className={({ isActive }) => (isActive ? "actif" : "")}>
              {t("nav.suivi")}
            </NavLink>
          </nav>

          <div className="ligne" style={{ gap: 10 }}>
            <div role="group" aria-label="Langue / Fiteny" className="ligne"
              style={{ gap: 2, background: "var(--surface-douce)", borderRadius: 999, padding: 4 }}>
              {[["fr", "FR"], ["mg", "MG"]].map(([code, etiquette]) => (
                <button key={code} type="button" aria-pressed={langue === code}
                  onClick={() => changer(code)}
                  style={{
                    minWidth: 40, height: 38, border: 0, borderRadius: 999,
                    background: langue === code ? "var(--contraste)" : "transparent",
                    color: langue === code ? "var(--sur-contraste)" : "var(--encre-texte)",
                    font: "inherit", fontSize: 13,
                    fontWeight: langue === code ? 700 : 400, cursor: "pointer",
                  }}>
                  {etiquette}
                </button>
              ))}
            </div>

            <BoutonTheme />

            <Link to="/panier" className="site-panier">
              <Icone.Commande width={18} height={18} />
              {t("nav.panier")}
              {nombre > 0 && <span className="site-panier-compteur">{nombre}</span>}
            </Link>
          </div>
        </div>
      </header>

      <BarreDomaines />

      <main className="site-corps">
        <Outlet />
      </main>

      <footer className="site-pied">
        <div className="site-pied-interieur">
          <div className="pile" style={{ gap: 10 }}>
            <span style={{ fontFamily: "var(--titre)", fontWeight: 800, fontSize: 26,
                           color: "var(--encre-texte)" }}>FOFIFA</span>
            <span style={{ lineHeight: 1.5 }}>{t("pied.institution")}</span>
          </div>
          <div className="pile" style={{ gap: 9 }}>
            <span className="site-etiquette" style={{ color: "var(--encre-faible)" }}>
              {t("pied.boutique")}
            </span>
            <Link to="/boutique">{t("pied.tous_produits")}</Link>
            <Link to="/suivi">{t("nav.suivi")}</Link>
            <Link to="/panier">{t("pied.mon_panier")}</Link>
          </div>
          <div className="pile" style={{ gap: 9 }}>
            <span className="site-etiquette" style={{ color: "var(--encre-faible)" }}>
              {t("pied.recherche")}
            </span>
            <Link to="/catalogue">{t("pied.accessions")}</Link>
            <Link to="/catalogue">{t("catalogue.demander")}</Link>
          </div>
          <div className="pile" style={{ gap: 9 }}>
            <span className="site-etiquette" style={{ color: "var(--encre-faible)" }}>
              {t("pied.contact")}
            </span>
            <span>[Adresse]</span>
            <span>[Téléphone] · [E-mail]</span>
            <Link to="/admin">{t("pied.espace_interne")}</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
