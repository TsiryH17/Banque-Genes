import { useState } from "react";
import { Link } from "react-router-dom";
import * as Icone from "../composants/Icones.jsx";
import { useApi } from "../composants/useApi.js";
import { useApercu } from "../composants/Page.jsx";
import { decrireAccession } from "../composants/apercus.jsx";

const DOMAINES = [
  ["", "Tous les domaines"],
  ["VEGETAL", "Végétal — cultures"],
  ["FORESTIER", "Forestier"],
  ["ANIMAL", "Animal — élevage"],
  ["AQUACOLE", "Aquacole"],
];

export default function Accessions() {
  const apercu = useApercu({ chemin: (a) => `/accessions/${a.id}/`, decrire: decrireAccession,
                             libelle: "Voir l'accession" });
  const [recherche, setRecherche] = useState("");
  const [saisie, setSaisie] = useState("");
  const [domaine, setDomaine] = useState("");
  const [page, setPage] = useState(1);

  const { donnees, chargement, erreur } = useApi("/accessions/", {
    search: recherche, domaine, page,
  });

  function chercher(evenement) {
    evenement.preventDefault();
    setPage(1);
    setRecherche(saisie);
  }

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 14 }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1>Accessions</h1>
          <span className="etiquette">
            {donnees ? `${donnees.count} enregistrement(s)` : "…"}
          </span>
        </div>
        <Link to="/admin/accessions/nouvelle" className="bouton"><Icone.Ajouter size={18} /> Nouvelle accession</Link>
      </div>

      <form className="panneau ligne" style={{ gap: 12, flexWrap: "wrap", padding: 16 }} onSubmit={chercher}>
        <div className="ligne" style={{ gap: 10, flex: "1 1 320px", background: "var(--panneau-doux)", border: "1px solid var(--trait-fort)", borderRadius: "var(--coin-bouton)", padding: "0 14px" }}>
          <Icone.Loupe width={18} height={18} style={{ color: "var(--texte-faible)" }} />
          <label htmlFor="recherche" className="invisible">Rechercher</label>
          <input
            id="recherche"
            type="search"
            placeholder="Numéro, nom de variété, genre, espèce…"
            value={saisie}
            onChange={(e) => setSaisie(e.target.value)}
            style={{ flex: 1, minWidth: 0, height: 44, border: 0, background: "transparent", color: "var(--texte)", font: "inherit" }}
          />
        </div>
        <label htmlFor="domaine" className="invisible">Domaine</label>
        <select id="domaine" className="champ" style={{ width: "auto" }}
          value={domaine} onChange={(e) => { setPage(1); setDomaine(e.target.value); }}>
          {DOMAINES.map(([valeur, libelle]) => (
            <option key={valeur} value={valeur}>{libelle}</option>
          ))}
        </select>
        <button type="submit" className="bouton"><Icone.Loupe size={18} /> Rechercher</button>
      </form>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <>
          <div className="panneau" style={{ padding: 8 }}>
            <table className="tableau">
              <thead>
                <tr>
                  <th>Numéro</th><th>Nom</th><th>Taxon</th><th>Domaine</th>
                  <th>Site</th><th>Lots</th><th>État</th>
                </tr>
              </thead>
              <tbody>
                {donnees.results.map((accession, i, liste) => (
                  <tr key={accession.id} {...apercu.ligne(accession, i, liste)}>
                    <td>
                      <Link to={`/admin/accessions/${accession.id}`} className="code" style={{ fontWeight: 600 }}>
                        {accession.numero}
                      </Link>
                    </td>
                    <td>{accession.nom_accession || <span style={{ color: "var(--texte-discret)" }}>—</span>}</td>
                    <td style={{ fontStyle: "italic", color: "var(--texte-attenue)" }}>{accession.taxon_nom}</td>
                    <td>{accession.domaine_libelle}</td>
                    <td>{accession.site_nom}</td>
                    <td>{accession.nombre_lots}</td>
                    <td>
                      <span className="ligne" style={{ gap: 6, flexWrap: "wrap" }}>
                        {accession.alerte_viabilite && (
                          <span className="pastille pastille-corail">À régénérer</span>
                        )}
                        {accession.visible_catalogue && (
                          <span className="pastille pastille-violet">Publiée</span>
                        )}
                        {accession.statut === "HISTORIQUE" && (
                          <span className="pastille pastille-neutre">Historique</span>
                        )}
                      </span>
                    </td>
                  </tr>
                ))}
                {donnees.results.length === 0 && (
                  <tr><td colSpan={7} style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
                    Aucune accession ne correspond à cette recherche.
                  </td></tr>
                )}
              </tbody>
            </table>
            {apercu.panneau}
          </div>

          <div className="ligne" style={{ gap: 12, justifyContent: "center" }}>
            <button type="button" className="bouton bouton-secondaire"
              disabled={!donnees.previous} onClick={() => setPage((n) => n - 1)}>
              <Icone.Precedent size={18} /> Précédent
            </button>
            <span className="etiquette">Page {page}</span>
            <button type="button" className="bouton bouton-secondaire"
              disabled={!donnees.next} onClick={() => setPage((n) => n + 1)}>
              Suivant <Icone.Suivant size={16} />
            </button>
          </div>
        </>
      )}
    </div>
  );
}
