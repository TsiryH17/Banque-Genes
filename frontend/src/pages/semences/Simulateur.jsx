import { useState } from "react";
import { api } from "../../api/client.js";
import { useApi } from "../../composants/useApi.js";
import { Echelle } from "./Echelle.jsx";
import { nombre } from "./nombres.js";
import "./semences.css";

/* Simulateur de multiplication.

   On saisit ce que le demandeur veut — une variété, une quantité, une date —
   et on lit ce que ça implique : combien de pré-base sortir de la chambre
   froide, quelle surface emblaver, quand semer. Rien n'est enregistré : c'est
   l'écran où l'on répond « oui, c'est jouable » ou « non, pas pour 2027 ». */

export default function Simulateur({ accessionInitiale = "" }) {
  /* page_size explicite : la pagination par défaut s'arrête à cinquante, et
     une liste déroulante tronquée ne se voit pas — on cherche sa variété, on
     ne la trouve pas, et rien n'indique qu'il en manque. */
  const { donnees: accessions } = useApi("/accessions/",
                                         { ordering: "numero", page_size: 500 });
  const [champs, setChamps] = useState({
    accession: accessionInitiale, objectif_kg: "10000", cycles: "",
    date_livraison: "",
  });
  const [resultat, setResultat] = useState(null);
  const [probleme, setProbleme] = useState("");
  const [enCours, setEnCours] = useState(false);

  function changer(nom, valeur) {
    setChamps((actuels) => ({ ...actuels, [nom]: valeur }));
  }

  async function calculer(evenement) {
    evenement.preventDefault();
    setEnCours(true);
    setProbleme("");
    setResultat(null);
    try {
      const corps = {
        accession: Number(champs.accession),
        objectif_kg: champs.objectif_kg,
      };
      if (champs.cycles) corps.cycles = Number(champs.cycles);
      if (champs.date_livraison) corps.date_livraison = champs.date_livraison;
      const reponse = await api.creer("/plans/apercu/", corps);
      setResultat(reponse);
    } catch (erreur) {
      setProbleme(erreur.message);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <div className="pile" style={{ gap: 16 }}>
      <form className="panneau pile" style={{ gap: 14 }} onSubmit={calculer}>
        <div className="grille-formulaire">
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Variété</span>
            <select className="champ" required value={champs.accession}
                    onChange={(e) => changer("accession", e.target.value)}>
              <option value="">—</option>
              {(accessions?.results || []).map((accession) => (
                <option key={accession.id} value={accession.id}>
                  {accession.numero} — {accession.nom_accession || accession.taxon_nom}
                </option>
              ))}
            </select>
          </label>
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Quantité voulue (kg)</span>
            <input className="champ" type="number" min="1" step="1" required
                   value={champs.objectif_kg}
                   onChange={(e) => changer("objectif_kg", e.target.value)} />
          </label>
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Livraison</span>
            <input className="champ" type="date" value={champs.date_livraison}
                   onChange={(e) => changer("date_livraison", e.target.value)} />
          </label>
          <label className="pile" style={{ gap: 5 }}>
            <span className="etiquette">Nombre de cultures</span>
            <select className="champ" value={champs.cycles}
                    onChange={(e) => changer("cycles", e.target.value)}>
              <option value="">Au plus juste selon le stock</option>
              <option value="1">1 culture</option>
              <option value="2">2 cultures (pré-base → base → certifiée)</option>
              <option value="3">3 cultures</option>
            </select>
          </label>
        </div>
        <div className="ligne" style={{ gap: 10 }}>
          <button type="submit" className="bouton" disabled={enCours}>
            {enCours ? "Calcul…" : "Calculer"}
          </button>
        </div>
      </form>

      {probleme && <p className="message-erreur">{probleme}</p>}

      {resultat && !resultat.possible && (
        <div className="panneau" style={{ borderColor: "var(--corail)" }}>
          <p style={{ margin: 0 }}>{resultat.motif}</p>
        </div>
      )}

      {resultat?.possible && <Resultat resultat={resultat} />}
    </div>
  );
}

function Resultat({ resultat }) {
  const besoin = Number(resultat.besoin_pre_base_kg);
  const stock = Number(resultat.stock_pre_base_kg || 0);
  const suffisant = stock >= besoin;
  const enLettres = (valeur) => nombre(valeur, 2);

  return (
    <div className="pile" style={{ gap: 14 }}>
      <div className={`panneau pile`} style={{ gap: 10,
           borderColor: suffisant ? "var(--menthe)" : "var(--corail)" }}>
        <h3 style={{ margin: 0 }}>
          {suffisant
            ? `Jouable : il faut sortir ${enLettres(besoin)} kg de pré-base`
            : `Pré-base insuffisante : ${enLettres(besoin)} kg nécessaires`}
        </h3>
        <p style={{ margin: 0, color: "var(--texte-doux)", lineHeight: 1.55 }}>
          {resultat.cycles} culture{resultat.cycles > 1 ? "s" : ""} au taux de
          multiplication ×{enLettres(resultat.bareme.facteur)}, soit{" "}
          {nombre(resultat.surface_totale_ha, 2)} ha à emblaver
          au total. Le stock utilisable de cette variété est de{" "}
          {enLettres(stock)} kg.
          {!suffisant && " Prévoyez une régénération préalable, ou une culture de plus."}
        </p>
        <p style={{ margin: 0, fontSize: 13, color: "var(--texte-faible)" }}>
          Barème {resultat.bareme.portee === "accession"
            ? "propre à cette variété" : "de l'espèce"} : semis à{" "}
          {resultat.bareme.dose_semis_kg_ha} kg/ha, rendement{" "}
          {resultat.bareme.rendement_kg_ha} kg/ha, {resultat.bareme.taux_perte_pourcent} %
          de pertes au conditionnement, cycle de {resultat.bareme.duree_cycle_jours} jours.
        </p>
      </div>
      <Echelle etapes={resultat.etapes} />
    </div>
  );
}
