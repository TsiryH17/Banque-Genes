import { kilos, nombre } from "./nombres.js";
import "./semences.css";

/* L'échelle de multiplication, de la pré-base au produit livré.

   Première version : six valeurs étiquetées par rang, alignées comme un
   tableau. Avec deux rangs cela faisait douze nombres à lire pour savoir où
   en était la campagne.

   Ici, chaque rang se résume en une phrase — ce qu'on sème, où, ce que ça
   doit rendre et quand — parce qu'une phrase se lit d'un coup là où une
   grille se déchiffre. Les six valeurs restent, dans le dépliant, pour qui
   veut vérifier un chiffre.

   Le trait entre les rangs n'est pas décoratif : il dit que la récolte d'un
   rang est la semence du suivant, donc qu'un accident au premier rang
   plafonne tout le reste. */

const GENERATIONS = {
  PRE_BASE: "Pré-base (G0)",
  BASE: "Base (G1)",
  CERTIFIEE: "Certifiée (G2)",
  COMMERCIALE: "Tout-venant (R2)",
};

function jour(valeur, format = "short") {
  if (!valeur) return null;
  return new Date(valeur).toLocaleDateString("fr-FR",
    format === "long" ? { day: "numeric", month: "long", year: "numeric" }
                      : { day: "2-digit", month: "short", year: "numeric" });
}

export function Echelle({ etapes = [], actions }) {
  if (etapes.length === 0) return null;
  return (
    <ol className="echelle">
      {etapes.map((etape, index) => {
        const fait = etape.quantite_recoltee_kg != null;
        const echec = etape.statut === "ECHEC";
        return (
          <li key={etape.id ?? index}
              className={`echelle-rang${fait ? " fait" : ""}${echec ? " echec" : ""}`}>
            <div className="echelle-trait" aria-hidden="true">
              <span className="echelle-puce">{fait ? "✓" : etape.rang}</span>
              <span className="echelle-ligne" />
            </div>
            <div className="echelle-corps">
              <div className="echelle-tete">
                <strong className="echelle-titre">
                  {GENERATIONS[etape.generation_semee] || etape.generation_semee}
                  <span aria-hidden="true"> → </span>
                  <span className="invisible"> donne </span>
                  {GENERATIONS[etape.generation_produite] || etape.generation_produite}
                </strong>
                <span className="ligne" style={{ gap: 8, flexWrap: "wrap" }}>
                  {etape.en_retard && (
                    <span className="pastille pastille-corail">En retard</span>
                  )}
                  {etape.statut_libelle && (
                    <span className={`pastille ${echec ? "pastille-corail"
                      : fait ? "pastille-menthe" : "pastille-neutre"}`}>
                      {etape.statut_libelle}
                    </span>
                  )}
                </span>
              </div>

              <Resume etape={etape} fait={fait} />

              {/* Avec des actions (écran du plan), le détail chiffré passe
                  dans le menu du rang. Sans actions (simulateur), il reste
                  dans un dépliant : c'est alors la seule façon de le voir. */}
              {actions ? actions(etape, index) : (
                <details className="depliant" style={{ marginTop: 12 }}>
                  <summary>Le détail de ce rang</summary>
                  <div className="depliant-corps"><DetailRang etape={etape} /></div>
                </details>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

/* Les six valeurs d'un rang, pour qui veut vérifier un chiffre. */
export function DetailRang({ etape }) {
  const fait = etape.quantite_recoltee_kg != null;
  return (
    <dl className="mesures" style={{ margin: 0 }}>
      <div className="mesure-ligne"><dt>À semer</dt><dd>{kilos(etape.quantite_semee_kg)}</dd></div>
      <div className="mesure-ligne">
        <dt>Récolte attendue</dt><dd>{kilos(etape.quantite_attendue_kg)}</dd>
      </div>
      {fait && (
        <div className="mesure-ligne">
          <dt>Récolte réelle</dt>
          <dd style={{ color: Number(etape.quantite_recoltee_kg) < Number(etape.quantite_attendue_kg)
                        ? "var(--corail)" : "var(--menthe)" }}>
            {kilos(etape.quantite_recoltee_kg)}
          </dd>
        </div>
      )}
      <div className="mesure-ligne"><dt>Surface</dt><dd>{nombre(etape.surface_ha, 3)} ha</dd></div>
      <div className="mesure-ligne">
        <dt>Semis prévu</dt><dd style={{ fontSize: 15 }}>{jour(etape.date_semis_prevue) || "—"}</dd>
      </div>
      <div className="mesure-ligne">
        <dt>Récolte prévue</dt>
        <dd style={{ fontSize: 15 }}>{jour(etape.date_recolte_prevue) || "—"}</dd>
      </div>
      {etape.multiplicateur_nom && (
        <div className="mesure-ligne">
          <dt>Multiplicateur</dt><dd style={{ fontSize: 15 }}>{etape.multiplicateur_nom}</dd>
        </div>
      )}
    </dl>
  );
}

/* Le rang en une phrase. L'ordre suit celui de la culture : on sème, puis on
   récolte — jamais l'inverse, même quand la récolte est le chiffre qui
   intéresse. */
function Resume({ etape, fait }) {
  const semis = jour(etape.date_semis_reelle || etape.date_semis_prevue, "long");
  const recolte = jour(etape.date_recolte_reelle || etape.date_recolte_prevue, "long");
  const perte = Number(etape.perte_signalee_pourcent || 0);
  const ecart = fait && Number(etape.quantite_attendue_kg)
    ? Math.round((Number(etape.quantite_recoltee_kg)
                  - Number(etape.quantite_attendue_kg))
                 / Number(etape.quantite_attendue_kg) * 100)
    : null;

  /* Les dates manquent tant qu'aucune livraison n'est fixée. Écrire « le »
     devant un trou donnait « à semer le une date à fixer » : la tournure
     change, le trou se dit en clair. */
  const quandSemer = semis
    ? `${etape.date_semis_reelle ? "semés le" : "à semer le"} ${semis}`
    : `${etape.date_semis_reelle ? "semés" : "à semer"}, date non fixée`;

  return (
    <p style={{ margin: "9px 0 0", fontSize: 15.5, lineHeight: 1.6,
                color: "var(--texte-doux)" }}>
      <strong style={{ color: "var(--texte)" }}>{kilos(etape.quantite_semee_kg)}</strong>
      {" "}{quandSemer}
      {etape.parcelle_code ? (
        <> sur <strong style={{ color: "var(--texte)" }}>{etape.parcelle_code}</strong></>
      ) : (
        <span style={{ color: "var(--corail)" }}> — parcelle à choisir</span>
      )}
      {". "}
      {fait ? (
        <>
          Récolté{recolte ? ` le ${recolte}` : ""} :{" "}
          <strong style={{ color: ecart != null && ecart < -10
                            ? "var(--corail)" : "var(--texte)" }}>
            {kilos(etape.quantite_recoltee_kg)}
          </strong>
          {ecart != null && (
            <> ({ecart >= 0 ? "+" : ""}{ecart} % de l'attendu)</>
          )}
          .
        </>
      ) : (
        <>
          Récolte attendue{recolte ? ` le ${recolte}` : ""} :{" "}
          <strong style={{ color: "var(--texte)" }}>
            {kilos(etape.quantite_attendue_kg)}
          </strong>
          {perte > 0 && (
            <span style={{ color: "var(--corail)" }}>
              {" "}— {nombre(perte, 1)} % de pertes déjà signalées
            </span>
          )}
          .
        </>
      )}
    </p>
  );
}

export default Echelle;
