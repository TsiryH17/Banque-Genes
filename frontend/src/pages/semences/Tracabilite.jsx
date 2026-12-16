import { useSearchParams } from "react-router-dom";
import { useState } from "react";
import { api } from "../../api/client.js";
import { useApi } from "../../composants/useApi.js";
import "./semences.css";
import * as Icone from "../../composants/Icones.jsx";
import { useApercu } from "../../composants/Page.jsx";
import { decrireMouvement } from "../../composants/apercus.jsx";

/* Traçabilité du stock : qui a sorti quoi.

   Le journal des mouvements existait déjà, mais il ne répondait pas à la
   question qu'on se pose quand du stock manque : vers qui regarder, et
   quelles lignes ne tiennent pas debout. Trois choses ici :

     — les sorties sans justificatif, en tête, parce que ce sont elles qui
       posent problème ;
     — un décompte par agent, qui dit où se concentrent les sorties ;
     — le journal complet, filtrable et exportable pour un contrôle interne.

   Le solde après chaque mouvement est affiché à dessein : si le solde d'une
   ligne ne correspond pas à celui de la précédente plus ou moins la quantité,
   le stock a été modifié en dehors du journal. */

const TYPES = [
  ["", "Tous les mouvements"],
  ["SORTIE", "Sorties"],
  ["ENTREE", "Entrées"],
  ["AJUSTEMENT", "Ajustements d'inventaire"],
  ["TRANSFERT", "Transferts"],
];

export default function Tracabilite() {
  const apercu = useApercu({ decrire: decrireMouvement, libelle: "Voir le mouvement" });
  const [filtres, setFiltres] = useState({
    type: "", depuis: "", jusqu_a: "", search: "", utilisateur: "",
  });
  // Un lien depuis l'écran Campagne arrive avec ?non_justifies=1.
  const [recherche] = useSearchParams();
  const [nonJustifies, setNonJustifies] = useState(recherche.get("non_justifies") === "1");

  const requete = { ordering: "-date", ...filtres };
  if (nonJustifies) requete.non_justifies = 1;
  Object.keys(requete).forEach((cle) => !requete[cle] && delete requete[cle]);

  const { donnees, chargement, erreur } = useApi("/mouvements/", requete);
  const { donnees: synthese } = useApi("/tracabilite/", {
    depuis: filtres.depuis, jusqu_a: filtres.jusqu_a,
  });

  function changer(nom, valeur) {
    setFiltres((actuels) => ({ ...actuels, [nom]: valeur }));
  }

  const actifs = Object.values(filtres).filter(Boolean).length + (nonJustifies ? 1 : 0);

  return (
    <div className="pile" style={{ gap: 20 }}>
      {apercu.panneau}
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap",
                                      gap: 12 }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1>Traçabilité du stock</h1>
          <span className="etiquette">
            {synthese ? `${synthese.sorties} sortie(s) · ${synthese.ajustements} ajustement(s)`
              : "…"}
          </span>
        </div>
        <button type="button" className="bouton bouton-secondaire"
                onClick={() => api.telecharger(
                  `/mouvements/export/${requeteEnTexte(requete)}`,
                  "mouvements_stock.csv")}>
          <Icone.Telecharger size={18} /> Exporter en CSV
        </button>
      </div>

      {synthese?.sans_justificatif > 0 && !nonJustifies && (
        <div className="bandeau-alerte">
          <Icone.Alerte size={20} />
          <span>
            <strong>{synthese.sans_justificatif} sortie{synthese.sans_justificatif > 1 ? "s" : ""} sans justificatif.</strong>{" "}
            Ni pièce, ni bénéficiaire, ni destination : impossible de dire où est passée la semence.
          </span>
          <button type="button" className="bouton bouton-discret"
                  onClick={() => setNonJustifies(true)}>
            <Icone.Voir size={16} /> Les afficher
          </button>
        </div>
      )}

      {synthese?.par_agent?.length > 0 && (
        <section className="pile" style={{ gap: 12 }}>
          <h2>Sorties par agent</h2>
          <div className="semences-chiffres">
            {synthese.par_agent.map((ligne) => (
              <button key={ligne.id ?? "inconnu"} type="button"
                      className="semences-chiffre cliquable"
                      style={{ textAlign: "left", font: "inherit", cursor: "pointer" }}
                      onClick={() => { setNonJustifies(false);
                                       changer("utilisateur", ligne.id || ""); }}>
                <span className="semences-chiffre-valeur">{ligne.sorties}</span>
                <span className="semences-chiffre-legende">
                  {ligne.nom} · {Number(ligne.quantite).toLocaleString("fr-FR")} au total
                </span>
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Les filtres occupaient un panneau permanent au milieu de l'écran,
          alors qu'on s'en sert pour chercher une ligne précise, pas pour
          lire le journal. Le résumé annonce les filtres actifs, pour qu'on
          ne lise jamais une liste filtrée en croyant la voir entière. */}
      <details className="depliant" open={actifs > 0}>
        <summary>
          {actifs > 0
            ? `Filtres actifs : ${actifs} — la liste ci-dessous est partielle`
            : "Filtrer le journal"}
        </summary>
        <div className="depliant-corps pile" style={{ gap: 12 }}>
        <div className="grille-formulaire">
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Type</span>
            <select className="champ" value={filtres.type}
                    onChange={(e) => changer("type", e.target.value)}>
              {TYPES.map(([code, libelle]) => (
                <option key={code} value={code}>{libelle}</option>
              ))}
            </select>
          </label>
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Depuis</span>
            <input className="champ" type="date" value={filtres.depuis}
                   onChange={(e) => changer("depuis", e.target.value)} />
          </label>
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Jusqu'au</span>
            <input className="champ" type="date" value={filtres.jusqu_a}
                   onChange={(e) => changer("jusqu_a", e.target.value)} />
          </label>
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Recherche</span>
            <input className="champ" type="search" placeholder="lot, motif, destination…"
                   value={filtres.search}
                   onChange={(e) => changer("search", e.target.value)} />
          </label>
        </div>
        <div className="ligne" style={{ gap: 10, flexWrap: "wrap" }}>
          <label className="ligne" style={{ gap: 8, fontSize: 14 }}>
            <input type="checkbox" checked={nonJustifies}
                   onChange={(e) => setNonJustifies(e.target.checked)} />
            Sorties sans justificatif seulement
          </label>
          {(filtres.utilisateur || nonJustifies || filtres.type || filtres.search) && (
            <button type="button" className="bouton bouton-secondaire"
                    style={{ height: 34, fontSize: 13 }}
                    onClick={() => { setFiltres({ type: "", depuis: filtres.depuis,
                      jusqu_a: filtres.jusqu_a, search: "", utilisateur: "" });
                      setNonJustifies(false); }}>
              <Icone.Fermer size={18} /> Effacer les filtres
            </button>
          )}
        </div>
        </div>
      </details>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="etiquette">Chargement…</p>}

      {donnees && (
        <div className="panneau" style={{ padding: 8, overflowX: "auto" }}>
          <table className="tableau" style={{ minWidth: 820 }}>
            {/* Dix colonnes devenaient illisibles dès qu'on cherchait une
                ligne précise. Les valeurs qui se lisent ensemble — accession
                et lot, quantité et solde, destinataire et pièce — tiennent
                désormais dans une même cellule, l'essentiel au-dessus. */}
            <thead>
              <tr>
                <th>Date</th>
                <th>Mouvement</th>
                <th>Lot</th>
                <th style={{ textAlign: "right" }}>Quantité</th>
                <th>Destinataire</th>
                <th>Agent</th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((mouvement, i, liste) => (
                <tr key={mouvement.id} {...apercu.ligne(mouvement, i, liste)}
                    style={!mouvement.justifie
                      ? { background: "var(--corail-fond)" } : undefined}>
                  <td style={{ whiteSpace: "nowrap", fontSize: 13 }}>
                    {new Date(mouvement.date).toLocaleDateString("fr-FR")}
                    <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                      {new Date(mouvement.date).toLocaleTimeString("fr-FR", {
                        hour: "2-digit", minute: "2-digit" })}
                    </div>
                  </td>
                  <td style={{ maxWidth: 260 }}>
                    <span className={`pastille ${
                      mouvement.type === "SORTIE" ? "pastille-corail"
                        : mouvement.type === "ENTREE" ? "pastille-menthe"
                        : "pastille-ambre"}`}>
                      {mouvement.type_libelle}
                    </span>
                    <div style={{ fontSize: 13, marginTop: 4 }}>{mouvement.motif}</div>
                  </td>
                  <td>
                    <span className="code">{mouvement.accession_numero}</span>
                    <div className="code" style={{ color: "var(--texte-faible)",
                                                   fontSize: 12 }}>
                      {mouvement.lot_code}
                    </div>
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    <strong>
                      {Number(mouvement.quantite).toLocaleString("fr-FR")} {mouvement.unite}
                    </strong>
                    <div style={{ color: "var(--texte-faible)", fontSize: 12 }}>
                      {mouvement.solde_apres != null
                        ? `reste ${Number(mouvement.solde_apres)
                             .toLocaleString("fr-FR")}`
                        : "solde inconnu"}
                    </div>
                  </td>
                  <td>
                    {/* Une entrée vient de quelque part, elle ne va nulle
                        part : lui reprocher un destinataire manquant
                        noierait les vraies sorties nues. */}
                    {mouvement.beneficiaire_nom || mouvement.destination
                      || (mouvement.type === "SORTIE"
                          ? <span style={{ color: "var(--corail)", fontWeight: 600 }}>
                              non renseigné
                            </span>
                          : <span style={{ color: "var(--texte-faible)" }}>—</span>)}
                    {(mouvement.reference || mouvement.plan_numero) && (
                      <div className="code" style={{ color: "var(--texte-faible)",
                                                     fontSize: 12 }}>
                        {mouvement.reference || mouvement.plan_numero}
                      </div>
                    )}
                  </td>
                  <td style={{ fontSize: 13 }}>{mouvement.agent_nom}</td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={6} style={{ color: "var(--texte-faible)" }}>
                  Aucun mouvement pour ces filtres.
                </td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function requeteEnTexte(requete) {
  const parametres = new URLSearchParams();
  Object.entries(requete).forEach(([cle, valeur]) => {
    if (valeur !== "" && valeur != null) parametres.set(cle, valeur);
  });
  const texte = parametres.toString();
  return texte ? `?${texte}` : "";
}
