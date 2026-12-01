import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useApi } from "../composants/useApi.js";
import { useLangue } from "./langue.jsx";
import { ariary } from "./panier.js";

const DOMAINES = [
  ["", "boutique.tous_domaines"],
  ["VEGETAL", "domaine.cultures"],
  ["FORESTIER", "domaine.forets"],
  ["ANIMAL", "domaine.elevage"],
  ["AQUACOLE", "domaine.aquaculture"],
];

export default function CataloguePublic() {
  const [saisie, setSaisie] = useState("");
  const [recherche, setRecherche] = useState("");
  const [domaine, setDomaine] = useState("");
  const [page, setPage] = useState(1);
  const { t } = useLangue();
  const naviguer = useNavigate();

  const { donnees, chargement, erreur } = useApi("/catalogue/", {
    search: recherche, domaine, page,
  });

  return (
    <section className="site-section" style={{ paddingTop: 24 }}>
      <div className="site-largeur pile" style={{ gap: 26 }}>
        <div className="pile" style={{ gap: 8 }}>
          <span className="site-etiquette">{t("catalogue.espace")}</span>
          <h1 className="site-titre" style={{ fontSize: "clamp(34px, 3.7vw, 52px)" }}>{t("catalogue.titre")}</h1>
          <p style={{ margin: 0, fontSize: 17, color: "var(--encre-douce)", maxWidth: 720, lineHeight: 1.55 }}>
            {t("catalogue.intro")}
          </p>
        </div>

        <form className="site-bloc ligne" style={{ gap: 12, flexWrap: "wrap", padding: 16 }}
          onSubmit={(e) => { e.preventDefault(); setPage(1); setRecherche(saisie); }}>
          <input type="search" className="site-champ" style={{ flex: "1 1 280px", width: "auto" }}
            placeholder={t("catalogue.rechercher")}
            aria-label={t("catalogue.rechercher")}
            value={saisie} onChange={(e) => setSaisie(e.target.value)} />
          <label htmlFor="dom" className="invisible">Domaine</label>
          <select id="dom" className="site-champ" style={{ width: "auto" }}
            value={domaine} onChange={(e) => { setPage(1); setDomaine(e.target.value); }}>
            {DOMAINES.map(([valeur, libelle]) => (
              <option key={valeur} value={valeur}>{t(libelle)}</option>
            ))}
          </select>
          <button type="submit" className="site-bouton">{t("boutique.bouton_rechercher")}</button>
        </form>

        {erreur && <p className="site-erreur">{erreur}</p>}
        {chargement && <p style={{ color: "var(--encre-faible)" }}>Chargement…</p>}

        {donnees && !chargement && (
          <>
            <span className="site-etiquette">{t("catalogue.resultats", { n: donnees.count })}</span>
            <div className="site-bloc" style={{ padding: 8, overflowX: "auto" }}>
              <table className="tableau" style={{ minWidth: 760 }}>
                <thead>
                  <tr>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}>{t("catalogue.numero")}</th>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}>{t("catalogue.nom_local")}</th>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}>{t("catalogue.taxon")}</th>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}>{t("catalogue.culture")}</th>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}>{t("catalogue.domaine")}</th>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}>{t("catalogue.diffusion")}</th>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}>{t("catalogue.vente")}</th>
                    <th style={{ color: "var(--encre-faible)", borderColor: "var(--bordure)" }}><span className="invisible">{t("catalogue.action")}</span></th>
                  </tr>
                </thead>
                <tbody>
                  {donnees.results.map((accession) => (
                    <tr key={accession.numero} className="catalogue-ligne"
                        onClick={() => naviguer(`/catalogue/${accession.numero}`)}>
                      <td className="code" style={{ fontWeight: 600, borderColor: "var(--bordure)" }}>
                        <Link to={`/catalogue/${accession.numero}`}
                              onClick={(e) => e.stopPropagation()}>
                          {accession.numero}
                        </Link>
                      </td>
                      <td style={{ borderColor: "var(--bordure)" }}>
                        {accession.nom_accession || <span style={{ color: "var(--encre-faible)" }}>—</span>}
                      </td>
                      <td style={{ fontStyle: "italic", color: "var(--encre-douce)", borderColor: "var(--bordure)" }}>
                        {accession.taxon_nom}
                      </td>
                      <td style={{ borderColor: "var(--bordure)" }}>{accession.culture}</td>
                      <td style={{ borderColor: "var(--bordure)" }}>{accession.domaine_libelle}</td>
                      <td style={{ borderColor: "var(--bordure)" }}>
                        <span className="ligne" style={{ gap: 6, flexWrap: "wrap" }}>
                          {accession.disponible_distribution
                            ? <span className="pastille pastille-menthe">{t("catalogue.disponible")}</span>
                            : <span className="pastille pastille-neutre">{t("catalogue.non_diffusee")}</span>}
                          {accession.sous_smta && <span className="pastille pastille-ambre">SMTA</span>}
                        </span>
                      </td>
                      <td style={{ borderColor: "var(--bordure)", whiteSpace: "nowrap" }}>
                        {accession.produits?.length > 0 ? (
                          <span className="ligne" style={{ gap: 8 }}>
                            <span className="pastille pastille-ambre">
                              {t("catalogue.en_vente")}
                            </span>
                            <span style={{ fontSize: 14, color: "var(--encre-douce)" }}>
                              {ariary(accession.produits[0].prix)}
                            </span>
                          </span>
                        ) : (
                          <span style={{ color: "var(--encre-faible)" }}>—</span>
                        )}
                      </td>
                      <td style={{ borderColor: "var(--bordure)", textAlign: "right",
                                   whiteSpace: "nowrap" }}>
                        <Link to={`/catalogue/${accession.numero}`}
                              className="site-bouton vide"
                              style={{ height: 38, padding: "0 16px", fontSize: 14 }}
                              onClick={(e) => e.stopPropagation()}>
                          {t("catalogue.voir_fiche")}
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="ligne" style={{ gap: 12, justifyContent: "center" }}>
              <button type="button" className="site-bouton vide" disabled={!donnees.previous}
                onClick={() => setPage((n) => n - 1)}>Précédent</button>
              <span className="site-etiquette">Page {page}</span>
              <button type="button" className="site-bouton vide" disabled={!donnees.next}
                onClick={() => setPage((n) => n + 1)}>Suivant</button>
            </div>
          </>
        )}

        <div className="site-bloc pile" style={{ gap: 10 }}>
          <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 24, fontWeight: 700 }}>
            {t("catalogue.demander")}
          </h2>
          <p style={{ margin: 0, color: "var(--encre-douce)", lineHeight: 1.6 }}>
            {t("catalogue.demander_aide")}
          </p>
          <p style={{ margin: 0, color: "var(--encre-faible)", fontSize: 14 }}>
            {t("catalogue.contact")}
          </p>
        </div>
      </div>
    </section>
  );
}
