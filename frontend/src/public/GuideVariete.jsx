/* « Quelle variété pour mon champ ? » — trois questions, puis la boutique
   filtrée. La plupart des acheteurs ne connaissent pas les noms de variétés :
   ils connaissent leur région, leur saison et ce qu'ils attendent. Les
   réponses sont traduites en filtres que l'API sait appliquer. */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useLangue } from "./langue.jsx";

/* Altitude représentative de la région, pour croiser avec les bornes
   d'adaptation renseignées par les chercheurs. */
const REGIONS = [
  ["Vakinankaratra", 1500],
  ["Itasy", 1300],
  ["Analamanga", 1250],
  ["Amoron'i Mania", 1400],
  ["Haute Matsiatra", 1100],
  ["Alaotra-Mangoro", 800],
  ["Boeny", 100],
  ["Atsinanana", 50],
];

/* Chaque objectif devient un filtre réel, jamais une case inventée :
   le critère est cherché dans les atouts et tolérances des accessions. */
const OBJECTIFS = [
  ["peu_importe", "", ""],
  ["cycle_court", "110", ""],
  ["secheresse", "", "sécheresse"],
  ["froid", "", "froid"],
  ["marche", "", "marché"],
];

export default function GuideVariete() {
  const { t } = useLangue();
  const naviguer = useNavigate();
  const [region, setRegion] = useState(REGIONS[0][0]);
  const [objectif, setObjectif] = useState(OBJECTIFS[0][0]);

  function chercher(evenement) {
    evenement.preventDefault();
    const altitude = REGIONS.find(([nom]) => nom === region)?.[1];
    const [, cycleMax, critere] = OBJECTIFS.find(([cle]) => cle === objectif) || [];
    const parametres = new URLSearchParams();
    if (altitude !== undefined) parametres.set("altitude", String(altitude));
    if (cycleMax) parametres.set("cycle_max", cycleMax);
    if (critere) parametres.set("critere", critere);
    parametres.set("region_nom", region);
    naviguer(`/boutique?${parametres.toString()}`);
  }

  return (
    <form onSubmit={chercher} className="site-bloc pile" style={{ gap: 14, padding: 28 }}>
      <span className="site-etiquette" style={{ color: "var(--menthe)" }}>
        {t("guide.trois_questions")}
      </span>
      <h2 className="site-titre" style={{ fontSize: 27, lineHeight: 1.12 }}>
        {t("guide.titre")}
      </h2>
      <p style={{ margin: "0 0 4px", fontSize: 14.5, lineHeight: 1.5,
                  color: "var(--encre-faible)" }}>
        {t("guide.intro")}
      </p>

      <label className="pile" style={{ gap: 7 }}>
        <span style={{ fontSize: 13.5, fontWeight: 600, color: "var(--encre-douce)" }}>
          {t("guide.q_region")}
        </span>
        <select className="site-champ" value={region}
                onChange={(e) => setRegion(e.target.value)}>
          {REGIONS.map(([nom, altitude]) => (
            <option key={nom} value={nom}>{nom} — {altitude} m</option>
          ))}
        </select>
      </label>

      <label className="pile" style={{ gap: 7 }}>
        <span style={{ fontSize: 13.5, fontWeight: 600, color: "var(--encre-douce)" }}>
          {t("guide.q_objectif")}
        </span>
        <select className="site-champ" value={objectif}
                onChange={(e) => setObjectif(e.target.value)}>
          {OBJECTIFS.map(([cle]) => (
            <option key={cle} value={cle}>{t(`guide.objectif.${cle}`)}</option>
          ))}
        </select>
      </label>

      <button type="submit" className="site-bouton"
              style={{ background: "var(--menthe)", color: "var(--menthe-encre)",
                       boxShadow: "var(--relief)", height: 52 }}>
        {t("guide.chercher")}
      </button>
      <p style={{ margin: 0, fontSize: 13, lineHeight: 1.45, color: "var(--encre-faible)" }}>
        {t("guide.explication")}
      </p>
    </form>
  );
}
