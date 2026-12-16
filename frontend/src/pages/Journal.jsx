import { useState } from "react";
import { useApi } from "../composants/useApi.js";
import * as Icone from "../composants/Icones.jsx";
import { useApercu } from "../composants/Page.jsx";
import { decrireEntreeJournal } from "../composants/apercus.jsx";

const ACTIONS = [
  ["", "Toutes les actions"],
  ["CREATION", "Créations"], ["MODIFICATION", "Modifications"],
  ["SORTIE", "Sorties de matériel"], ["VALIDATION", "Validations"],
  ["IMPORT", "Imports"], ["SUPPRESSION", "Suppressions"],
];

const COULEUR = {
  CREATION: "pastille-menthe",
  MODIFICATION: "pastille-neutre",
  SORTIE: "pastille-corail",
  VALIDATION: "pastille-violet",
  IMPORT: "pastille-ambre",
  SUPPRESSION: "pastille-corail",
};

export default function Journal() {
  const apercu = useApercu({ decrire: decrireEntreeJournal, libelle: "Voir l'entrée du journal" });
  const [action, setAction] = useState("");
  const [saisie, setSaisie] = useState("");
  const [recherche, setRecherche] = useState("");
  const [page, setPage] = useState(1);

  const { donnees, chargement, erreur } = useApi("/journal/", {
    action, search: recherche, page,
  });

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="pile" style={{ gap: 4 }}>
        <h1>Journal d'audit</h1>
        <span className="etiquette">
          {donnees ? `${donnees.count} entrée(s)` : "…"} · ce registre ne se modifie pas
        </span>
      </div>

      <form className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}
        onSubmit={(e) => { e.preventDefault(); setPage(1); setRecherche(saisie); }}>
        <input type="search" className="champ" style={{ flex: "1 1 260px", width: "auto" }}
          placeholder="Numéro d'accession, référence, libellé…"
          aria-label="Rechercher dans le journal"
          value={saisie} onChange={(e) => setSaisie(e.target.value)} />
        <label htmlFor="action" className="invisible">Action</label>
        <select id="action" className="champ" style={{ width: "auto" }}
          value={action} onChange={(e) => { setPage(1); setAction(e.target.value); }}>
          {ACTIONS.map(([valeur, libelle]) => (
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
                  <th>Date</th><th>Agent</th><th>Action</th><th>Objet</th>
                  <th>Libellé</th><th>Détails</th>
                </tr>
              </thead>
              <tbody>
                {donnees.results.map((entree, i, liste) => (
                  <tr key={entree.id} {...apercu.ligne(entree, i, liste)}>
                    <td style={{ color: "var(--texte-faible)", whiteSpace: "nowrap" }}>
                      {new Date(entree.date).toLocaleString("fr-FR", {
                        day: "2-digit", month: "2-digit", year: "numeric",
                        hour: "2-digit", minute: "2-digit",
                      })}
                    </td>
                    <td>{entree.utilisateur_nom || <span style={{ color: "var(--texte-discret)" }}>visiteur</span>}</td>
                    <td>
                      <span className={`pastille ${COULEUR[entree.action] || "pastille-neutre"}`}>
                        {entree.action_libelle}
                      </span>
                    </td>
                    <td className="code" style={{ color: "var(--texte-attenue)" }}>
                      {entree.modele}{entree.objet_id ? ` #${entree.objet_id}` : ""}
                    </td>
                    <td>{entree.libelle}</td>
                    <td style={{ fontSize: 13, color: "var(--texte-faible)" }}>
                      {Object.entries(entree.details || {})
                        .map(([cle, valeur]) => `${cle} : ${valeur}`)
                        .join(" · ") || "—"}
                    </td>
                  </tr>
                ))}
                {donnees.results.length === 0 && (
                  <tr><td colSpan={6} style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
                    Aucune entrée ne correspond.
                  </td></tr>
                )}
              </tbody>
            </table>
            {apercu.panneau}
          </div>

          <div className="ligne" style={{ gap: 12, justifyContent: "center" }}>
            <button type="button" className="bouton bouton-secondaire" disabled={!donnees.previous}
              onClick={() => setPage((n) => n - 1)}><Icone.Precedent size={18} /> Précédent</button>
            <span className="etiquette">Page {page}</span>
            <button type="button" className="bouton bouton-secondaire" disabled={!donnees.next}
              onClick={() => setPage((n) => n + 1)}>Suivant <Icone.Suivant size={16} /></button>
          </div>
        </>
      )}
    </div>
  );
}
