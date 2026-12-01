import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import { useApi } from "../composants/useApi.js";
import { useLangue } from "./langue.jsx";
import { PasAPas } from "./CarteProduit.jsx";
import { ariary, cleLigne, masse, montantLigne, usePanier } from "./panier.js";

const PAIEMENTS = [
  ["MVOLA", "MVola", "#ffd400", "#2a1703"],
  ["ORANGE", "Orange Money", "#ff7900", "#2a1703"],
  ["AIRTEL", "Airtel Money", "#e4002b", "#ffffff"],
];

const TYPES = [
  ["PARTICULIER", "client.particulier"], ["COOPERATIVE", "client.cooperative"],
  ["ENTREPRISE", "client.entreprise"], ["PROJET", "client.projet"],
  ["ADMINISTRATION", "client.administration"],
];

export default function Panier() {
  const { lignes, changerQuantite, changerPoids, retirer, vider, total,
          poidsTotal } = usePanier();
  const { donnees: points } = useApi("/boutique/points-de-retrait/");
  const { donnees: zones } = useApi("/boutique/zones-livraison/");
  const { t } = useLangue();
  const naviguer = useNavigate();

  const [formulaire, setFormulaire] = useState({
    nom: "", telephone: "", email: "", type_client: "PARTICULIER", region: "",
    mode_retrait: "STATION", site_retrait: "", adresse_livraison: "", zone_livraison: "",
    mode_paiement: "MVOLA", remarques: "",
  });
  const [erreurs, setErreurs] = useState([]);
  const [envoi, setEnvoi] = useState(false);

  function changer(champ, valeur) {
    setFormulaire((actuel) => ({ ...actuel, [champ]: valeur }));
  }

  const zoneChoisie = (zones || []).find(
    (zone) => String(zone.id) === String(formulaire.zone_livraison));
  const frais = formulaire.mode_retrait === "LIVRAISON" && zoneChoisie
    ? Number(zoneChoisie.frais) : 0;

  async function commander(evenement) {
    evenement.preventDefault();
    setErreurs([]);
    setEnvoi(true);
    const livraison = formulaire.mode_retrait === "LIVRAISON";
    try {
      const confirmation = await api.creer("/boutique/commander/", {
        ...formulaire,
        site_retrait: livraison ? null : Number(formulaire.site_retrait) || null,
        zone_livraison: livraison ? Number(formulaire.zone_livraison) || null : null,
        lignes: lignes.map((l) => ({
          produit: l.id,
          quantite: l.au_poids ? 1 : l.quantite,
          au_poids: !!l.au_poids,
          grammes: l.au_poids ? l.grammes : 0,
        })),
      });
      vider();
      naviguer("/commande-confirmee",
               { state: { ...confirmation, telephone: formulaire.telephone } });
    } catch (probleme) {
      setErreurs(aplatir(probleme.details) || [probleme.message]);
      setEnvoi(false);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  if (lignes.length === 0) {
    return (
      <section className="site-section" style={{ paddingTop: 24 }}>
        <div className="site-largeur site-bloc pile" style={{ gap: 14, maxWidth: 560 }}>
          <h1 className="site-titre" style={{ fontSize: "clamp(34px, 2.5vw, 36px)" }}>{t("panier.vide_titre")}</h1>
          <p style={{ margin: 0, color: "var(--encre-douce)" }}>{t("panier.vide_aide")}</p>
          <Link to="/boutique" className="site-bouton" style={{ alignSelf: "flex-start" }}>
            {t("accueil.voir_boutique")}
          </Link>
        </div>
      </section>
    );
  }

  return (
    <section className="site-section" style={{ paddingTop: 24 }}>
      <form className="site-largeur" onSubmit={commander}
        style={{ display: "flex", flexWrap: "wrap", gap: 20, alignItems: "flex-start" }}>

        <div className="pile" style={{ flex: "999 1 560px", minWidth: 0, gap: 16 }}>
          <h1 className="site-titre" style={{ fontSize: "clamp(34px, 3.4vw, 48px)" }}>{t("panier.titre")}</h1>

          <section className="site-bloc pile" style={{ gap: 14 }} aria-labelledby="h-articles">
            <h2 id="h-articles" style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                                         fontWeight: 700 }}>{t("panier.articles")}</h2>
            {lignes.map((ligne) => {
              const cle = cleLigne(ligne);
              return (
                <div key={cle} className="ligne"
                  style={{ gap: 14, flexWrap: "wrap", paddingBottom: 14,
                           borderBottom: "1px solid var(--bordure)" }}>
                  <div aria-hidden="true" style={{ width: 60, height: 60,
                       borderRadius: "16px 16px 16px 5px", background: "var(--surface-douce)",
                       flexShrink: 0 }} />
                  <div className="pile" style={{ flex: "1 1 200px", gap: 3 }}>
                    <span className="ligne" style={{ gap: 9, flexWrap: "wrap",
                                                     alignItems: "center" }}>
                      <strong>{ligne.nom}</strong>
                      <span className="site-pastille" style={ligne.au_poids
                        ? { background: "var(--menthe-fond)", borderColor: "var(--menthe)",
                            color: "var(--menthe)" }
                        : undefined}>
                        {ligne.au_poids ? t("panier.au_poids") : ligne.conditionnement}
                      </span>
                    </span>
                    <span style={{ fontSize: 13.5, color: "var(--encre-faible)" }}>
                      {ariary(ligne.prix)} {ligne.au_poids ? t("panier.le_kilo")
                                                           : t("panier.unite")}
                    </span>
                  </div>
                  {ligne.au_poids ? (
                    <PasAPas valeur={ligne.grammes}
                             onChanger={(v) => changerPoids(cle, v)}
                             min={ligne.quantite_min_g || 100}
                             pas={ligne.pas_g || 50} unite="g"
                             libelle={t("panier.quantite", { nom: ligne.nom })} />
                  ) : (
                    <PasAPas valeur={ligne.quantite}
                             onChanger={(v) => changerQuantite(cle, v)}
                             unite={t("panier.sacs")}
                             libelle={t("panier.quantite", { nom: ligne.nom })} />
                  )}
                  <strong style={{ width: 110, textAlign: "right" }}>
                    {ariary(montantLigne(ligne))}
                  </strong>
                  <button type="button" className="site-bouton vide"
                    style={{ height: 40, padding: "0 12px" }} onClick={() => retirer(cle)}>
                    {t("panier.retirer")}
                  </button>
                </div>
              );
            })}
            <p style={{ margin: 0, fontSize: 13.5, color: "var(--encre-faible)" }}>
              {t("panier.poids_total", { poids: masse(poidsTotal) })}
            </p>
          </section>

          <section className="site-bloc pile" style={{ gap: 14 }} aria-labelledby="h-vous">
            <h2 id="h-vous" style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                                     fontWeight: 700 }}>{t("panier.coordonnees")}</h2>
            <div className="site-grille site-grille-2" style={{ gap: 14 }}>
              <Champ id="nom" libelle={t("panier.nom")} valeur={formulaire.nom}
                onChange={(v) => changer("nom", v)} requis />
              <Champ id="telephone" libelle={t("panier.telephone")} valeur={formulaire.telephone}
                onChange={(v) => changer("telephone", v)} requis aide={t("panier.telephone_aide")} />
              <Champ id="email" libelle={t("panier.courriel")} type="email" valeur={formulaire.email}
                onChange={(v) => changer("email", v)} />
              <div className="pile" style={{ gap: 6 }}>
                <label htmlFor="type" style={{ fontSize: 14, fontWeight: 600 }}>
                  {t("panier.vous_etes")}
                </label>
                <select id="type" className="site-champ" value={formulaire.type_client}
                  onChange={(e) => changer("type_client", e.target.value)}>
                  {TYPES.map(([valeur, cle]) => (
                    <option key={valeur} value={valeur}>{t(cle)}</option>
                  ))}
                </select>
              </div>
              <Champ id="region" libelle={t("panier.region")} valeur={formulaire.region}
                onChange={(v) => changer("region", v)} />
            </div>
          </section>

          <section className="site-bloc pile" style={{ gap: 14 }} aria-labelledby="h-retrait">
            <h2 id="h-retrait" style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                                        fontWeight: 700 }}>{t("panier.retrait")}</h2>
            <div className="site-grille site-grille-2" style={{ gap: 12 }}>
              <Option actif={formulaire.mode_retrait === "STATION"}
                titre={t("panier.retrait_station")} aide={t("panier.retrait_station_aide")}
                nom="retrait" onClick={() => changer("mode_retrait", "STATION")} />
              <Option actif={formulaire.mode_retrait === "LIVRAISON"}
                titre={t("panier.livraison")} aide={t("panier.livraison_aide")}
                nom="retrait" onClick={() => changer("mode_retrait", "LIVRAISON")} />
            </div>

            {formulaire.mode_retrait === "STATION" ? (
              <div className="pile" style={{ gap: 6, maxWidth: 420 }}>
                <label htmlFor="site" style={{ fontSize: 14, fontWeight: 600 }}>
                  {t("panier.point_retrait")} *
                </label>
                <select id="site" className="site-champ" required value={formulaire.site_retrait}
                  onChange={(e) => changer("site_retrait", e.target.value)}>
                  <option value="">{t("panier.choisir_station")}</option>
                  {(points || []).map((site) => (
                    <option key={site.id} value={site.id}>
                      {site.nom}{site.region ? ` — ${site.region}` : ""}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <>
                <Champ id="adresse" libelle={t("panier.adresse")}
                  valeur={formulaire.adresse_livraison}
                  onChange={(v) => changer("adresse_livraison", v)} requis />
                <div className="pile" style={{ gap: 6, maxWidth: 480 }}>
                  <label htmlFor="zone" style={{ fontSize: 14, fontWeight: 600 }}>
                    {t("panier.zone")} *
                  </label>
                  <select id="zone" className="site-champ" required value={formulaire.zone_livraison}
                    onChange={(e) => changer("zone_livraison", e.target.value)}>
                    <option value="">{t("panier.choisir_zone")}</option>
                    {(zones || []).map((zone) => (
                      <option key={zone.id} value={zone.id}>
                        {zone.nom} — {ariary(zone.frais)} ({zone.delai_jours} j)
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}
          </section>

          <section className="site-bloc pile" style={{ gap: 14 }} aria-labelledby="h-paiement">
            <h2 id="h-paiement" style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                                         fontWeight: 700 }}>{t("panier.paiement")}</h2>
            <div className="site-grille site-grille-3" style={{ gap: 12 }}>
              {PAIEMENTS.map(([code, libelle, fond, encre]) => (
                <label key={code} className="pile"
                  style={{ gap: 14, padding: 18, borderRadius: "20px 20px 20px 6px",
                           cursor: "pointer",
                           border: formulaire.mode_paiement === code
                             ? "2px solid var(--ambre)" : "1px solid var(--bordure)",
                           background: formulaire.mode_paiement === code ? "#ffffff" : "transparent" }}>
                  <span className="ligne" style={{ justifyContent: "space-between" }}>
                    <span aria-hidden="true" style={{ width: 44, height: 44,
                         borderRadius: "14px 14px 14px 4px", background: fond, color: encre,
                         fontWeight: 800, fontSize: 13, display: "flex",
                         alignItems: "center", justifyContent: "center" }}>
                      {libelle.split(" ").map((mot) => mot[0]).join("")}
                    </span>
                    <input type="radio" name="paiement" checked={formulaire.mode_paiement === code}
                      onChange={() => changer("mode_paiement", code)}
                      style={{ width: 22, height: 22, margin: 0, accentColor: "#0e1512" }} />
                  </span>
                  <span style={{ fontSize: 17, fontWeight: 700 }}>{libelle}</span>
                </label>
              ))}
            </div>
            <div className="ligne" style={{ gap: 20, flexWrap: "wrap" }}>
              {[["VIREMENT", t("panier.virement")], ["AU_RETRAIT", t("panier.au_retrait")]]
                .map(([code, libelle]) => (
                <label key={code} className="ligne" style={{ gap: 8, cursor: "pointer", minHeight: 44 }}>
                  <input type="radio" name="paiement" checked={formulaire.mode_paiement === code}
                    onChange={() => changer("mode_paiement", code)}
                    style={{ width: 18, height: 18, margin: 0, accentColor: "#0e1512" }} />
                  {libelle}
                </label>
              ))}
            </div>
            <p style={{ margin: 0, fontSize: 14, color: "var(--encre-faible)" }}>
              {t("panier.paiement_aide")}
            </p>
          </section>
        </div>

        <aside className="site-bloc pile" style={{ flex: "1 1 320px", maxWidth: 400, gap: 16 }}
          aria-labelledby="h-recap">
          <h2 id="h-recap" style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                                    fontWeight: 700 }}>{t("panier.recapitulatif")}</h2>
          {lignes.map((ligne) => (
            <div key={cleLigne(ligne)} className="ligne"
              style={{ justifyContent: "space-between", gap: 10, fontSize: 14 }}>
              <span>{ligne.au_poids ? masse(ligne.grammes)
                                    : `${ligne.quantite} ×`} {ligne.nom}</span>
              <strong>{ariary(montantLigne(ligne))}</strong>
            </div>
          ))}

          <div className="pile" style={{ gap: 8, borderTop: "1px solid var(--bordure)",
               paddingTop: 14, fontSize: 14 }}>
            <div className="ligne" style={{ justifyContent: "space-between" }}>
              <span style={{ color: "var(--encre-faible)" }}>{t("panier.sous_total")}</span>
              <span>{ariary(total)}</span>
            </div>
            <div className="ligne" style={{ justifyContent: "space-between" }}>
              <span style={{ color: "var(--encre-faible)" }}>{t("panier.frais")}</span>
              <span style={frais === 0 ? { color: "#13402f", fontWeight: 700 } : undefined}>
                {frais === 0 ? t("panier.gratuit") : ariary(frais)}
              </span>
            </div>
          </div>

          <div className="ligne" style={{ borderTop: "1px solid var(--bordure)", paddingTop: 14,
               justifyContent: "space-between", alignItems: "center" }}>
            <span className="site-etiquette">{t("panier.total")}</span>
            <span style={{ fontFamily: "var(--titre)", fontSize: 30, fontWeight: 800 }}>
              {ariary(total + frais)}
            </span>
          </div>

          {erreurs.length > 0 && (
            <div className="site-erreur" role="alert">
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {erreurs.map((message, index) => <li key={index}>{message}</li>)}
              </ul>
            </div>
          )}

          <button type="submit" className="site-bouton ambre" style={{ height: 56 }} disabled={envoi}>
            {envoi ? t("panier.envoi") : t("panier.valider")}
          </button>
          <Link to="/boutique" className="site-bouton vide">{t("panier.continuer")}</Link>
        </aside>
      </form>
    </section>
  );
}

function Champ({ id, libelle, valeur, onChange, requis, type = "text", aide }) {
  return (
    <div className="pile" style={{ gap: 6 }}>
      <label htmlFor={id} style={{ fontSize: 14, fontWeight: 600 }}>
        {libelle}{requis && " *"}
      </label>
      <input id={id} type={type} className="site-champ" required={requis}
        value={valeur} onChange={(e) => onChange(e.target.value)} />
      {aide && <span style={{ fontSize: 13, color: "var(--encre-faible)" }}>{aide}</span>}
    </div>
  );
}

function Option({ actif, titre, aide, nom, onClick }) {
  return (
    <label className="pile" style={{
      gap: 6, padding: 18, borderRadius: "20px 20px 20px 6px", cursor: "pointer",
      border: actif ? "2px solid var(--ambre)" : "1px solid var(--bordure)",
      background: actif ? "#ffffff" : "transparent",
    }}>
      <span className="ligne" style={{ justifyContent: "space-between", gap: 10 }}>
        <strong>{titre}</strong>
        <input type="radio" name={nom} checked={actif} onChange={onClick}
          style={{ width: 20, height: 20, margin: 0, accentColor: "#0e1512" }} />
      </span>
      <span style={{ fontSize: 13, color: "var(--encre-faible)" }}>{aide}</span>
    </label>
  );
}

/* Les erreurs de l'API arrivent par champ : on les met à plat pour l'affichage. */
function aplatir(details) {
  if (!details || typeof details !== "object") return null;
  const messages = [];
  Object.values(details).forEach((valeur) => {
    if (Array.isArray(valeur)) valeur.forEach((v) => messages.push(String(v)));
    else messages.push(String(valeur));
  });
  return messages.length ? messages : null;
}
