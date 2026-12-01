/* Paiement d'une commande : le client règle sur un des numéros du FOFIFA,
   puis déclare son transfert avec la référence ou la capture d'écran. Rien
   n'avance tant qu'un agent n'a pas vérifié : la page le dit clairement
   plutôt que de laisser croire que la commande est confirmée. */
import { useEffect, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { api } from "../api/client.js";
import { useApi } from "../composants/useApi.js";
import { useLangue } from "./langue.jsx";
import { ariary } from "./panier.js";

function aplatir(details) {
  if (!details) return null;
  if (Array.isArray(details)) return details.map(String);
  if (typeof details === "object") {
    return Object.values(details).flatMap((v) => (Array.isArray(v) ? v : [String(v)]));
  }
  return [String(details)];
}

export default function Paiement() {
  const { t } = useLangue();
  const emplacement = useLocation();
  const [parametres] = useSearchParams();
  const { donnees: numeros } = useApi("/boutique/numeros-paiement/");

  /* La confirmation de commande passe le numéro et le téléphone ; sinon le
     client peut les retaper, par exemple depuis le SMS reçu. */
  const depuisCommande = emplacement.state || {};
  const [commande, setCommande] = useState({
    numero: depuisCommande.numero || parametres.get("numero") || "",
    telephone: depuisCommande.telephone || "",
  });
  const montant = depuisCommande.total;

  const [choisi, setChoisi] = useState(null);
  const [reference, setReference] = useState("");
  const [numeroPayeur, setNumeroPayeur] = useState("");
  const [capture, setCapture] = useState(null);
  const [envoi, setEnvoi] = useState(false);
  const [erreurs, setErreurs] = useState([]);
  const [envoye, setEnvoye] = useState(false);

  const liste = numeros || [];
  useEffect(() => {
    if (!choisi && liste.length) setChoisi(liste[0]);
  }, [liste, choisi]);

  const preuve = reference.trim() !== "" || capture !== null;
  const complet = commande.numero.trim() && commande.telephone.trim() && choisi && preuve;

  async function declarer(evenement) {
    evenement.preventDefault();
    setErreurs([]);
    setEnvoi(true);
    const formulaire = new FormData();
    formulaire.append("numero", commande.numero.trim());
    formulaire.append("telephone", commande.telephone.trim());
    formulaire.append("mode", choisi.mode);
    if (reference.trim()) formulaire.append("reference", reference.trim());
    if (numeroPayeur.trim()) formulaire.append("numero_payeur", numeroPayeur.trim());
    if (capture) formulaire.append("capture", capture);
    try {
      await api.envoyerFichier("/boutique/declarer-paiement/", formulaire);
      setEnvoye(true);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (probleme) {
      setErreurs(aplatir(probleme.details) || [probleme.message]);
      setEnvoi(false);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  if (envoye) {
    return (
      <section className="site-section" style={{ paddingTop: 24 }}>
        <div className="site-largeur site-bloc pile" style={{ gap: 16, maxWidth: 640 }}>
          <h1 className="site-titre" style={{ fontSize: "clamp(30px, 3vw, 42px)" }}>
            {t("paiement.suite_titre")}
          </h1>
          <ol className="pile" style={{ gap: 12, margin: 0, paddingLeft: 20, fontSize: 16,
                                        lineHeight: 1.55, color: "var(--encre-douce)" }}>
            <li>{t("paiement.suite1")}</li>
            <li>{t("paiement.suite2")}</li>
            <li>{t("paiement.suite3")}</li>
          </ol>
          <Link to={`/suivi?numero=${encodeURIComponent(commande.numero)}`}
                className="site-bouton ambre" style={{ alignSelf: "flex-start" }}>
            {t("nav.suivi")}
          </Link>
        </div>
      </section>
    );
  }

  return (
    <section className="site-section" style={{ paddingTop: 24 }}>
      <div className="site-largeur pile" style={{ gap: 24, maxWidth: 900 }}>
        <div className="pile" style={{ gap: 8 }}>
          <h1 className="site-titre" style={{ fontSize: "clamp(32px, 3.4vw, 48px)" }}>
            {t("paiement.titre")}
          </h1>
          {montant !== undefined && (
            <span style={{ fontSize: 17, color: "var(--encre-douce)" }}>
              {t("paiement.montant")} :{" "}
              <strong style={{ color: "var(--ambre)" }}>{ariary(montant)}</strong>
            </span>
          )}
        </div>

        {erreurs.length > 0 && (
          <ul className="site-erreur pile" style={{ gap: 6, margin: 0, paddingLeft: 20 }}>
            {erreurs.map((message) => <li key={message}>{message}</li>)}
          </ul>
        )}

        <form className="pile" style={{ gap: 24 }} onSubmit={declarer}>
          {/* Étape 1 : où payer */}
          <section className="pile" style={{ gap: 12 }} aria-labelledby="h-ou">
            <h2 id="h-ou" style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                                   fontWeight: 700 }}>
              1. {t("paiement.etape1")}
            </h2>
            {liste.length === 0 ? (
              <p className="site-bloc" style={{ margin: 0, color: "var(--encre-faible)" }}>
                {t("paiement.aucun_numero")}
              </p>
            ) : (
              <div className="site-grille site-grille-3" role="group"
                   aria-label={t("paiement.etape1")}>
                {liste.map((numero) => {
                  const actif = choisi?.id === numero.id;
                  return (
                    <button key={numero.id} type="button" onClick={() => setChoisi(numero)}
                      aria-pressed={actif}
                      style={{ textAlign: "left", font: "inherit", cursor: "pointer",
                               display: "flex", flexDirection: "column", gap: 6,
                               padding: "15px 17px", borderRadius: "16px 16px 16px 5px",
                               color: "var(--encre-texte)",
                               background: actif ? "var(--menthe-fond)" : "var(--surface)",
                               border: actif ? "2px solid var(--menthe)"
                                             : "1px solid var(--bordure-active)" }}>
                      <span style={{ fontFamily: "var(--titre)", fontWeight: 800,
                                     fontSize: 17 }}>{numero.mode_libelle}</span>
                      <span style={{ fontFamily: "var(--titre)", fontWeight: 800,
                                     fontSize: 21 }}>{numero.numero}</span>
                      <span style={{ fontSize: 13.5, color: "var(--encre-faible)" }}>
                        {t("paiement.titulaire")} : {numero.titulaire}
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
            {commande.numero && (
              <p className="site-bloc" style={{ margin: 0, fontSize: 15, lineHeight: 1.5,
                   background: "var(--menthe-fond)", borderColor: "var(--menthe)" }}>
                {t("paiement.reference_commande", { numero: commande.numero })}
              </p>
            )}
          </section>

          {/* Étape 2 : la preuve */}
          <section className="pile" style={{ gap: 12 }} aria-labelledby="h-preuve">
            <h2 id="h-preuve" style={{ margin: 0, fontFamily: "var(--titre)", fontSize: 22,
                                       fontWeight: 700 }}>
              2. {t("paiement.etape2")}
            </h2>

            <div className="site-bloc site-grille site-grille-2" style={{ gap: 16 }}>
              <label className="pile" style={{ gap: 6 }}>
                <span style={{ fontSize: 14, fontWeight: 600 }}>
                  {t("paiement.numero_commande")}
                </span>
                <input className="site-champ" value={commande.numero} required
                       placeholder="BC-2026-00001"
                       onChange={(e) => setCommande({ ...commande, numero: e.target.value })} />
              </label>
              <label className="pile" style={{ gap: 6 }}>
                <span style={{ fontSize: 14, fontWeight: 600 }}>
                  {t("paiement.telephone")}
                </span>
                <input className="site-champ" value={commande.telephone} required
                       inputMode="tel"
                       onChange={(e) => setCommande({ ...commande, telephone: e.target.value })} />
              </label>
              <label className="pile" style={{ gap: 6 }}>
                <span style={{ fontSize: 14, fontWeight: 600 }}>{t("paiement.reference")}</span>
                <input className="site-champ" value={reference} placeholder="MV-2026-0041"
                       onChange={(e) => setReference(e.target.value)} />
                <span style={{ fontSize: 13, color: "var(--encre-faible)" }}>
                  {t("paiement.reference_aide")}
                </span>
              </label>
              <label className="pile" style={{ gap: 6 }}>
                <span style={{ fontSize: 14, fontWeight: 600 }}>
                  {t("paiement.numero_payeur")}
                </span>
                <input className="site-champ" value={numeroPayeur} inputMode="tel"
                       onChange={(e) => setNumeroPayeur(e.target.value)} />
              </label>
            </div>

            <label className="site-bloc pile"
                   style={{ gap: 8, alignItems: "center", textAlign: "center",
                            cursor: "pointer", padding: 22,
                            borderStyle: "dashed", borderWidth: 1.5,
                            borderColor: capture ? "var(--menthe)" : "var(--bordure-active)",
                            background: capture ? "var(--menthe-fond)" : "var(--surface-douce)" }}>
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none"
                   stroke="var(--menthe)" strokeWidth="1.7" aria-hidden="true">
                <path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5" />
                <path d="M4 16v3h16v-3" />
              </svg>
              <span style={{ fontSize: 15, fontWeight: 600 }}>
                {capture ? capture.name : t("paiement.capture")}
              </span>
              <span style={{ fontSize: 13, color: "var(--encre-faible)" }}>
                {t("paiement.formats")}
              </span>
              <input type="file" accept="image/*" className="invisible"
                     onChange={(e) => setCapture(e.target.files?.[0] || null)} />
            </label>

            <div className="ligne" style={{ gap: 14, flexWrap: "wrap", alignItems: "center" }}>
              <button type="submit" className="site-bouton ambre" style={{ height: 54 }}
                      disabled={!complet || envoi}>
                {envoi ? t("paiement.envoi_en_cours") : t("paiement.envoyer")}
              </button>
              {!preuve && (
                <span style={{ flex: "1 1 260px", minWidth: 0, fontSize: 13.5,
                               lineHeight: 1.45, color: "var(--encre-faible)" }}>
                  {t("paiement.manque_preuve")}
                </span>
              )}
            </div>
          </section>
        </form>
      </div>
    </section>
  );
}
