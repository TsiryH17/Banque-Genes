import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../composants/useApi.js";
import * as Icone from "../composants/Icones.jsx";
import { useApercu } from "../composants/Page.jsx";
import { decrireLot } from "../composants/apercus.jsx";

const USAGES = [
  ["", "Tous les usages"],
  ["CONSERVATION", "Conservation"],
  ["MULTIPLICATION", "Multiplication"],
  ["COMMERCIAL", "Commercial"],
];

/* Même page pour « Stocks » et « Viabilité » : seule la pré-sélection change. */
export default function Stocks({ seulementBloques = false }) {
  const apercu = useApercu({ decrire: decrireLot, libelle: "Voir le lot" });
  const [usage, setUsage] = useState("");
  const [page, setPage] = useState(1);

  const { donnees, chargement, erreur } = useApi("/lots/", {
    usage, page, bloques: seulementBloques ? 1 : undefined,
    ordering: seulementBloques ? "dernier_taux" : "accession__numero",
  });

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1>{seulementBloques ? "Lots à régénérer" : "Stocks"}</h1>
        <span className="etiquette">
          {donnees ? `${donnees.count} lot(s)` : "…"}
          {seulementBloques && " · sous le seuil de viabilité ou de quantité"}
        </span>
      </div>

      {!seulementBloques && (
        <div className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}>
          <label htmlFor="usage" className="invisible">Usage</label>
          <select id="usage" className="champ" style={{ width: "auto" }}
            value={usage} onChange={(e) => { setPage(1); setUsage(e.target.value); }}>
            {USAGES.map(([valeur, libelle]) => (
              <option key={valeur} value={valeur}>{libelle}</option>
            ))}
          </select>
          <p style={{ margin: 0, color: "var(--texte-faible)", fontSize: 14 }}>
            Seuls les lots d'usage « commercial » alimentent la boutique.
          </p>
        </div>
      )}

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <>
          <div className="panneau" style={{ padding: 8 }}>
            <table className="tableau">
              <thead>
                <tr>
                  <th>Accession</th><th>Lot</th><th>Usage</th><th>Emplacement</th>
                  <th>Quantité</th><th>Germination</th><th>Dernier test</th><th>État</th>
                </tr>
              </thead>
              <tbody>
                {donnees.results.map((lot, i, liste) => (
                  <tr key={lot.id} {...apercu.ligne(lot, i, liste)}>
                    <td>
                      <Link to={`/admin/accessions/${lot.accession}`} className="code" style={{ fontWeight: 600 }}>
                        {lot.accession_numero}
                      </Link>
                    </td>
                    <td className="code">{lot.code}</td>
                    <td>{lot.usage_libelle}</td>
                    <td style={{ color: "var(--texte-attenue)" }}>{lot.emplacement_chemin}</td>
                    <td>{Number(lot.quantite).toLocaleString("fr-FR")} {lot.unite_libelle}</td>
                    <td style={{ color: lot.sous_seuil_viabilite ? "var(--corail-clair)" : "var(--menthe)", fontWeight: 600 }}>
                      {lot.dernier_taux != null ? `${lot.dernier_taux} %` : "—"}
                    </td>
                    <td style={{ color: "var(--texte-faible)" }}>
                      {lot.date_dernier_test
                        ? new Date(lot.date_dernier_test).toLocaleDateString("fr-FR")
                        : "jamais"}
                    </td>
                    <td>
                      {lot.bloque
                        ? <span className="pastille pastille-corail">Bloqué</span>
                        : <span className="pastille pastille-menthe">Disponible</span>}
                    </td>
                  </tr>
                ))}
                {donnees.results.length === 0 && (
                  <tr><td colSpan={8} style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
                    {seulementBloques ? "Aucun lot en alerte. " : "Aucun lot. "}
                  </td></tr>
                )}
              </tbody>
            </table>
            {apercu.panneau}
          </div>

          <div className="ligne" style={{ gap: 12, justifyContent: "center" }}>
            <button type="button" className="bouton bouton-secondaire"
              disabled={!donnees.previous} onClick={() => setPage((n) => n - 1)}><Icone.Precedent size={18} /> Précédent</button>
            <span className="etiquette">Page {page}</span>
            <button type="button" className="bouton bouton-secondaire"
              disabled={!donnees.next} onClick={() => setPage((n) => n + 1)}>Suivant <Icone.Suivant size={16} /></button>
          </div>
        </>
      )}
    </div>
  );
}
