import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useApi } from "../composants/useApi.js";
import CarteProduit from "./CarteProduit.jsx";
import { useDomaine } from "./domaine.jsx";
import { useLangue } from "./langue.jsx";
import { usePanier } from "./panier.js";

/* Les filtres portent sur ce qui décide d'un achat. Le domaine reste
   disponible, mais il ne dit rien à un paysan qui cherche une variété pour
   son champ : l'altitude, la durée du cycle et la tolérance, si.

   Deux rayons, parce que ce sont deux commerces. Le paysan qui achète de la
   semence choisit selon son terrain. L'exportateur qui achète de la vanille
   ou du cacao se moque de l'altitude et de la durée du cycle : il regarde le
   calibre, l'origine et le prix. Les trois filtres agronomiques disparaissent
   donc dans le rayon « cultures de rente » — mieux vaut pas de filtre qu'un
   filtre qui ne peut rien trouver. */
const ALTITUDES = [
  ["", "boutique.toutes_altitudes"],
  ["200", "Basse altitude — moins de 500 m"],
  ["800", "Moyenne — 500 à 1 000 m"],
  ["1400", "Hautes terres — 1 000 à 1 800 m"],
];

const CYCLES = [
  ["", "boutique.tous_cycles"],
  ["110", "boutique.cycle_court"],
  ["130", "boutique.cycle_moyen"],
];

const CRITERES = [
  ["", "boutique.tout_critere"],
  ["sécheresse", "Résister au manque d'eau"],
  ["froid", "Supporter le froid"],
  ["marché", "Vendre au marché"],
];

function libelle(t, cle) {
  return cle.startsWith("boutique.") ? t(cle) : cle;
}

export default function Boutique() {
  const [parametres, setParametres] = useSearchParams();
  const [saisie, setSaisie] = useState(parametres.get("search") || "");
  const { ajouter } = usePanier();
  const { t } = useLangue();
  const { domaine, actif, tous } = useDomaine();

  const altitude = parametres.get("altitude") || "";
  const cycleMax = parametres.get("cycle_max") || "";
  const critere = parametres.get("critere") || "";
  const recherche = parametres.get("search") || "";
  const filiere = parametres.get("filiere") || "";
  const rente = filiere === "RENTE";
  const regionNom = parametres.get("region_nom") || "";

  const { donnees, chargement, erreur } = useApi("/boutique/", {
    altitude: rente ? "" : altitude,
    cycle_max: rente ? "" : cycleMax,
    critere: rente ? "" : critere,
    search: recherche, ordering: "nom", domaine,
    accession__taxon__filiere: filiere,
  });

  function appliquer(nouveaux) {
    const fusion = { ...Object.fromEntries(parametres.entries()), ...nouveaux };
    Object.keys(fusion).forEach((cle) => !fusion[cle] && delete fusion[cle]);
    setParametres(fusion);
  }

  const actifs = [
    regionNom && ["region_nom", regionNom],
    rente && ["filiere", t("boutique.rayon_rente")],
    altitude && ["altitude", ALTITUDES.find(([v]) => v === altitude)?.[1] || `${altitude} m`],
    cycleMax && ["cycle_max", libelle(t, CYCLES.find(([v]) => v === cycleMax)?.[1] || "")],
    critere && ["critere", CRITERES.find(([v]) => v === critere)?.[1] || critere],
  ].filter(Boolean);

  return (
    <section className="site-section" style={{ paddingTop: 24 }}>
      <div className="site-largeur pile" style={{ gap: 26 }}>
        <div className="pile" style={{ gap: 8 }}>
          <h1 className="site-titre" style={{ fontSize: "clamp(34px, 3.7vw, 52px)" }}>
            {tous ? t("boutique.titre")
                  : t("domaine.rayon", { nom: t(`domaine.${actif.cle}`) })}
          </h1>
          <p style={{ margin: 0, fontSize: 17, color: "var(--encre-douce)", maxWidth: 660 }}>
            {t("boutique.intro")}
          </p>
        </div>

        <div className="ligne" style={{ gap: 8, flexWrap: "wrap" }} role="group"
             aria-label={t("boutique.rayon")}>
          {[["", "boutique.rayon_tout"], ["SEMENCE", "boutique.rayon_semence"],
            ["RENTE", "boutique.rayon_rente"]].map(([valeur, cle]) => (
            <button key={valeur || "tout"} type="button"
                    aria-pressed={filiere === valeur}
                    className={`site-domaine${filiere === valeur ? " actif" : ""}`}
                    onClick={() => appliquer({ filiere: valeur, altitude: "",
                                               cycle_max: "", critere: "" })}>
              {t(cle)}
            </button>
          ))}
        </div>

        <form className="site-bloc pile" style={{ gap: 12, padding: 16 }}
              onSubmit={(e) => { e.preventDefault(); appliquer({ search: saisie }); }}>
          {!rente && (
          <div className="site-grille site-grille-3" style={{ gap: 12 }}>
            <label className="pile" style={{ gap: 6 }}>
              <span className="site-etiquette">{t("boutique.filtre_altitude")}</span>
              <select className="site-champ" value={altitude}
                      onChange={(e) => appliquer({ altitude: e.target.value })}>
                {ALTITUDES.map(([valeur, cle]) => (
                  <option key={valeur} value={valeur}>{libelle(t, cle)}</option>
                ))}
              </select>
            </label>
            <label className="pile" style={{ gap: 6 }}>
              <span className="site-etiquette">{t("boutique.filtre_cycle")}</span>
              <select className="site-champ" value={cycleMax}
                      onChange={(e) => appliquer({ cycle_max: e.target.value })}>
                {CYCLES.map(([valeur, cle]) => (
                  <option key={valeur} value={valeur}>{libelle(t, cle)}</option>
                ))}
              </select>
            </label>
            <label className="pile" style={{ gap: 6 }}>
              <span className="site-etiquette">{t("boutique.filtre_critere")}</span>
              <select className="site-champ" value={critere}
                      onChange={(e) => appliquer({ critere: e.target.value })}>
                {CRITERES.map(([valeur, cle]) => (
                  <option key={valeur} value={valeur}>{libelle(t, cle)}</option>
                ))}
              </select>
            </label>
          </div>
          )}
          <div className="ligne" style={{ gap: 12, flexWrap: "wrap" }}>
            <input type="search" className="site-champ"
                   style={{ flex: "999 1 280px", width: "auto" }}
                   placeholder={t("boutique.rechercher")}
                   aria-label={t("boutique.rechercher")}
                   value={saisie} onChange={(e) => setSaisie(e.target.value)} />
            <button type="submit" className="site-bouton ambre" style={{ flex: "1 1 160px" }}>
              {t("boutique.bouton_rechercher")}
            </button>
          </div>
        </form>

        {actifs.length > 0 && (
          <div className="ligne" style={{ gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            {actifs.map(([cle, texte]) => (
              <button key={cle} type="button" className="site-pastille"
                      style={{ background: "var(--menthe-fond)", borderColor: "var(--menthe)",
                               color: "var(--menthe)", cursor: "pointer",
                               display: "inline-flex", alignItems: "center", gap: 8 }}
                      onClick={() => appliquer({ [cle]: "" })}>
                {texte}
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none"
                     stroke="currentColor" strokeWidth="3" aria-hidden="true">
                  <path d="M6 6l12 12M18 6L6 18" />
                </svg>
              </button>
            ))}
            <button type="button" className="site-lien-fiche"
                    onClick={() => setParametres({})}>
              {t("boutique.effacer_filtres")}
            </button>
          </div>
        )}

        {erreur && <p className="site-erreur">{erreur}</p>}
        {chargement && <p style={{ color: "var(--encre-faible)" }}>Chargement…</p>}

        {donnees && !chargement && (
          <>
            <span className="site-etiquette">
              {t("boutique.resultats", { n: donnees.count })}
            </span>
            <div className="site-grille site-grille-4">
              {donnees.results.map((produit) => (
                <CarteProduit key={produit.id} produit={produit} onAjouter={ajouter} />
              ))}
            </div>
            {donnees.results.length === 0 && (
              <p className="site-bloc" style={{ margin: 0, color: "var(--encre-faible)" }}>
                {t("boutique.aucun")}
              </p>
            )}
          </>
        )}
      </div>
    </section>
  );
}
