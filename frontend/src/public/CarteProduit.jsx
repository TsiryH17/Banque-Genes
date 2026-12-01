/* La carte produit. Elle ne se contente plus d'un nom et d'un prix : cycle,
   altitude et germination décident de l'achat et doivent se lire sans ouvrir
   la fiche. La carte entière mène à la page variété ; le bouton d'achat et le
   pas-à-pas restent des contrôles à part. */
import { useState } from "react";
import { Link } from "react-router-dom";
import { useLangue } from "./langue.jsx";
import { ariary, masse } from "./panier.js";

function PastilleEtat({ produit, t }) {
  const [classe, libelle] = produit.precommande
    ? ["precommande", t("produit.precommande")]
    : produit.en_stock ? ["stock", t("produit.en_stock")] : ["rupture", t("produit.epuise")];
  return <span className={`site-marqueur ${classe}`}>{libelle}</span>;
}

export function Vignette({ produit, t }) {
  const [casse, setCasse] = useState(false);
  if (produit.photo && !casse) {
    return <img src={produit.photo} alt={produit.nom} loading="lazy"
                onError={() => setCasse(true)} />;
  }
  return (
    <span className="site-image-vide">
      <svg width="54" height="66" viewBox="0 0 92 112" fill="none" aria-hidden="true">
        <path d="M46 108V40" stroke="var(--menthe)" strokeWidth="2.4" strokeOpacity="0.5" />
        <path d="M46 44c0-12 9-22 20-24-1 13-9 22-20 24zM46 44c0-12-9-22-20-24 1 13 9 22 20 24zM46 64c0-12 9-22 20-24-1 13-9 22-20 24zM46 64c0-12-9-22-20-24 1 13 9 22 20 24zM46 84c0-12 9-22 20-24-1 13-9 22-20 24zM46 84c0-12-9-22-20-24 1 13 9 22 20 24z"
              fill="var(--menthe)" fillOpacity="0.28" />
      </svg>
      {t("produit.photo_a_venir")}
    </span>
  );
}

/* Pas-à-pas réutilisé partout : carte, fiche, panier. */
export function PasAPas({ valeur, onChanger, min = 1, pas = 1, unite, libelle, max }) {
  const borne = (v) => {
    const nombre = Math.round(Number(v) || min);
    const bas = Math.max(min, nombre);
    return max ? Math.min(max, bas) : bas;
  };
  return (
    <span className="site-pas">
      <button type="button" aria-label={`Diminuer ${libelle}`}
              disabled={valeur <= min}
              onClick={() => onChanger(borne(valeur - pas))}>−</button>
      <input type="text" inputMode="numeric" aria-label={libelle} value={valeur}
             onChange={(e) => onChanger(borne(e.target.value.replace(/\D/g, "")))} />
      {unite && <span className="site-pas-unite">{unite}</span>}
      <button type="button" aria-label={`Augmenter ${libelle}`}
              onClick={() => onChanger(borne(valeur + pas))}>+</button>
    </span>
  );
}

export default function CarteProduit({ produit, onAjouter }) {
  const { t } = useLangue();
  const [sacs, setSacs] = useState(1);
  const indisponible = !produit.en_stock && !produit.precommande;
  const lien = `/variete/${produit.id}`;

  return (
    <article className="site-carte">
      <Link to={lien} className="site-image" aria-label={t("produit.fiche")}>
        <Vignette produit={produit} t={t} />
        <PastilleEtat produit={produit} t={t} />
      </Link>

      <div className="pile" style={{ padding: "0 8px 6px", gap: 10 }}>
        <h3 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 20, fontWeight: 700,
                     lineHeight: 1.15 }}>
          <Link to={lien} style={{ color: "var(--encre-texte)" }}>{produit.nom}</Link>
        </h3>

        {produit.resume?.length > 0 && (
          <ul className="site-pastilles">
            {produit.resume.map((pastille) => (
              <li key={pastille} className="site-pastille">{pastille}</li>
            ))}
          </ul>
        )}

        {produit.germination && (
          <p className="site-germination">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none"
                 stroke="var(--menthe)" strokeWidth="2.4" aria-hidden="true">
              <path d="M5 13l4.5 4.5L19 7" />
            </svg>
            {t("produit.germination", {
              taux: produit.germination.taux,
              date: new Date(produit.germination.date).toLocaleDateString("fr-FR"),
            })}
          </p>
        )}

        <div className="ligne" style={{ justifyContent: "space-between",
             alignItems: "flex-end", gap: 10, paddingTop: 2 }}>
          <span className="pile" style={{ gap: 0 }}>
            <span className="site-prix">{ariary(produit.prix)}</span>
            <span style={{ fontSize: 14, color: "var(--encre-faible)" }}>
              {produit.conditionnement}
            </span>
          </span>
          <span className="pile" style={{ gap: 1, textAlign: "right" }} aria-live="polite">
            <span style={{ fontSize: 13.5, color: "var(--encre-faible)" }}>
              {t("produit.au_total")}
            </span>
            <span style={{ fontSize: 16, fontWeight: 700, color: "var(--menthe)" }}>
              {masse(Math.round(Number(produit.quantite_par_unite || 0) * 1000 * sacs))}
            </span>
          </span>
        </div>

        <div className="ligne" style={{ gap: 8 }}>
          <PasAPas valeur={sacs} onChanger={setSacs} libelle={t("produit.nombre_sacs")} />
          <button type="button" className="site-bouton ambre"
                  style={{ flex: "1 1 auto", minWidth: 0, paddingInline: 12 }}
                  disabled={indisponible}
                  onClick={() => onAjouter(produit, sacs)}>
            {t("produit.ajouter_total", { total: ariary(produit.prix * sacs) })}
          </button>
        </div>

        {produit.vente_au_poids && produit.prix_kilo && (
          <Link to={lien} style={{ fontSize: 13, textAlign: "center" }}>
            {t("produit.au_poids_des", {
              min: masse(produit.quantite_min_g),
              prix: ariary(Math.round(Number(produit.prix_kilo))),
            })}
          </Link>
        )}
      </div>
    </article>
  );
}
