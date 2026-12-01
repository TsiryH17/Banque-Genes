import { useEffect } from "react";
import { useLangue } from "./langue.jsx";
import { ariary } from "./panier.js";

/* Fiche variété : ce qu'un agriculteur a besoin de savoir avant d'acheter.
   Les rubriques vides ne s'affichent pas — une fiche à moitié remplie vaut
   mieux qu'une fiche pleine de tirets. */

function Rubrique({ titre, children }) {
  if (!children) return null;
  return (
    <div className="pile" style={{ gap: 3 }}>
      <span className="site-etiquette">{titre}</span>
      <p style={{ margin: 0, lineHeight: 1.55 }}>{children}</p>
    </div>
  );
}

export function liensPartage(produit, t) {
  const adresse = `${window.location.origin}/partage/produit/${produit.id}/`;
  const texte = `${produit.nom} — ${ariary(produit.prix)} · ${t("partage.accroche")}`;
  return {
    adresse,
    whatsapp: `https://wa.me/?text=${encodeURIComponent(`${texte}\n${adresse}`)}`,
    facebook: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(adresse)}`,
  };
}

export function BoutonsPartage({ produit }) {
  const { t } = useLangue();
  const { adresse, whatsapp, facebook } = liensPartage(produit, t);

  async function copier() {
    try {
      await navigator.clipboard.writeText(adresse);
      /* Retour discret : le libellé du bouton change un instant. */
      const bouton = document.getElementById(`copie-${produit.id}`);
      if (bouton) {
        const avant = bouton.textContent;
        bouton.textContent = t("partage.copie");
        setTimeout(() => { bouton.textContent = avant; }, 1800);
      }
    } catch { window.prompt(t("partage.copier"), adresse); }
  }

  return (
    <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
      <a className="site-partage whatsapp" href={whatsapp} target="_blank" rel="noreferrer">
        WhatsApp
      </a>
      <a className="site-partage" href={facebook} target="_blank" rel="noreferrer">
        Facebook
      </a>
      <button type="button" className="site-partage" id={`copie-${produit.id}`} onClick={copier}>
        {t("partage.copier")}
      </button>
    </div>
  );
}

export default function FicheVariete({ produit, onFermer }) {
  const { t } = useLangue();

  useEffect(() => {
    function touche(evenement) {
      if (evenement.key === "Escape") onFermer();
    }
    document.addEventListener("keydown", touche);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", touche);
      document.body.style.overflow = "";
    };
  }, [onFermer]);

  if (!produit) return null;
  const variete = produit.variete;

  return (
    <div className="site-voile" onClick={onFermer} role="presentation">
      <div className="site-fiche" role="dialog" aria-modal="true"
           aria-label={produit.nom} onClick={(e) => e.stopPropagation()}>
        <button type="button" className="site-fermer" onClick={onFermer}
                aria-label={t("fiche.fermer")}>×</button>

        <div className="pile" style={{ gap: 6 }}>
          <span className="site-etiquette">{produit.categorie_libelle}</span>
          <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 28, lineHeight: 1.1 }}>
            {produit.nom}
          </h2>
          <span style={{ color: "var(--encre-faible)", fontSize: 14 }}>
            {produit.conditionnement}
            {produit.origine && <> · {t("produit.origine")} <span className="code">{produit.origine}</span></>}
          </span>
        </div>

        {produit.photo && (
          <img className="site-fiche-photo" src={produit.photo} alt={produit.nom} />
        )}

        {produit.description && (
          <p style={{ lineHeight: 1.6, margin: 0 }}>{produit.description}</p>
        )}

        {variete ? (
          <div className="site-fiche-rubriques">
            {variete.cycle_jours && (
              <Rubrique titre={t("fiche.cycle")}>
                {t("fiche.jours", { n: variete.cycle_jours })}
              </Rubrique>
            )}
            <Rubrique titre={t("fiche.rendement")}>{variete.rendement}</Rubrique>
            <Rubrique titre={t("fiche.zones")}>{variete.zones_adaptees}</Rubrique>
            <Rubrique titre={t("fiche.atouts")}>{variete.atouts}</Rubrique>
            <Rubrique titre={t("fiche.tolerances")}>{variete.tolerances}</Rubrique>
            <Rubrique titre={t("fiche.conseils")}>{variete.conseils_culture}</Rubrique>
          </div>
        ) : (
          <p style={{ color: "var(--encre-faible)", margin: 0 }}>{t("fiche.a_venir")}</p>
        )}

        <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap",
             gap: 12, borderTop: "1px solid var(--site-trait)", paddingTop: 16 }}>
          <span className="site-prix">{ariary(produit.prix)}</span>
          <BoutonsPartage produit={produit} />
        </div>
      </div>
    </div>
  );
}
