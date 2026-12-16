import { useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../api/Authentification.jsx";
import Photo from "../composants/Photo.jsx";
import { useApi } from "../composants/useApi.js";
import { ariary } from "../public/panier.js";
import * as Icone from "../composants/Icones.jsx";
import { useApercu } from "../composants/Page.jsx";
import { decrireProduit } from "../composants/apercus.jsx";

const CATEGORIES = [
  ["SEMENCE", "Semence"], ["PLANT", "Plant ou bouture"], ["VITROPLANT", "Vitroplant"],
  ["ANIMAL", "Animal vivant ou géniteur"], ["ALEVIN", "Alevins"],
  ["TRANSFORME", "Produit transformé"], ["PRESTATION", "Prestation"],
];

const DOMAINES = [
  ["VEGETAL", "Végétal — cultures"], ["FORESTIER", "Forestier"],
  ["ANIMAL", "Animal — élevage"], ["AQUACOLE", "Aquacole"],
];

export default function Produits() {
  const { peut } = useAuth();
  const [publie, setPublie] = useState("");
  const { donnees, chargement, erreur, recharger } = useApi("/produits/", { publie });
  const apercu = useApercu({ libelle: "Voir le produit",
    decrire: (produit) => decrireProduit(produit, {
      peutModifier: peut("gererVentes"), modifier: () => setEdition(produit) }) });
  const [edition, setEdition] = useState(null);

  return (
    <div className="pile" style={{ gap: 20 }}>
      <div className="ligne" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 14 }}>
        <div className="pile" style={{ gap: 4 }}>
          <h1>Produits</h1>
          <span className="etiquette">
            {donnees ? `${donnees.count} produit(s)` : "…"} · seuls les lots commerciaux alimentent la boutique
          </span>
        </div>
        {peut("gererVentes") && (
          <button type="button" className="bouton" onClick={() => setEdition({})}>
            <Icone.Ajouter size={18} /> Nouveau produit
          </button>
        )}
      </div>

      <div className="panneau ligne" style={{ gap: 12, padding: 16, flexWrap: "wrap" }}>
        <label htmlFor="publie" className="invisible">Publication</label>
        <select id="publie" className="champ" style={{ width: "auto" }}
          value={publie} onChange={(e) => setPublie(e.target.value)}>
          <option value="">Tous les produits</option>
          <option value="true">Publiés dans la boutique</option>
          <option value="false">Non publiés</option>
        </select>
      </div>

      {erreur && <p className="message-erreur">{erreur}</p>}
      {chargement && <p className="chargement">Chargement…</p>}

      {donnees && !chargement && (
        <div className="panneau" style={{ padding: 8 }}>
          <table className="tableau">
            <thead>
              <tr>
                <th>Produit</th><th>Catégorie</th><th>Conditionnement</th><th>Prix</th>
                <th>Origine</th><th>Lot</th><th>Stock</th><th>État</th><th></th>
              </tr>
            </thead>
            <tbody>
              {donnees.results.map((produit, i, liste) => (
                <tr key={produit.id} {...apercu.ligne(produit, i, liste)}>
                  <td style={{ fontWeight: 600 }}>{produit.nom}</td>
                  <td>{produit.categorie_libelle}</td>
                  <td style={{ color: "var(--texte-attenue)" }}>{produit.conditionnement}</td>
                  <td style={{ fontWeight: 600 }}>{ariary(produit.prix)}</td>
                  <td className="code">{produit.accession_numero || "—"}</td>
                  <td className="code">{produit.lot_code || "—"}</td>
                  <td style={{ color: produit.en_stock ? "var(--menthe)" : "var(--corail-clair)", fontWeight: 600 }}>
                    {produit.precommande
                      ? "précommande"
                      : produit.stock_disponible == null ? "—" : produit.stock_disponible}
                  </td>
                  <td>
                    {produit.publie
                      ? <span className="pastille pastille-menthe">Publié</span>
                      : <span className="pastille pastille-neutre">Brouillon</span>}
                  </td>
                  <td>
                    {peut("gererVentes") && (
                      <button type="button" className="bouton bouton-secondaire"
                        style={{ height: 36 }} onClick={() => setEdition(produit)}>
                        <Icone.Modifier size={18} /> Modifier
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {donnees.results.length === 0 && (
                <tr><td colSpan={9} style={{ color: "var(--texte-faible)", textAlign: "center", padding: 32 }}>
                  Aucun produit.
                </td></tr>
              )}
            </tbody>
          </table>
          {apercu.panneau}
        </div>
      )}

      {edition && (
        <FormulaireProduit produit={edition} onFermer={() => setEdition(null)}
          onEnregistre={() => { setEdition(null); recharger(); }} />
      )}
    </div>
  );
}

function FormulaireProduit({ produit, onFermer, onEnregistre }) {
  const creation = !produit.id;
  /* On ne propose que les lots commerciaux : la règle est visible dès la saisie. */
  const { donnees: lots } = useApi("/lots/", { vendables: 1, page_size: 100 });
  const { donnees: sites } = useApi("/sites/", { point_de_retrait: "true" });

  const [valeurs, setValeurs] = useState({
    nom: produit.nom || "", categorie: produit.categorie || "SEMENCE",
    domaine: produit.domaine || "VEGETAL", description: produit.description || "",
    lot: produit.lot || "", conditionnement: produit.conditionnement || "",
    quantite_par_unite: produit.quantite_par_unite || "1", prix: produit.prix || "",
    site_retrait: produit.site_retrait || "", saison: produit.saison || "",
    publie: produit.publie ?? false, precommande: produit.precommande ?? false,
  });
  const [erreurs, setErreurs] = useState([]);
  const [envoi, setEnvoi] = useState(false);

  function changer(champ, valeur) {
    setValeurs((actuel) => ({ ...actuel, [champ]: valeur }));
  }

  const lotChoisi = (lots?.results || []).find((l) => String(l.id) === String(valeurs.lot));

  async function enregistrer(evenement) {
    evenement.preventDefault();
    setErreurs([]);
    setEnvoi(true);
    const corps = {
      ...valeurs,
      lot: valeurs.lot || null,
      accession: lotChoisi ? lotChoisi.accession : (produit.accession || null),
      site_retrait: valeurs.site_retrait || null,
    };
    try {
      if (creation) await api.creer("/produits/", corps);
      else await api.modifier(`/produits/${produit.id}/`, corps);
      onEnregistre();
    } catch (probleme) {
      const details = probleme.details;
      const messages = details && typeof details === "object"
        ? Object.entries(details).flatMap(([champ, valeur]) =>
            (Array.isArray(valeur) ? valeur : [valeur]).map((m) =>
              champ === "non_field_errors" ? String(m) : `${champ} : ${m}`))
        : [probleme.message];
      setErreurs(messages);
      setEnvoi(false);
    }
  }

  return (
    <div role="dialog" aria-modal="true" aria-label={creation ? "Nouveau produit" : "Modifier le produit"}
      style={{ position: "fixed", inset: 0, background: "rgba(5,10,8,0.72)", display: "flex",
               alignItems: "center", justifyContent: "center", padding: 24, zIndex: 1900,
               overflowY: "auto" }}>
      <form className="panneau pile" style={{ gap: 16, width: "100%", maxWidth: 640, margin: "auto" }}
        onSubmit={enregistrer}>
        <h2>{creation ? "Nouveau produit" : "Modifier le produit"}</h2>

        {erreurs.length > 0 && (
          <div className="message-erreur" role="alert">
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {erreurs.map((message, index) => <li key={index}>{message}</li>)}
            </ul>
          </div>
        )}

        <Champ id="nom" libelle="Nom du produit" valeur={valeurs.nom}
          onChange={(v) => changer("nom", v)} requis />

        <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 14 }}>
          <Liste id="categorie" libelle="Catégorie" options={CATEGORIES}
            valeur={valeurs.categorie} onChange={(v) => changer("categorie", v)} />
          <Liste id="domaine" libelle="Domaine" options={DOMAINES}
            valeur={valeurs.domaine} onChange={(v) => changer("domaine", v)} />
        </div>

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="lot" style={{ fontSize: 14, fontWeight: 600 }}>Lot commercial</label>
          <select id="lot" className="champ" value={valeurs.lot}
            onChange={(e) => changer("lot", e.target.value)}>
            <option value="">Aucun lot (précommande seulement)</option>
            {(lots?.results || []).map((lot) => (
              <option key={lot.id} value={lot.id}>
                {lot.accession_numero} · {lot.code} — {Number(lot.quantite).toLocaleString("fr-FR")} {lot.unite_libelle}
              </option>
            ))}
          </select>
          <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>
            Seuls les lots d'usage « commercial » apparaissent ici.
          </span>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 14 }}>
          <Champ id="conditionnement" libelle="Conditionnement" valeur={valeurs.conditionnement}
            onChange={(v) => changer("conditionnement", v)} requis
            aide="Ex. sac de 5 kg, botte de 50" />
          <Champ id="qpu" libelle="Quantité prélevée par unité" type="number"
            valeur={valeurs.quantite_par_unite} onChange={(v) => changer("quantite_par_unite", v)}
            requis aide={lotChoisi ? `Dans l'unité du lot : ${lotChoisi.unite_libelle}` : "Dans l'unité du lot"} />
          <Champ id="prix" libelle="Prix unitaire (Ar)" type="number" valeur={valeurs.prix}
            onChange={(v) => changer("prix", v)} requis />
          <div className="pile" style={{ gap: 6 }}>
            <label htmlFor="site" style={{ fontSize: 14, fontWeight: 600 }}>Site de retrait</label>
            <select id="site" className="champ" value={valeurs.site_retrait}
              onChange={(e) => changer("site_retrait", e.target.value)}>
              <option value="">Aucun</option>
              {(sites?.results || []).map((site) => (
                <option key={site.id} value={site.id}>{site.nom}</option>
              ))}
            </select>
          </div>
        </div>

        <Champ id="saison" libelle="Période de disponibilité" valeur={valeurs.saison}
          onChange={(v) => changer("saison", v)} aide="Ex. septembre – novembre" />

        {!creation && (
          <div className="pile" style={{ gap: 6 }}>
            <span style={{ fontSize: 14, fontWeight: 600 }}>Photo</span>
            <Photo src={produit.photo} alt={`Photo de ${produit.nom}`} hauteur={150}
              chemin={`/produits/${produit.id}/`} modifiable onChange={onEnregistre} />
          </div>
        )}

        <div className="pile" style={{ gap: 6 }}>
          <label htmlFor="description" style={{ fontSize: 14, fontWeight: 600 }}>Description</label>
          <textarea id="description" className="champ" style={{ height: 90, padding: "12px 14px" }}
            value={valeurs.description} onChange={(e) => changer("description", e.target.value)} />
        </div>

        <div className="ligne" style={{ gap: 20, flexWrap: "wrap" }}>
          <label className="ligne" style={{ gap: 8, cursor: "pointer", minHeight: 44 }}>
            <input type="checkbox" checked={valeurs.publie}
              onChange={(e) => changer("publie", e.target.checked)}
              style={{ width: 20, height: 20, accentColor: "var(--ambre)" }} />
            Publier dans la boutique
          </label>
          <label className="ligne" style={{ gap: 8, cursor: "pointer", minHeight: 44 }}>
            <input type="checkbox" checked={valeurs.precommande}
              onChange={(e) => changer("precommande", e.target.checked)}
              style={{ width: 20, height: 20, accentColor: "var(--ambre)" }} />
            Vendu en précommande
          </label>
        </div>

        <div className="ligne" style={{ gap: 10, justifyContent: "flex-end" }}>
          <button type="button" className="bouton bouton-secondaire" onClick={onFermer}>Annuler</button>
          <button type="submit" className="bouton" disabled={envoi}>
            {envoi ? "Enregistrement…" : "Enregistrer"}
          </button>
        </div>
      </form>
    </div>
  );
}

function Champ({ id, libelle, valeur, onChange, requis, type = "text", aide }) {
  return (
    <div className="pile" style={{ gap: 6 }}>
      <label htmlFor={id} style={{ fontSize: 14, fontWeight: 600 }}>
        {libelle}{requis && " *"}
      </label>
      <input id={id} type={type} className="champ" required={requis} step="any"
        value={valeur} onChange={(e) => onChange(e.target.value)} />
      {aide && <span style={{ fontSize: 13, color: "var(--texte-faible)" }}>{aide}</span>}
    </div>
  );
}

function Liste({ id, libelle, options, valeur, onChange }) {
  return (
    <div className="pile" style={{ gap: 6 }}>
      <label htmlFor={id} style={{ fontSize: 14, fontWeight: 600 }}>{libelle}</label>
      <select id={id} className="champ" value={valeur} onChange={(e) => onChange(e.target.value)}>
        {options.map(([code, texte]) => <option key={code} value={code}>{texte}</option>)}
      </select>
    </div>
  );
}
