/* Fiche détaillée d'une accession, côté catalogue scientifique.

   Deux publics se croisent ici : le chercheur qui veut le passeport et le
   régime de transfert, et l'acheteur qui veut commander. La fiche sert les
   deux, mais ne confond pas les deux chemins — une accession diffusée sous
   SMTA n'est pas un article de boutique.

   Ce qui est confidentiel le reste : l'API publique n'expose ni le lieu de
   collecte, ni les coordonnées GPS, ni le lot. Cette page n'y a pas accès. */
import { Link, useParams } from "react-router-dom";
import { useApi } from "../composants/useApi.js";
import { useLangue } from "./langue.jsx";
import { ariary } from "./panier.js";

function Rubrique({ titre, children }) {
  if (!children) return null;
  return (
    <div className="pile" style={{ gap: 3 }}>
      <span className="site-etiquette">{titre}</span>
      <span style={{ fontSize: 15.5, lineHeight: 1.5 }}>{children}</span>
    </div>
  );
}

function Ligne({ cle, valeur }) {
  if (!valeur && valeur !== 0) return null;
  return (
    <div className="ligne" style={{ justifyContent: "space-between", gap: 14,
         padding: "11px 0", borderBottom: "1px solid var(--bordure)" }}>
      <span style={{ color: "var(--encre-faible)", fontSize: 14.5 }}>{cle}</span>
      <strong style={{ fontSize: 15, textAlign: "right" }}>{valeur}</strong>
    </div>
  );
}

export default function FicheCatalogue() {
  const { numero } = useParams();
  const { t } = useLangue();
  const { donnees: accession, chargement, erreur } = useApi(`/catalogue/${numero}/`);

  if (chargement) return <p className="site-section site-largeur">Chargement…</p>;
  if (erreur || !accession) {
    return (
      <section className="site-section" style={{ paddingTop: 24 }}>
        <div className="site-largeur pile" style={{ gap: 12 }}>
          <p className="site-erreur">{erreur || t("fiche_cat.introuvable")}</p>
          <Link to="/catalogue">{t("fiche_cat.retour")}</Link>
        </div>
      </section>
    );
  }

  const produits = accession.produits || [];
  const altitude = (accession.altitude_min_m && accession.altitude_max_m)
    ? `${accession.altitude_min_m} – ${accession.altitude_max_m} m`
    : null;

  return (
    <section className="site-section" style={{ paddingTop: 20 }}>
      <div className="site-largeur pile" style={{ gap: 28 }}>
        <nav aria-label="Fil d'Ariane" style={{ fontSize: 14, color: "var(--encre-faible)" }}>
          <Link to="/catalogue">{t("nav.catalogue")}</Link> <span aria-hidden="true">›</span>{" "}
          <span style={{ color: "var(--encre-douce)" }}>{accession.numero}</span>
        </nav>

        <div className="ligne" style={{ gap: 32, alignItems: "flex-start", flexWrap: "wrap" }}>
          <div className="pile" style={{ flex: "999 1 460px", minWidth: 0, gap: 18 }}>
            <div className="pile" style={{ gap: 8 }}>
              <span className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                {accession.disponible_distribution
                  ? <span className="pastille pastille-menthe">{t("catalogue.disponible")}</span>
                  : <span className="pastille pastille-neutre">{t("catalogue.non_diffusee")}</span>}
                {accession.sous_smta && <span className="pastille pastille-ambre">SMTA</span>}
              </span>
              <h1 className="site-titre" style={{ fontSize: "clamp(32px, 3.6vw, 48px)" }}>
                {accession.nom_accession || accession.numero}
              </h1>
              <span style={{ fontSize: 17, color: "var(--encre-faible)", fontStyle: "italic" }}>
                {accession.taxon_nom}
                {accession.nom_malgache && ` — ${accession.nom_malgache}`}
              </span>
              <span className="code" style={{ fontSize: 15, color: "var(--encre-douce)" }}>
                {accession.numero}
              </span>
            </div>

            {accession.fiche_renseignee && (
              <div className="site-bloc pile" style={{ gap: 14 }}>
                <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                             fontWeight: 700 }}>{t("variete.agronomie")}</h2>
                <Rubrique titre={t("fiche.rendement")}>{accession.rendement}</Rubrique>
                <Rubrique titre={t("fiche.zones")}>{accession.zones_adaptees}</Rubrique>
                <Rubrique titre={t("fiche.atouts")}>{accession.atouts}</Rubrique>
                <Rubrique titre={t("fiche.tolerances")}>{accession.tolerances}</Rubrique>
              </div>
            )}

            {accession.conseils_culture && (
              <div className="site-bloc pile" style={{ gap: 10 }}>
                <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                             fontWeight: 700 }}>{t("variete.conduite")}</h2>
                <p style={{ margin: 0, fontSize: 15.5, lineHeight: 1.6 }}>
                  {accession.conseils_culture}
                </p>
              </div>
            )}

            <div className="site-bloc pile" style={{ gap: 10 }}>
              <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                           fontWeight: 700 }}>{t("fiche_cat.passeport")}</h2>
              <div className="pile" style={{ gap: 0 }}>
                <Ligne cle={t("fiche_cat.numero")} valeur={accession.numero} />
                <Ligne cle={t("catalogue.taxon")} valeur={accession.taxon_nom} />
                <Ligne cle={t("catalogue.culture")} valeur={accession.culture} />
                <Ligne cle={t("fiche_cat.nom_malgache")} valeur={accession.nom_malgache} />
                <Ligne cle={t("fiche_cat.statut_bio")}
                       valeur={accession.statut_biologique_libelle} />
                <Ligne cle={t("fiche_cat.pays")} valeur={accession.pays_origine} />
                <Ligne cle={t("catalogue.domaine")} valeur={accession.domaine_libelle} />
                <Ligne cle={t("fiche.jours_libelle")} valeur={accession.cycle_jours} />
                <Ligne cle={t("fiche_cat.altitude")} valeur={altitude} />
                <Ligne cle={t("fiche_cat.dose")}
                       valeur={accession.dose_par_hectare
                         ? `${Number(accession.dose_par_hectare)} kg/ha` : null} />
              </div>
              <p style={{ margin: 0, fontSize: 13.5, color: "var(--encre-faible)",
                          lineHeight: 1.5 }}>
                {t("fiche_cat.confidentiel")}
              </p>
            </div>
          </div>

          {/* Les deux chemins : acheter, ou demander sous accord. */}
          <aside className="pile" style={{ flex: "1 1 320px", minWidth: 0, gap: 16 }}>
            {produits.length > 0 ? (
              <div className="pile" style={{ gap: 14, background: "var(--menthe-fond)",
                   border: "1px solid var(--menthe)", borderRadius: "22px 22px 22px 6px",
                   padding: "20px 22px" }}>
                <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 21,
                             fontWeight: 700 }}>{t("fiche_cat.en_vente")}</h2>
                {produits.map((produit) => (
                  <div key={produit.id} className="pile" style={{ gap: 10,
                       paddingBottom: 12, borderBottom: "1px solid var(--bordure)" }}>
                    <span className="pile" style={{ gap: 2 }}>
                      <strong style={{ fontSize: 15.5 }}>{produit.conditionnement}</strong>
                      <span className="site-prix" style={{ color: "var(--ambre)",
                                                           fontSize: 24 }}>
                        {ariary(produit.prix)}
                      </span>
                      {produit.vente_au_poids && produit.prix_kilo && (
                        <span style={{ fontSize: 14, color: "var(--encre-douce)" }}>
                          {t("fiche_cat.ou_au_poids", {
                            prix: ariary(Math.round(Number(produit.prix_kilo))) })}
                        </span>
                      )}
                    </span>
                    <Link to={`/variete/${produit.id}`} className="site-bouton ambre"
                          style={{ height: 50 }}>
                      {produit.en_stock || produit.precommande
                        ? t("fiche_cat.commander") : t("produit.epuise")}
                    </Link>
                  </div>
                ))}
                <p style={{ margin: 0, fontSize: 13, color: "var(--encre-douce)",
                            lineHeight: 1.45 }}>
                  {t("fiche_cat.commander_aide")}
                </p>
              </div>
            ) : (
              <div className="site-bloc pile" style={{ gap: 10 }}>
                <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 21,
                             fontWeight: 700 }}>{t("fiche_cat.pas_en_vente")}</h2>
                <p style={{ margin: 0, fontSize: 15, lineHeight: 1.55,
                            color: "var(--encre-douce)" }}>
                  {t("fiche_cat.pas_en_vente_aide")}
                </p>
                <Link to="/boutique" className="site-bouton vide"
                      style={{ alignSelf: "flex-start" }}>
                  {t("accueil.toute_boutique")}
                </Link>
              </div>
            )}

            {accession.disponible_distribution && (
              <div className="site-bloc pile" style={{ gap: 10 }}>
                <h2 style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 20,
                             fontWeight: 700 }}>{t("catalogue.demander")}</h2>
                <p style={{ margin: 0, fontSize: 14.5, lineHeight: 1.55,
                            color: "var(--encre-douce)" }}>
                  {accession.sous_smta ? t("fiche_cat.smta") : t("fiche_cat.apa")}
                </p>
                <Link to="/catalogue#demander" style={{ fontSize: 15, fontWeight: 600 }}>
                  {t("fiche_cat.comment_demander")}
                </Link>
              </div>
            )}
          </aside>
        </div>
      </div>
    </section>
  );
}
