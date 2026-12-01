/* Page complète d'une variété : galerie, traçabilité, agronomie, et le
   sélecteur de quantité. Une page, pas une fenêtre en surimpression : elle
   se partage, se met en favori, et les moteurs de recherche la lisent. */
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useApi } from "../composants/useApi.js";
import { Vignette } from "./CarteProduit.jsx";
import { useLangue } from "./langue.jsx";
import { ariary, masse, usePanier } from "./panier.js";

const DENSITE_DEFAUT = 60;

function Rubrique({ titre, children }) {
  if (!children) return null;
  return (
    <div className="pile" style={{ gap: 3 }}>
      <span className="site-etiquette">{titre}</span>
      <span style={{ fontSize: 15.5, lineHeight: 1.5 }}>{children}</span>
    </div>
  );
}

function Traceur({ cle, valeur, note }) {
  if (!valeur) return null;
  return (
    <div className="pile" style={{ gap: 5, borderTop: "2px solid var(--ambre)",
                                   paddingTop: 14 }}>
      <span className="site-etiquette">{cle}</span>
      <span style={{ fontFamily: "var(--titre)", fontWeight: 800, fontSize: 22,
                     lineHeight: 1.15 }}>{valeur}</span>
      {note && <span style={{ fontSize: 13.5, color: "var(--encre-faible)",
                              lineHeight: 1.4 }}>{note}</span>}
    </div>
  );
}

export default function Variete() {
  const { id } = useParams();
  const { t } = useLangue();
  const { ajouter, ajouterPoids } = usePanier();
  const { donnees: produit, chargement, erreur } = useApi(`/boutique/${id}/`);

  const [mode, setMode] = useState("sacs");
  const [surface, setSurface] = useState("1");
  const [sacs, setSacs] = useState(1);
  const [grammes, setGrammes] = useState(500);

  if (chargement) return <p className="site-section site-largeur">Chargement…</p>;
  if (erreur || !produit) {
    return (
      <section className="site-section">
        <div className="site-largeur pile" style={{ gap: 12 }}>
          <p className="site-erreur">{erreur || t("variete.introuvable")}</p>
          <Link to="/boutique">{t("variete.retour_boutique")}</Link>
        </div>
      </section>
    );
  }

  const variete = produit.variete;
  const parSac = Number(produit.quantite_par_unite || 0);
  const densite = Number(variete?.dose_par_hectare) || DENSITE_DEFAUT;
  const prixKilo = Number(produit.prix_kilo || 0);
  const minimum = produit.quantite_min_g || 100;
  const pas = produit.pas_g || 50;

  const hectares = Number(String(surface).replace(",", ".")) || 0;
  const sacsPourSurface = Math.max(1, Math.ceil((hectares * densite) / (parSac || 1)));
  const sacsRetenus = mode === "surface" ? sacsPourSurface : sacs;

  function ajouterAuPanier() {
    if (mode === "poids") ajouterPoids(produit, grammes);
    else ajouter(produit, sacsRetenus);
  }

  const resultat = mode === "poids"
    ? `${masse(grammes)} — ${ariary(Math.round((prixKilo * grammes) / 1000))}`
    : mode === "surface"
      ? `${masse(Math.round(hectares * densite * 1000))} — ${t("variete.soit_sacs", { n: sacsPourSurface })}`
      : `${masse(Math.round(parSac * 1000 * sacs))} — ${(parSac * sacs / densite).toFixed(2)} ha`;

  const montant = mode === "poids"
    ? Math.round((prixKilo * grammes) / 1000)
    : Number(produit.prix) * sacsRetenus;

  return (
    <section className="site-section" style={{ paddingTop: 20 }}>
      <div className="site-largeur pile" style={{ gap: 28 }}>
        <nav aria-label="Fil d'Ariane" style={{ fontSize: 14, color: "var(--encre-faible)" }}>
          <Link to="/boutique">{t("nav.boutique")}</Link> <span aria-hidden="true">›</span>{" "}
          <span style={{ color: "var(--encre-douce)" }}>{produit.nom}</span>
        </nav>

        <div className="ligne" style={{ gap: 32, alignItems: "flex-start", flexWrap: "wrap" }}>
          <div className="pile" style={{ flex: "1 1 400px", minWidth: 0, gap: 12 }}>
            <div className="site-image" style={{ borderRadius: "24px 24px 24px 7px" }}>
              <Vignette produit={produit} t={t} />
            </div>
          </div>

          <div className="pile" style={{ flex: "1 1 380px", minWidth: 0, gap: 18 }}>
            <div className="pile" style={{ gap: 7 }}>
              <span className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                <span className="site-pastille"
                      style={{ background: "var(--menthe-fond)", borderColor: "var(--menthe)",
                               color: "var(--menthe)" }}>
                  {produit.en_stock ? t("produit.en_stock")
                    : produit.precommande ? t("produit.precommande") : t("produit.epuise")}
                </span>
                {produit.origine && (
                  <span className="site-pastille">{t("produit.origine")} {produit.origine}</span>
                )}
              </span>
              <h1 className="site-titre" style={{ fontSize: "clamp(34px, 4vw, 52px)" }}>
                {variete?.nom || produit.nom}
              </h1>
              {produit.categorie_libelle && (
                <span style={{ fontSize: 16, color: "var(--encre-faible)" }}>
                  {produit.categorie_libelle} · {produit.conditionnement}
                </span>
              )}
            </div>

            {produit.resume?.length > 0 && (
              <ul className="site-pastilles">
                {produit.resume.map((p) => <li key={p} className="site-pastille">{p}</li>)}
              </ul>
            )}

            {/* Achat : trois entrées pour une même quantité. */}
            <div className="pile" style={{ gap: 14, background: "var(--menthe-fond)",
                 border: "1px solid var(--menthe)", borderRadius: "22px 22px 22px 6px",
                 padding: "20px 22px" }}>
              <div className="ligne" style={{ justifyContent: "space-between",
                   alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
                <span className="site-prix" style={{ color: "var(--ambre)" }}>
                  {ariary(produit.prix)}
                  <span style={{ fontSize: 15, fontWeight: 600,
                                 color: "var(--encre-douce)" }}> {produit.conditionnement}</span>
                </span>
                {produit.vente_au_poids && prixKilo > 0 && (
                  <span style={{ fontSize: 15, color: "var(--encre-douce)" }}>
                    {ariary(Math.round(prixKilo))}/kg {t("variete.au_poids_suffixe")}
                  </span>
                )}
              </div>

              <div className="site-onglets" role="group" aria-label={t("variete.mode_saisie")}>
                <button type="button" aria-pressed={mode === "surface"}
                        onClick={() => setMode("surface")}>{t("produit.par_surface")}</button>
                <button type="button" aria-pressed={mode === "sacs"}
                        onClick={() => setMode("sacs")}>{t("produit.par_sacs")}</button>
                {produit.vente_au_poids && (
                  <button type="button" aria-pressed={mode === "poids"}
                          onClick={() => setMode("poids")}>{t("produit.par_poids")}</button>
                )}
              </div>

              <div className="ligne" style={{ gap: 16, flexWrap: "wrap", alignItems: "flex-end" }}>
                <label className="pile" style={{ gap: 6 }}>
                  <span style={{ fontSize: 14, fontWeight: 600, color: "var(--encre-douce)" }}>
                    {mode === "surface" ? t("produit.surface_a_semer")
                      : mode === "poids" ? t("produit.quantite_exacte")
                        : t("produit.nombre_sacs")}
                  </span>
                  {mode === "surface" ? (
                    <span className="ligne" style={{ gap: 9, alignItems: "center" }}>
                      <input className="site-champ" style={{ width: 110 }} type="text"
                             inputMode="decimal" value={surface}
                             onChange={(e) => setSurface(e.target.value)} />
                      <span style={{ fontSize: 16, color: "var(--encre-douce)" }}>
                        {t("produit.hectares")}
                      </span>
                    </span>
                  ) : mode === "poids" ? (
                    <PasPoids valeur={grammes} onChanger={setGrammes} min={minimum} pas={pas} />
                  ) : (
                    <PasPoids valeur={sacs} onChanger={setSacs} min={1} pas={1} unite="sacs" />
                  )}
                </label>
                <div className="pile" style={{ gap: 2, flex: "1 1 200px", minWidth: 0 }}>
                  <span style={{ fontSize: 14, color: "var(--encre-douce)" }}>
                    {mode === "surface" ? t("produit.il_vous_faut")
                      : mode === "poids" ? t("produit.pese_pour_vous")
                        : t("produit.cela_represente")}
                  </span>
                  <span aria-live="polite" style={{ fontFamily: "var(--titre)", fontWeight: 800,
                                                    fontSize: 22, lineHeight: 1.2 }}>
                    {resultat}
                  </span>
                </div>
              </div>

              <button type="button" className="site-bouton ambre" style={{ height: 54 }}
                      disabled={!produit.en_stock && !produit.precommande}
                      onClick={ajouterAuPanier}>
                {t("produit.ajouter_total", { total: ariary(montant) })}
              </button>
              <p style={{ margin: 0, fontSize: 13, lineHeight: 1.45,
                          color: "var(--encre-faible)" }}>
                {mode === "poids"
                  ? t("variete.aide_poids", { min: masse(minimum), pas: masse(pas) })
                  : t("variete.aide_dose", { densite })}
              </p>
            </div>
          </div>
        </div>

        {/* Traçabilité : l'argument qu'aucun vendeur informel ne peut tenir. */}
        <div className="site-bloc pile" style={{ gap: 20, padding: "32px 34px" }}>
          <div className="ligne" style={{ gap: 12, flexWrap: "wrap", alignItems: "center" }}>
            <h2 className="site-titre" style={{ fontSize: "clamp(24px, 2.6vw, 32px)" }}>
              {t("variete.tracabilite")}
            </h2>
            {produit.germination && (
              <span className="site-pastille"
                    style={{ background: "var(--menthe-fond)", borderColor: "var(--menthe)",
                             color: "var(--menthe)" }}>
                {t("variete.verifiee")}
              </span>
            )}
          </div>
          <div className="site-grille site-grille-4">
            <Traceur cle={t("variete.accession")} valeur={produit.origine}
                     note={t("variete.accession_note")} />
            <Traceur cle={t("variete.lieu")} valeur={variete?.lieu_collecte}
                     note={variete?.annee_collecte ? t("variete.collectee_en", { annee: variete.annee_collecte }) : null} />
            <Traceur cle={t("variete.germination")}
                     valeur={produit.germination ? `${produit.germination.taux} %` : null}
                     note={produit.germination
                       ? t("variete.teste_le", {
                         date: new Date(produit.germination.date).toLocaleDateString("fr-FR") })
                       : null} />
            <Traceur cle={t("variete.centre")} valeur={produit.retrait}
                     note={t("variete.centre_note")} />
          </div>
          <p style={{ margin: 0, fontSize: 15, lineHeight: 1.55, color: "var(--encre-douce)",
                      maxWidth: 680 }}>
            {t("variete.tracabilite_aide")}
          </p>
        </div>

        {variete && (
          <div className="ligne" style={{ gap: 28, alignItems: "flex-start", flexWrap: "wrap" }}>
            <div className="pile" style={{ flex: "1 1 420px", minWidth: 0, gap: 14 }}>
              <h2 className="site-titre" style={{ fontSize: "clamp(22px, 2.4vw, 30px)" }}>
                {t("variete.agronomie")}
              </h2>
              <div className="site-bloc pile" style={{ gap: 14 }}>
                <Rubrique titre={t("fiche.rendement")}>{variete.rendement}</Rubrique>
                <Rubrique titre={t("fiche.zones")}>{variete.zones_adaptees}</Rubrique>
                <Rubrique titre={t("fiche.atouts")}>{variete.atouts}</Rubrique>
                <Rubrique titre={t("fiche.tolerances")}>{variete.tolerances}</Rubrique>
              </div>
            </div>
            <div className="pile" style={{ flex: "1 1 340px", minWidth: 0, gap: 14 }}>
              <h2 className="site-titre" style={{ fontSize: "clamp(22px, 2.4vw, 30px)" }}>
                {t("variete.conduite")}
              </h2>
              <div className="site-bloc">
                <p style={{ margin: 0, fontSize: 15.5, lineHeight: 1.6 }}>
                  {variete.conseils_culture || t("variete.pas_de_conseils")}
                </p>
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

/* Pas-à-pas local : le pas et le minimum changent selon le mode. */
function PasPoids({ valeur, onChanger, min, pas, unite }) {
  const borne = (v) => Math.max(min, Math.round(Number(v) || min));
  return (
    <span className="site-pas">
      <button type="button" aria-label="Diminuer" disabled={valeur <= min}
              onClick={() => onChanger(borne(valeur - pas))}>−</button>
      <input type="text" inputMode="numeric" aria-label="Quantité" value={valeur}
             onChange={(e) => onChanger(borne(e.target.value.replace(/\D/g, "")))} />
      <span className="site-pas-unite">{unite || "g"}</span>
      <button type="button" aria-label="Augmenter"
              onClick={() => onChanger(borne(valeur + pas))}>+</button>
    </span>
  );
}
