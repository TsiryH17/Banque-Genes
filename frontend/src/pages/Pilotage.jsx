import { Link } from "react-router-dom";
import { useAuth } from "../api/Authentification.jsx";
import * as Icone from "../composants/Icones.jsx";
import { useApi } from "../composants/useApi.js";
import "./pilotage.css";

const COULEURS_DOMAINE = {
  VEGETAL: "var(--menthe)",
  FORESTIER: "var(--ambre)",
  ANIMAL: "var(--violet)",
  AQUACOLE: "var(--corail)",
};

function aujourdhui() {
  return new Date().toLocaleDateString("fr-FR", {
    weekday: "long", day: "numeric", month: "long", year: "numeric",
  });
}

/* Ce qui demande une action cette semaine. Même source que le courriel du
   lundi : l'écran et le message ne doivent jamais se contredire. */
function MaSemaine() {
  const { donnees } = useApi("/mes-alertes/");
  if (!donnees || !donnees.total) return null;

  const points = [
    { n: donnees.lots_bloques.length, libelle: "lot(s) bloqué(s), sans régénération lancée",
      vers: "/admin/viabilite", teinte: "var(--corail-clair)" },
    { n: donnees.regenerations_en_retard.length, libelle: "régénération(s) en retard",
      vers: "/admin/regenerations", teinte: "var(--ambre-clair)" },
    { n: donnees.lots_a_tester.length, libelle: "lot(s) à tester",
      vers: "/admin/stocks", teinte: "var(--menthe)" },
  ].filter((point) => point.n > 0);

  return (
    <section className="panneau" style={{ gridColumn: "span 12", padding: 18 }}>
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
        <h2 style={{ margin: 0, fontSize: 20 }}>Ma semaine</h2>
        <span className="etiquette">envoyé aussi par courriel le lundi</span>
      </div>
      <div className="ligne" style={{ gap: 10, flexWrap: "wrap", marginTop: 14 }}>
        {points.map((point) => (
          <Link key={point.vers} to={point.vers} className="point-semaine">
            <strong style={{ color: point.teinte }}>{point.n}</strong>
            <span>{point.libelle}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}

export default function Pilotage() {
  const { utilisateur, peut } = useAuth();
  const { donnees, chargement, erreur } = useApi("/tableau-de-bord/");

  if (chargement) return <p className="chargement">Chargement du tableau de bord…</p>;
  if (erreur) return <p className="message-erreur">{erreur}</p>;

  const total = donnees.par_domaine.reduce((somme, d) => somme + d.accessions, 0) || 1;
  const prenom = (utilisateur?.first_name || utilisateur?.username || "").trim();

  return (
    <div className="grille">
      <section className="bandeau-accueil" style={{ gridColumn: "span 8" }}>
        <div className="pile" style={{ gap: 8 }}>
          <span className="etiquette" style={{ color: "var(--ambre-encre)" }}>{aujourdhui()}</span>
          <h1>Bonjour {prenom}.</h1>
          <p style={{ margin: 0, fontSize: 17, maxWidth: 560 }}>
            {donnees.lots_bloques > 0
              ? `${donnees.lots_bloques} lots sont passés sous le seuil de ${donnees.seuil_germination} % de germination.`
              : "Aucun lot sous le seuil de viabilité aujourd'hui."}
          </p>
        </div>
        <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
          {peut("modifierAccession") && (
            <Link to="/admin/accessions/nouvelle" className="bouton" style={{ background: "var(--ambre-encre)", color: "var(--ambre-clair)" }}>
              + Nouvelle accession
            </Link>
          )}
          {peut("importer") && (
            <Link to="/admin/imports" className="bouton bouton-secondaire" style={{ borderColor: "#a96a14", color: "var(--ambre-encre)" }}>
              Importer un Excel
            </Link>
          )}
        </div>
      </section>

      <MaSemaine />

      <Link to="/admin/viabilite" className="carte-alerte" style={{ gridColumn: "span 4" }}>
        <span className="ligne" style={{ gap: 8, color: "var(--corail-clair)" }}>
          <Icone.Alerte width={20} height={20} />
          <span className="etiquette" style={{ color: "var(--corail-clair)" }}>Alerte viabilité</span>
        </span>
        <span className="carte-alerte-chiffre">{donnees.lots_bloques}</span>
        <span style={{ fontSize: 15, lineHeight: 1.45 }}>
          lots sous le seuil de {donnees.seuil_germination} %.
          <br />
          <strong style={{ color: "var(--corail-clair)" }}>Ouvrir la liste →</strong>
        </span>
      </Link>

      <Vignette titre="Accessions" valeur={donnees.accessions} note={`${donnees.accessions_publiees} publiées`} />
      <Vignette titre="Lots en stock" valeur={donnees.lots} note={`sur ${donnees.sites} site(s)`} />
      <Vignette titre="Régénérations" valeur={donnees.regenerations_en_cours} note="en cours" />
      <Vignette
        titre="Stock commercial"
        valeur={Number(donnees.stock_commercial).toLocaleString("fr-FR")}
        note="toutes unités confondues"
        accent="var(--ambre)"
      />

      <section className="panneau" style={{ gridColumn: "span 7" }}>
        <div className="ligne" style={{ justifyContent: "space-between", marginBottom: 16 }}>
          <h2>Lots à régénérer</h2>
          <Link to="/admin/viabilite" style={{ fontSize: 14, fontWeight: 600 }}>Tout voir →</Link>
        </div>
        {donnees.alertes.length === 0 ? (
          <p style={{ color: "var(--texte-faible)", margin: 0 }}>Aucun lot en alerte.</p>
        ) : (
          <table className="tableau">
            <thead>
              <tr>
                <th>Accession</th><th>Lot</th><th>Usage</th><th>Germination</th><th>Quantité</th>
              </tr>
            </thead>
            <tbody>
              {donnees.alertes.slice(0, 6).map((lot) => (
                <tr key={lot.id}>
                  <td><Link to={`/admin/accessions/${lot.accession}`} className="code">{lot.accession_numero}</Link></td>
                  <td className="code">{lot.code}</td>
                  <td>{lot.usage_libelle}</td>
                  <td style={{ color: "var(--corail-clair)", fontWeight: 700 }}>
                    {lot.dernier_taux != null ? `${lot.dernier_taux} %` : "—"}
                  </td>
                  <td>{Number(lot.quantite).toLocaleString("fr-FR")} {lot.unite_libelle}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="panneau" style={{ gridColumn: "span 5" }}>
        <h2 style={{ marginBottom: 18 }}>Les collections</h2>
        <div className="barre-domaines" aria-hidden="true">
          {donnees.par_domaine
            .filter((d) => d.accessions > 0)
            .map((d) => (
              <span
                key={d.domaine}
                style={{ flex: d.accessions, background: COULEURS_DOMAINE[d.domaine] }}
              />
            ))}
        </div>
        <ul className="liste-domaines">
          {donnees.par_domaine.map((d) => (
            <li key={d.domaine}>
              <span className="ligne" style={{ gap: 8 }}>
                <span className="point" style={{ background: COULEURS_DOMAINE[d.domaine] }} />
                {d.libelle}
              </span>
              <strong>
                {d.accessions.toLocaleString("fr-FR")}
                <small> · {Math.round((d.accessions / total) * 100)} %</small>
              </strong>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Vignette({ titre, valeur, note, accent }) {
  return (
    <div className="vignette" style={{ gridColumn: "span 3" }}>
      <span className="etiquette">{titre}</span>
      <span className="vignette-chiffre" style={accent ? { color: accent } : undefined}>{valeur}</span>
      <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>{note}</span>
    </div>
  );
}
