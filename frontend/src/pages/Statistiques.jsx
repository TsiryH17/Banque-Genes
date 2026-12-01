import { useState } from "react";
import { useApi } from "../composants/useApi.js";
import "./statistiques.css";
import { jetons } from "../api/client.js";

const COULEURS = {
  VEGETAL: "var(--menthe)", FORESTIER: "var(--ambre)",
  ANIMAL: "var(--violet)", AQUACOLE: "var(--corail)",
};

function ariary(valeur) {
  return `${Number(valeur || 0).toLocaleString("fr-FR")} Ar`;
}

function Chiffre({ valeur, libelle, teinte }) {
  return (
    <div className="chiffre-cle">
      <strong style={teinte ? { color: teinte } : undefined}>{valeur}</strong>
      <span>{libelle}</span>
    </div>
  );
}

function Barres({ lignes, cle, format = (v) => v }) {
  const maximum = Math.max(1, ...lignes.map((l) => Number(l[cle]) || 0));
  return (
    <div className="barres">
      {lignes.map((ligne) => {
        const valeur = Number(ligne[cle]) || 0;
        return (
          <div className="barre" key={ligne.libelle || ligne.mois}>
            <span className="barre-nom">{ligne.libelle || ligne.mois}</span>
            <span className="barre-piste">
              <span className="barre-remplie"
                    style={{ width: `${(valeur / maximum) * 100}%`,
                             background: COULEURS[ligne.domaine] || "var(--ambre-encre)" }} />
            </span>
            <span className="barre-valeur">{format(valeur)}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function Statistiques() {
  const [annee, setAnnee] = useState("");
  const { donnees, chargement, erreur } = useApi("/statistiques/", annee ? { annee } : {});

  if (chargement) return <p className="chargement">Calcul des indicateurs…</p>;
  if (erreur) return <p className="message-erreur">{erreur}</p>;

  const { conservation: c, distribution: d, ventes: v } = donnees;

  /* L'export passe par un lien ouvert avec le jeton : le navigateur ne peut
     pas porter l'en-tête Authorization sur un simple href. */
  async function exporter() {
    const reponse = await fetch(`/api/statistiques/?csv=1&annee=${donnees.annee}`,
      { headers: { Authorization: `Bearer ${jetons.acces()}` } });
    const contenu = await reponse.blob();
    const lien = document.createElement("a");
    lien.href = URL.createObjectURL(contenu);
    lien.download = `statistiques_${donnees.annee}.csv`;
    lien.click();
    URL.revokeObjectURL(lien.href);
  }

  return (
    <div className="grille">
      <section className="panneau" style={{ gridColumn: "span 12", padding: 22 }}>
        <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
          <div>
            <h1 style={{ margin: 0 }}>Statistiques {donnees.annee}</h1>
            <p style={{ margin: "6px 0 0", color: "var(--encre-douce)" }}>
              De quoi remplir un rapport sans ressaisir une ligne.
            </p>
          </div>
          <div className="ligne" style={{ gap: 10 }}>
            <select className="champ" style={{ width: "auto" }} value={annee || donnees.annee}
                    onChange={(e) => setAnnee(e.target.value)}
                    aria-label="Année">
              {(donnees.annees || [donnees.annee]).map((a) => (
                <option key={a} value={a}>{a}</option>
              ))}
            </select>
            <button className="bouton" onClick={exporter}>Exporter en CSV</button>
          </div>
        </div>
      </section>

      <section className="panneau" style={{ gridColumn: "span 12", padding: 22 }}>
        <h2>Conservation</h2>
        <div className="chiffres">
          <Chiffre valeur={c.accessions_actives} libelle="accessions actives" />
          <Chiffre valeur={c.accessions_nouvelles} libelle={`entrées en ${donnees.annee}`}
                   teinte="var(--menthe)" />
          <Chiffre valeur={c.accessions_publiees} libelle="publiées au catalogue" />
          <Chiffre valeur={c.lots} libelle="lots" />
          <Chiffre valeur={c.lots_bloques} libelle="lots sous le seuil"
                   teinte={c.lots_bloques ? "var(--corail)" : undefined} />
          <Chiffre valeur={c.tests_realises} libelle="tests de viabilité" />
          <Chiffre valeur={`${c.taux_moyen} %`} libelle="germination moyenne" />
          <Chiffre valeur={c.regenerations_terminees} libelle="régénérations terminées" />
        </div>
        <h3 style={{ marginTop: 24 }}>Accessions par domaine</h3>
        <Barres lignes={c.par_domaine} cle="accessions" />
      </section>

      <section className="panneau" style={{ gridColumn: "span 6", padding: 22 }}>
        <h2>Distribution</h2>
        <div className="chiffres">
          <Chiffre valeur={d.demandes_deposees} libelle="demandes déposées" />
          <Chiffre valeur={d.demandes_acceptees} libelle="acceptées" teinte="var(--menthe)" />
          <Chiffre valeur={d.demandes_refusees} libelle="refusées" />
          <Chiffre valeur={d.accessions_servies} libelle="accessions servies" />
        </div>
        <h3 style={{ marginTop: 24 }}>Par type d'accord</h3>
        <Barres lignes={d.par_accord} cle="demandes" />
        {d.pays.length > 0 && (
          <>
            <h3 style={{ marginTop: 24 }}>Pays demandeurs</h3>
            <ul className="liste-simple">
              {d.pays.map((p) => <li key={p.pays}>{p.pays} — {p.n}</li>)}
            </ul>
          </>
        )}
      </section>

      <section className="panneau" style={{ gridColumn: "span 6", padding: 22 }}>
        <h2>Ventes</h2>
        <div className="chiffres">
          <Chiffre valeur={v.commandes} libelle="commandes" />
          <Chiffre valeur={v.commandes_livrees} libelle="retirées ou livrées" />
          <Chiffre valeur={v.clients} libelle="clients" />
        </div>
        <table className="tableau" style={{ marginTop: 18 }}>
          <tbody>
            <tr><td>Chiffre d'affaires</td><td className="nombre">{ariary(v.chiffre_affaires)}</td></tr>
            <tr><td>Encaissé</td><td className="nombre">{ariary(v.encaisse)}</td></tr>
            <tr><td>Reste à encaisser</td>
                <td className="nombre" style={{ color: Number(v.reste_a_encaisser) > 0 ? "var(--corail)" : undefined }}>
                  {ariary(v.reste_a_encaisser)}</td></tr>
          </tbody>
        </table>
        <h3 style={{ marginTop: 24 }}>Commandes par mois</h3>
        <Barres lignes={v.par_mois} cle="commandes" />
      </section>
    </div>
  );
}
